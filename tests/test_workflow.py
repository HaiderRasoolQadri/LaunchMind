"""Run the actual five agents against scripted Groq responses, without credentials."""

import json
import os
from contextlib import chdir, redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

import httpx
from groq import Groq

import main
from agents import ceo_agent
from agents.engineer_agent import render_page
from llm_utils import DEFAULT_MODEL
from message_bus import MessageBus


PLAN = {"product_focus": "plan gardens", "engineer_focus": "highlight crops",
        "marketing_focus": "reach gardeners"}
APPROVED = {"acceptable": True, "reason": "Complete", "revision_needed": None}
REJECTED = {"acceptable": False, "reason": "Incomplete", "revision_needed": "Add seasons"}
SPEC = {
    "product_name": "Grow",
    "value_proposition": "Plan a garden",
    "personas": [
        {"name": "Jo", "role": "gardener", "pain_point": "Small plot"},
        {"name": "Sue", "role": "helper", "pain_point": "Poor timing"},
    ],
    "features": [{"name": f"Crop {n}", "description": "Care guide", "priority": n}
                 for n in range(1, 6)],
    "user_stories": ["Plan beds", "Track seasons", "Share a garden"],
}
PAGE = (
    '<main><header><h1>Grow your garden</h1><p>Plan beds</p>'
    '<a href="#features">Explore features</a></header><section id="features">'
    + "".join(f"<article><h2>Crop {n}</h2><p>Care guide</p></article>" for n in range(1, 6))
    + "</section></main>"
)
COPY = {
    "tagline": "Grow in every season",
    "description": "Plan your beds. See what to plant today.",
    "email_subject": "Get started with Grow",
    "email_body": "Reply for early access to Grow.",
    "social_posts": {"twitter": "Plan a garden", "linkedin": "Grow food", "instagram": "Plant today"},
}
HTML_OK = {"verdict": "pass", "issues": [], "comment": "All features covered",
           "headline_matches": True, "features_mentioned": True, "has_cta_button": True}
COPY_OK = {"verdict": "pass", "issues": [], "comment": "Looks good",
           "tagline_compelling": True, "has_clear_cta": True, "tone_appropriate": True}
NORMAL = [PLAN, SPEC, APPROVED, PAGE, COPY, APPROVED, HTML_OK, COPY_OK]


def completion(content, finish="stop"):
    if not isinstance(content, str):
        content = json.dumps(content)
    message = SimpleNamespace(content=content)
    return SimpleNamespace(choices=[SimpleNamespace(finish_reason=finish, message=message)])


class WorkflowTests(TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, {"GROQ_API_KEY": "offline"}, clear=True))
        self.enterContext(patch("main.load_dotenv"))
        self.http = self.enterContext(patch("publishing.requests.request",
                                            side_effect=AssertionError("Unexpected publish")))
        self.sdk = self.enterContext(patch("llm_utils.Groq"))
        self.create = self.sdk.return_value.__enter__.return_value.chat.completions.create

    def simulate(self, answers):
        self.create.side_effect = [completion(answer) for answer in answers]
        return ceo_agent.run("A gardening app called Grow")

    def test_only_the_approved_spec_reaches_all_three_consumers(self):
        old = {**SPEC, "product_name": "Rejected"}
        result = self.simulate([PLAN, old, REJECTED, old, REJECTED, *NORMAL[1:]])
        self.assertEqual(result["status"], "ready")
        self.assertEqual(result["spec_version"], 3)
        tasks = [m for m in result["messages"] if m["to_agent"] in ("marketing", "engineer", "qa")]
        self.assertEqual([m["to_agent"] for m in tasks], ["engineer", "marketing", "qa"])
        for message in tasks:
            self.assertEqual(message["payload"]["product_spec"], SPEC)
            self.assertEqual(message["payload"]["spec_version"], 3)
        self.assertEqual(tasks[0]["payload"]["focus"], PLAN["engineer_focus"])
        self.assertEqual(tasks[1]["payload"]["focus"], PLAN["marketing_focus"])
        self.http.assert_not_called()

    def test_product_rejection_blocks_all_downstream_work(self):
        result = self.simulate([PLAN] + [SPEC, REJECTED] * 3)
        self.assertEqual(result["status"], "needs_review")
        self.assertNotIn("engineer_result", result)

    def test_malformed_or_inconsistent_types_do_not_approve(self):
        for answers in (
            [PLAN, {"product_name": "Missing required fields"}],
            [PLAN, SPEC, "invalid"],
            [PLAN, SPEC, {**APPROVED, "acceptable": "false"}],
            [*NORMAL[:6], "not json"],
            [*NORMAL[:7], {"verdict": "pass"}],
            [*NORMAL[:7], {**COPY_OK, "verdict": "maybe"}],
        ):
            with self.subTest(answers=answers[-1]):
                self.assertEqual(self.simulate(answers)["status"], "needs_review")

    def test_copy_only_failure_preserves_page_and_revises_the_actual_email(self):
        bad = {**COPY_OK, "has_clear_cta": False}
        result = self.simulate([*NORMAL[:7], bad, COPY, APPROVED, HTML_OK, COPY_OK])
        self.assertEqual(result["status"], "ready")
        revisions = [m for m in result["messages"] if m["message_type"] == "revision_request"]
        self.assertEqual([m["to_agent"] for m in revisions], ["marketing"])
        self.assertEqual(revisions[0]["payload"]["previous"]["email_body"], COPY["email_body"])
        self.assertIn("clear next step", revisions[0]["payload"]["issues"][0])

    def test_ceo_marketing_rejection_blocks_even_when_qa_passes(self):
        result = self.simulate([*NORMAL[:5], REJECTED, HTML_OK, COPY_OK,
                                COPY, REJECTED, HTML_OK, COPY_OK])
        self.assertEqual(result["status"], "needs_review")
        self.assertEqual(result["qa_result"]["overall_verdict"], "fail")

    def test_email_brand_mismatch_blocks_publishing(self):
        wrong = {**COPY, "email_subject": "TutorConnect"}
        result = self.simulate([*NORMAL[:4]] + [wrong, APPROVED, HTML_OK, COPY_OK] * 2)
        self.assertEqual(result["status"], "needs_review")

    def test_revision_includes_the_failed_page_and_the_actual_issue(self):
        bad = {**HTML_OK, "verdict": "fail", "issues": ["State the benefit clearly"]}
        result = self.simulate([*NORMAL[:6], bad, COPY_OK, PAGE, HTML_OK, COPY_OK])
        self.assertEqual(result["status"], "ready")
        revision = next(m for m in result["messages"] if m["message_type"] == "revision_request")
        self.assertEqual(revision["to_agent"], "engineer")
        self.assertEqual(revision["payload"]["previous"], PAGE)
        self.assertIn("State the benefit clearly", self.create.call_args_list[8].kwargs["messages"][1]["content"])

    def test_whole_page_reaches_qa_and_is_not_truncated(self):
        page = PAGE.replace("Plan beds", "x" * 2200 + "Tail marker")
        result = self.simulate([*NORMAL[:3], page, *NORMAL[4:]])
        self.assertEqual(result["status"], "ready")
        prompt = self.create.call_args_list[6].kwargs["messages"][1]["content"]
        self.assertIn("Tail marker", prompt)
        self.assertIn("</html>", prompt)

    def test_invalid_page_cannot_be_approved_by_the_model(self):
        for bad in (
            PAGE[:-7], PAGE.replace("#features", "#"), PAGE.replace("Crop 5", "Other"),
            PAGE.replace("Grow your garden", "Find a tutor"),
            PAGE.replace("<main>", '<main onclick="x">'), PAGE.replace("Plan beds", "<script/>"),
            PAGE.replace("<p>Plan beds</p>", "<p/>"),
        ):
            with self.subTest(page=bad[:90]), self.assertRaises(ValueError):
                render_page(bad, SPEC)
        result = self.simulate([*NORMAL[:3], "<!DOCT", COPY, APPROVED, COPY_OK, "<!DOCT", COPY_OK])
        self.assertEqual(result["status"], "needs_review")

    def test_empty_or_truncated_completion_stops_the_run(self):
        for reply in (completion(""), completion(PLAN, "length")):
            self.create.side_effect = [reply]
            self.assertEqual(ceo_agent.run("Grow")["status"], "needs_review")

    def test_missing_key_does_not_call_groq(self):
        del os.environ["GROQ_API_KEY"]
        self.assertEqual(ceo_agent.run("Grow")["status"], "failed")
        self.sdk.assert_not_called()

    def test_cli_draft_has_no_external_writes(self):
        self.create.side_effect = [completion(item) for item in NORMAL]
        with TemporaryDirectory() as folder, chdir(folder), redirect_stdout(StringIO()):
            self.assertEqual(main.main(["--idea", "Grow"]), 0)
            draft, = Path("drafts").iterdir()
            self.assertIn("<title>Grow</title>", (draft / "index.html").read_text(encoding="utf-8"))
            self.assertEqual(json.loads((draft / "marketing_result.json").read_bytes()), COPY)
        self.assertEqual(self.create.call_args.kwargs["model"], DEFAULT_MODEL)
        self.http.assert_not_called()

    def test_message_history_is_separate_and_immutable_to_consumers(self):
        bus = MessageBus()
        message = bus.send("ceo", "product", "task", {"items": ["v1"]})
        message["payload"]["items"][0] = "changed"
        self.assertEqual(bus.log[0]["payload"]["items"], ["v1"])
        self.assertEqual(MessageBus().log, [])


class SDKTests(TestCase):
    def test_installed_sdk_serializes_model_override_and_handles_401_without_retries(self):
        calls = []

        def handler(request):
            calls.append(json.loads(request.content))
            return httpx.Response(401, json={"error": {"message": "private provider details"}})

        def client(**kwargs):
            return Groq(http_client=httpx.Client(transport=httpx.MockTransport(handler)), **kwargs)

        with patch.dict(os.environ, {"GROQ_API_KEY": "offline", "GROQ_MODEL": "test-model"}, clear=True), \
                patch("llm_utils.Groq", side_effect=client):
            result = ceo_agent.run("Grow")
        self.assertEqual(result["status"], "failed")
        self.assertIn("401", result["error"])
        self.assertNotIn("private", result["error"])
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0]["model"], "test-model")
        self.assertEqual(calls[0]["response_format"], {"type": "json_object"})
        self.assertIn("max_completion_tokens", calls[0])
