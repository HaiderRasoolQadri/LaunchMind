"""Offline checks for persistence, bounded revisions and interruption recovery."""

import json
import os
from contextlib import chdir, redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from groq import GroqError

from launchmind import cli, workflow
from launchmind.run_history import History, HistoryError, Launch
from tests.fixtures import (
    APPROVED, CONFIG, COPY, COPY_OK, HTML_OK, NORMAL, PAGE, PLAN, REJECTED, SPEC,
    completion, responses,
)


class HistoryTests(TestCase):
    def setUp(self):
        self.enterContext(chdir(self.enterContext(TemporaryDirectory())))
        self.enterContext(patch.dict(os.environ, {"GROQ_API_KEY": "private-test-key"}, clear=True))
        self.enterContext(patch("launchmind.cli.load_dotenv"))
        self.http = self.enterContext(patch("launchmind.publishing.requests.request",
                                            side_effect=AssertionError("Unexpected publication")))
        sdk = self.enterContext(patch("launchmind.llm_utils.Groq"))
        self.create = sdk.return_value.__enter__.return_value.chat.completions.create

    def cli(self, *args, answers=(), code=0):
        self.create.reset_mock()
        self.create.side_effect = [
            answer if isinstance(answer, BaseException) else completion(answer) for answer in answers
        ]
        output = StringIO()
        with redirect_stdout(output):
            actual = cli.main(list(args))
        self.assertEqual(actual, code, output.getvalue())
        return output.getvalue()

    def load(self, run_id=None):
        with History() as store:
            return store.load(run_id or store.recent()[0]["id"])

    def start(self):
        self.cli("--idea", "Grow", answers=NORMAL)
        return self.load()

    def test_resume_at_every_model_boundary_after_process_interruption(self):
        stages = ["plan", "product", "product_review", "engineer",
                  "marketing", "marketing_review", "qa_html", "qa_copy"]
        for index, stage in enumerate(stages):
            with self.subTest(stage=stage):
                self.cli("--idea", "Grow", answers=[*NORMAL[:index], KeyboardInterrupt()], code=130)
                interrupted = self.load()
                self.assertEqual(interrupted.stage, stage)
                self.assertEqual(interrupted.status, "interrupted")
                self.cli("--resume", interrupted.run_id, answers=NORMAL[index:])
                self.assertEqual(self.create.call_count, len(NORMAL) - index)
                final = self.load(interrupted.run_id)
                self.assertEqual((final.stage, final.status), ("done", "ready"))
                self.assertEqual(len(final.messages), 8)
                self.assertEqual(final.messages[:len(interrupted.messages)], interrupted.messages)
                self.assertEqual(final.qa_result["overall_verdict"], "pass")
                self.assertTrue((Path("drafts") / final.run_id / "index.html").exists())
        self.http.assert_not_called()

    def test_unreadable_review_retries_only_that_review(self):
        self.cli("--idea", "Grow", answers=[*NORMAL[:-1], "invalid"], code=1)
        failed = self.load()
        self.assertEqual((failed.stage, failed.status), ("qa_copy", "needs_review"))
        self.assertEqual(failed.html_review["html_issues"], [])
        self.cli("--resume", failed.run_id, answers=[COPY_OK])
        self.assertEqual(self.create.call_count, 1)
        final = self.load()
        self.assertEqual(final.status, "ready")
        self.assertIsNone(final.error)
        self.assertEqual(final.events[-3].stage, "resume")

    def test_api_failure_during_targeted_revision_keeps_the_budget_and_previous_work(self):
        rejected = {**COPY_OK, "has_clear_cta": False}
        self.cli("--idea", "Grow", answers=[*NORMAL[:-1], rejected, GroqError("private details")],
                 code=1)
        first = self.load()
        self.assertEqual(first.stage, "marketing")
        self.assertEqual(first.status, "failed")
        self.assertNotIn("private details", first.model_dump_json())
        self.cli("--resume", first.run_id, answers=[COPY, APPROVED, HTML_OK, rejected], code=1)
        second = self.load()
        self.assertEqual(second.stage, "stopped")
        self.assertEqual(second.qa_attempts, 2)
        self.assertEqual(first.engineer_result, second.engineer_result)
        self.assertIn("clear next step", self.create.call_args_list[0].kwargs["messages"][1]["content"])
        self.cli("--resume", first.run_id, code=1)
        self.create.assert_not_called()

    def test_exhausted_product_budget_requires_a_new_revision(self):
        self.cli("--idea", "Grow", answers=[PLAN] + [SPEC, REJECTED] * 3, code=1)
        parent = self.load()
        self.assertEqual(parent.stage, "stopped")
        self.cli("--resume", parent.run_id, code=1)
        self.cli("--revise", parent.run_id, "--target", "marketing", "--feedback", "Improve", code=1)
        self.cli("--revise", parent.run_id, "--target", "product", "--feedback", "Include seasonality",
                 answers=NORMAL[1:])
        child = self.load()
        self.assertEqual(child.spec_version, 4)
        self.assertEqual(child.product_attempts, 1)
        self.assertEqual(child.messages[0]["payload"]["previous"], SPEC)
        self.assertIn("Include seasonality", child.messages[0]["payload"]["issues"])
        self.assertEqual(self.load(parent.run_id), parent)

    def test_marketing_revision_creates_separate_draft_with_isolated_memory(self):
        parent = self.start()
        original = Path("drafts") / parent.run_id / "marketing_result.json"
        before = original.read_bytes()
        revised = {**COPY, "tagline": "Grow food on your balcony"}
        self.cli("--revise", parent.run_id, "--target", "marketing", "--feedback", "Mention a balcony",
                 answers=[revised, APPROVED, HTML_OK, COPY_OK])
        child = self.load()
        self.assertNotEqual(child.run_id, parent.run_id)
        self.assertEqual(child.parent_run_id, parent.run_id)
        self.assertEqual(child.marketing_result, revised)
        self.assertEqual(child.engineer_result, parent.engineer_result)
        self.assertEqual(child.messages[0]["payload"]["previous"], COPY)
        self.assertEqual(child.messages[0]["payload"]["issues"], ["Mention a balcony"])
        self.assertIn("Mention a balcony", self.create.call_args_list[-1].kwargs["messages"][1]["content"])
        self.assertTrue(all(message["run_id"] == child.run_id for message in child.messages))
        self.assertEqual(original.read_bytes(), before)
        self.assertEqual(self.load(parent.run_id), parent)
        self.assertEqual(self.create.call_count, 4)
        self.http.assert_not_called()

    def test_engineer_revision_reuses_copy_and_rechecks_both(self):
        parent = self.start()
        new_page = PAGE.replace("Plan beds", "Share beds")
        self.cli("--revise", parent.run_id, "--target", "engineer", "--feedback", "Highlight sharing",
                 answers=[new_page, HTML_OK, COPY_OK])
        child = self.load()
        self.assertEqual(child.marketing_result, COPY)
        self.assertEqual(child.messages[0]["payload"]["previous"], PAGE)
        self.assertIn("Share beds", child.engineer_result["html_preview"])
        self.assertEqual(self.create.call_count, 3)
        self.assertEqual(child.spec_version, parent.spec_version)

    def test_product_revision_after_a_copy_revision_uses_the_approved_brief(self):
        original = self.start()
        self.cli("--revise", original.run_id, "--target", "marketing", "--feedback", "Shorter",
                 answers=[COPY, APPROVED, HTML_OK, COPY_OK])
        copy_run = self.load()
        self.cli("--revise", copy_run.run_id, "--target", "product", "--feedback", "Add a calendar",
                 answers=NORMAL[1:])
        revised = self.load()
        self.assertEqual(revised.messages[0]["payload"]["previous"], SPEC)
        self.assertEqual(revised.spec_version, 2)
        self.assertEqual(revised.parent_run_id, copy_run.run_id)
        self.assertEqual(revised.receipts, {})

    def test_history_and_trace_work_without_keys_or_external_calls(self):
        run = self.start()
        del os.environ["GROQ_API_KEY"]
        self.assertIn(run.run_id, self.cli("--history"))
        output = self.cli("--show", run.run_id)
        self.assertIn("product_review -> engineer", output)
        self.assertNotIn(COPY["email_body"], output)
        raw = self.cli("--show", run.run_id, "--json")
        self.assertNotIn("private-test-key", raw)
        self.assertEqual(json.loads(raw)["messages"], run.messages)
        self.assertIn("Unknown run ID", self.cli("--show", "../../unexpected", code=1))
        self.assertIn("closed", self.cli("--resume", run.run_id, code=1))
        self.create.assert_not_called()
        self.http.assert_not_called()

    def test_save_failure_can_resume_without_groq_and_preserves_existing_edits(self):
        with patch("launchmind.workflow.save_draft", side_effect=OSError):
            self.cli("--idea", "Grow", answers=NORMAL, code=1)
        run = self.load()
        self.assertEqual((run.status, run.stage), ("failed", "save"))
        del os.environ["GROQ_API_KEY"]
        self.cli("--resume", run.run_id)
        self.create.assert_not_called()
        result = self.load().model_dump()
        folder = workflow.save_draft(result)
        edited = folder / "index.html"
        edited.write_text("local edit", encoding="utf-8")
        with self.assertRaises(FileExistsError):
            workflow.save_draft(result)
        self.assertEqual(edited.read_text(encoding="utf-8"), "local edit")

    def test_publish_records_receipts_but_never_replays_writes(self):
        os.environ.update(CONFIG)
        self.http.side_effect = responses()
        self.cli("--publish", answers=NORMAL)
        published = self.load()
        self.assertEqual(published.status, "published")
        self.assertEqual(published.receipts["summary"], "posted")
        self.assertNotIn(CONFIG["SENDGRID_TO_EMAIL"], published.model_dump_json())
        self.cli("--resume", published.run_id, code=1)
        self.assertEqual(self.http.call_count, 12)
        self.assertIn("accepted", self.cli("--show", published.run_id))

    def test_killed_publisher_retains_last_receipt_and_cannot_resend(self):
        os.environ.update(CONFIG)
        self.http.side_effect = responses()[:10] + [KeyboardInterrupt()]
        self.cli("--publish", answers=NORMAL, code=130)
        interrupted = self.load()
        self.assertEqual(interrupted.status, "publishing")
        self.assertEqual(interrupted.receipts["email"], "accepted")
        self.cli("--resume", interrupted.run_id, code=1)
        self.assertEqual(self.http.call_count, 11)

    def test_reject_ambiguous_commands(self):
        for options in (["--resume", "x", "--publish"], ["--revise", "x"],
                        ["--target", "marketing"], ["--idea", "x", "--history"]):
            with self.subTest(options=options), redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                cli.main(options)
        self.create.assert_not_called()

    def test_outdated_writer_cannot_replace_a_later_checkpoint(self):
        run = Launch(idea="Grow", model="demo")
        with History() as first, History() as second:
            first.save(run)
            stale = second.load(run.run_id)
            run.stage = "product"
            first.save(run)
            with self.assertRaises(HistoryError):
                second.save(stale)
            self.assertEqual(first.load(run.run_id).stage, "product")

    def test_incompatible_state_is_preserved_and_never_executed(self):
        run = self.start()
        with History() as store, store.db:
            store.db.execute("UPDATE runs SET snapshot=? WHERE id=?", ("bad JSON", run.run_id))
        self.assertIn("incompatible", self.cli("--resume", run.run_id, code=1))
        self.create.assert_not_called()
        with History() as store:
            self.assertEqual(store.db.execute("SELECT snapshot FROM runs").fetchone()[0], "bad JSON")
