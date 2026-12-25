"""Coordinate drafts and reviews. Only a ready result is eligible for publishing."""

from agents import engineer_agent, marketing_agent, product_agent, qa_agent
from llm_utils import InvalidOutput, Response, generate
from message_bus import MessageBus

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


def decompose_idea(idea):
    return generate(
        Plan, "Assign one concrete focus each to Product, Engineering and Marketing.",
        idea=idea,
    )


def review_output(agent_name, output, idea):
    return generate(
        Decision,
        f"Review the {agent_name} draft against this idea. Evaluate completeness, "
        "specificity and relevance within its assigned scope. Do not ask for extra "
        "deliverables. Give a specific revision if rejected, otherwise use null.",
        idea=idea, draft=output,
    )


def review_issues(review):
    if review["acceptable"]:
        return []
    return [review["revision_needed"] or review["reason"]]


def prepare(idea, bus, result):
    plan = decompose_idea(idea)
    product = {"idea": idea, "focus": plan["product_focus"]}
    parent = None
    for version in range(1, MAX_PRODUCT_REVISIONS + 2):
        response = bus.request("product", product_agent.run, product, parent)
        parent = response["message_id"]
        spec = response["payload"]
        issues = review_issues(review_output("product", spec, idea))
        if not issues:
            break
        product.update(previous=spec, issues=issues)
    else:
        raise InvalidOutput("Product review failed after two revisions.")

    result.update(product_spec=spec, spec_version=version)
    common = {"product_spec": spec, "spec_version": version}
    engineering = {**common, "focus": plan["engineer_focus"]}
    marketing = {**common, "focus": plan["marketing_focus"]}
    page = copy = None
    ceo_issues = []
    for attempt in range(MAX_QA_REVISIONS + 1):
        if page is None or engineering.get("issues"):
            page = bus.request("engineer", engineer_agent.run, engineering, parent)["payload"]
        if copy is None or marketing.get("issues"):
            copy = bus.request("marketing", marketing_agent.run, marketing, parent)["payload"]
            ceo_issues = review_issues(review_output("marketing", copy, idea))

        report = bus.request("qa", qa_agent.run, {
            **common, "engineer_result": page, "marketing_result": copy,
        }, parent)
        qa = report["payload"]
        if ceo_issues:
            qa["copy_issues"].extend(ceo_issues)
            qa["overall_verdict"] = "fail"

        result.update(engineer_result=page, marketing_result=copy, qa_result=qa)
        if qa["overall_verdict"] == "pass":
            result["status"] = "ready"
            return
        if attempt == MAX_QA_REVISIONS:
            raise InvalidOutput("Review failed after revision. Publishing blocked.")
        parent = report["message_id"]
        engineering.update(previous=page["source"], issues=qa["html_issues"])
        marketing.update(previous=copy, issues=qa["copy_issues"])


def run(idea):
    """Build an in-memory draft. This entry point never writes to external tools."""
    bus = MessageBus()
    result = {"run_id": bus.run_id, "status": "failed", "receipts": {}, "messages": bus.log}
    if not idea.strip():
        return {**result, "error": "A startup idea is required."}
    try:
        prepare(idea.strip(), bus, result)
    except InvalidOutput as exc:
        result.update(status="needs_review", error=str(exc))
    except RuntimeError as exc:
        result["error"] = str(exc)
    return result
