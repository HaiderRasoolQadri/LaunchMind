"""Coordinate one resumable step per model decision or agent action."""

from copy import deepcopy
from time import monotonic

from launchmind.agents import engineer_agent, marketing_agent, product_agent, qa_agent
from launchmind.llm_utils import InvalidOutput, Response, current_model, generate
from launchmind.message_bus import MessageBus
from launchmind.run_history import HistoryError, Launch

MAX_PRODUCT_REVISIONS = 2
MAX_QA_REVISIONS = 1


class Plan(Response):
    product_focus: str
    engineer_focus: str
    marketing_focus: str


class Decision(Response):
    acceptable: bool
    reason: str
    revision_needed: str | None


def review_output(agent_name, output, idea, feedback=None):
    return generate(
        Decision,
        f"Review the {agent_name} draft against this idea. Evaluate completeness, "
        "specificity and relevance within its assigned scope. Do not ask for extra "
        "deliverables. Check that the requested changes were addressed. Give a specific "
        "revision if rejected, otherwise use null.",
        idea=idea, draft=output, requested_changes=feedback,
    )


def review_issues(review):
    if review["acceptable"]:
        return []
    return [review["revision_needed"] or review["reason"]]


def revise(parent, target, feedback):
    """Start a child run with only the selected parent's relevant working material."""
    if not feedback.strip():
        raise HistoryError("Provide nonempty revision feedback.")
    if parent.stage == "publish":
        raise HistoryError("Publication is unconfirmed. Check the receipts with --show.")
    if parent.stage not in ("stopped", "done") or not parent.plan:
        raise HistoryError("Resume the unfinished run first.")
    child = Launch(
        idea=parent.idea, model=current_model(), plan=deepcopy(parent.plan),
        parent_run_id=parent.run_id, target=target, feedback=feedback.strip(),
        spec_version=parent.spec_version, stage=target,
    )
    if target == "product":
        # A previous copy/page revision inherited its approved specification
        # without generating a product candidate of its own.
        child.candidate = deepcopy(parent.product_spec or parent.candidate)
        child.product_issues = [*parent.product_issues, child.feedback]
    else:
        if not (parent.product_spec and parent.engineer_result and parent.marketing_result):
            raise HistoryError("This run needs a product revision before creative changes.")
        child.product_spec = deepcopy(parent.product_spec)
        child.engineer_result = deepcopy(parent.engineer_result)
        child.marketing_result = deepcopy(parent.marketing_result)
        child.marketing_objections = parent.marketing_objections.copy()
        if target == "engineer":
            child.html_issues = [*parent.html_issues, child.feedback]
        else:
            child.copy_issues = [*parent.copy_issues, child.feedback]
    child.record("revision", target, f"Based on {parent.run_id}")
    return child


class Coordinator:
    def __init__(self, launch):
        self.state = launch
        self.bus = MessageBus(launch.run_id, launch.messages)

    def request(self, role, handler, **payload):
        if self.state.target == role:
            payload["requested_changes"] = self.state.feedback
        parent = self.bus.log[-1]["message_id"] if self.bus.log else None
        return self.bus.request(role, handler, payload, parent)["payload"]

    def plan(self):
        self.state.plan = generate(
            Plan, "Assign one concrete focus each to Product, Engineering and Marketing.",
            idea=self.state.idea,
        )
        self.state.stage = "product"

    def product(self):
        s = self.state
        s.candidate = self.request(
            "product", product_agent.run, idea=s.idea, focus=s.plan["product_focus"],
            previous=s.candidate, issues=s.product_issues,
        )
        s.product_attempts += 1
        s.spec_version += 1
        s.stage = "product_review"

    def product_review(self):
        s = self.state
        decision = review_output("product", s.candidate, s.idea, s.product_issues)
        s.product_issues = review_issues(decision)
        if not s.product_issues:
            s.product_spec = s.candidate
            s.stage = "engineer"
        elif s.product_attempts <= MAX_PRODUCT_REVISIONS:
            s.stage = "product"
        else:
            self.stop("Product review failed after two revisions.")
        return decision["reason"]

    def engineer(self):
        s = self.state
        s.engineer_result = self.request(
            "engineer", engineer_agent.run, product_spec=s.product_spec, spec_version=s.spec_version,
            focus=s.plan["engineer_focus"], issues=s.html_issues,
            previous=s.engineer_result["source"] if s.engineer_result else None,
        )
        s.stage = "marketing" if not s.marketing_result or s.copy_issues else "qa_html"

    def marketing(self):
        s = self.state
        s.marketing_result = self.request(
            "marketing", marketing_agent.run, product_spec=s.product_spec, spec_version=s.spec_version,
            focus=s.plan["marketing_focus"], issues=s.copy_issues, previous=s.marketing_result,
        )
        s.stage = "marketing_review"

    def marketing_review(self):
        s = self.state
        decision = review_output("marketing", s.marketing_result, s.idea, s.copy_issues)
        s.marketing_objections = review_issues(decision)
        s.stage = "qa_html"
        return decision["reason"]

    def qa_html(self):
        s = self.state
        task = self.bus.send("ceo", "qa", "task", {
            "product_spec": s.product_spec, "spec_version": s.spec_version,
            "engineer_result": s.engineer_result, "marketing_result": s.marketing_result,
            "html_issues": s.html_issues, "copy_issues": s.copy_issues,
            "marketing_objections": s.marketing_objections,
            "html_feedback": s.feedback if s.target == "engineer" else None,
            "copy_feedback": s.feedback if s.target == "marketing" else None,
        }, self.bus.log[-1]["message_id"])
        s.html_review = qa_agent.review_html(task["payload"])
        s.stage = "qa_copy"
        return s.html_review["html_comment"]

    def qa_copy(self):
        s = self.state
        task = self.bus.log[-1]
        report = qa_agent.run(task, s.html_review)
        self.bus.send("qa", "ceo", "result", report, task["message_id"])
        s.qa_result = report
        s.qa_attempts += 1
        s.html_issues = report["html_issues"]
        s.copy_issues = report["copy_issues"]
        if report["overall_verdict"] == "pass":
            s.stage = "save"
        elif s.qa_attempts > MAX_QA_REVISIONS:
            self.stop("Review failed after revision. Publishing blocked.")
        else:
            s.stage = "engineer" if s.html_issues else "marketing"
        return "; ".join(s.html_issues + s.copy_issues) or report["copy_comment"]

    def stop(self, message):
        self.state.status = "needs_review"
        self.state.error = message
        self.state.stage = "stopped"

    def advance(self):
        """Only successful actions move the checkpoint forward."""
        s = self.state
        stage = s.stage
        handlers = {
            "plan": self.plan, "product": self.product, "product_review": self.product_review,
            "engineer": self.engineer, "marketing": self.marketing,
            "marketing_review": self.marketing_review,
            "qa_html": self.qa_html, "qa_copy": self.qa_copy,
        }
        start = monotonic()
        before = len(s.messages)
        try:
            detail = handlers[stage]() or ""
        except (InvalidOutput, RuntimeError) as exc:
            del s.messages[before:]
            s.status = "needs_review" if isinstance(exc, InvalidOutput) else "failed"
            s.error = str(exc)
            detail = s.error
        outcome = s.stage if s.status == "running" else s.status
        s.record(stage, outcome, detail, round((monotonic() - start) * 1000))


def run(idea, *, launch=None, checkpoint=None):
    """Generate in memory by default. The CLI supplies a durable checkpoint callback."""
    s = launch or Launch(idea=idea.strip(), model=current_model())
    if not s.resumable:
        raise HistoryError("This run is closed. Inspect it with --show or start a revision.")
    if not s.idea:
        s.status, s.error = "failed", "A startup idea is required."
        return s.model_dump(exclude_none=True)

    s.status, s.error = "running", None
    coordinator = Coordinator(s)
    if checkpoint:
        checkpoint(s)
    while s.status == "running" and s.stage != "save":
        coordinator.advance()
        if checkpoint:
            checkpoint(s)
    if s.stage == "save":
        s.status = "ready"
    return s.model_dump(exclude_none=True)
