"""Verify publication order and failure handling without accessing any services."""

import json
import os
import ssl
from base64 import b64decode
from contextlib import chdir, redirect_stdout
from io import StringIO
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch

import requests

import main
import publishing
from agents.ceo_agent import run
from run_history import History
from tests.test_workflow import COPY, NORMAL, completion

CONFIG = {
    "GROQ_API_KEY": "offline", "GITHUB_REPO": "local/example", "GITHUB_TOKEN": "offline",
    "SENDGRID_API_KEY": "offline", "SENDGRID_FROM_EMAIL": "from@example.invalid",
    "SENDGRID_TO_EMAIL": "to@example.invalid", "SLACK_BOT_TOKEN": "offline",
}


def response(status, **data):
    return Mock(status_code=status, json=Mock(return_value=data))


def responses():
    return [
        response(200, default_branch="trunk"),
        response(200, object={"sha": "base"}),
        response(201),
        response(404),
        response(201, commit={"sha": "commit"}),
        response(201, number=1, html_url="https://github.com/local/example/issues/1"),
        response(201, number=2, html_url="https://github.com/local/example/pull/2"),
        response(201), response(201),  # Both QA comments
        response(202), response(200, ok=True), response(200, ok=True),
    ]


class PublishingTests(TestCase):
    def setUp(self):
        self.enterContext(chdir(self.enterContext(TemporaryDirectory())))
        self.enterContext(patch.dict(os.environ, CONFIG, clear=True))
        self.enterContext(patch("main.load_dotenv"))
        self.http = self.enterContext(patch("publishing.requests.request"))
        sdk = self.enterContext(patch("llm_utils.Groq"))
        self.generate = sdk.return_value.__enter__.return_value.chat.completions.create
        self.generate.side_effect = [completion(answer) for answer in NORMAL]
        self.result = run("A gardening app called Grow")
        self.assertEqual(self.result["status"], "ready")
        self.http.assert_not_called()

    def test_publishes_once_in_order_with_reviewed_content_and_verified_tls(self):
        context = ssl._create_default_https_context
        self.http.side_effect = responses()
        publishing.publish(self.result)
        calls = self.http.call_args_list
        self.assertEqual(len(calls), 12)
        self.assertTrue(calls[1].args[1].endswith("/git/ref/heads/trunk"))
        self.assertEqual(calls[6].kwargs["json"]["base"], "trunk")
        self.assertIn("Closes #1", calls[6].kwargs["json"]["body"])
        page = b64decode(calls[4].kwargs["json"]["content"]).decode()
        self.assertEqual(page, self.result["engineer_result"]["html_preview"])
        self.assertTrue(calls[7].args[1].endswith("/issues/2/comments"))
        email = calls[9].kwargs["json"]
        self.assertEqual(email["content"], [{"type": "text/plain", "value": COPY["email_body"]}])
        self.assertEqual(email["subject"], COPY["email_subject"])
        self.assertEqual(self.generate.call_count, len(NORMAL))
        self.assertEqual(self.result["receipts"]["email"], "accepted")
        self.assertIn("Grow", json.dumps(calls[10].kwargs["json"]))
        self.assertEqual(self.result["receipts"]["summary"], "posted")
        self.assertEqual(self.result["status"], "published")
        with self.assertRaises(RuntimeError):
            publishing.publish(self.result)
        self.assertEqual(self.http.call_count, 12)
        self.assertIs(ssl._create_default_https_context, context)
        for call in calls:
            self.assertTrue(call.kwargs.get("verify", True))
            self.assertIn("timeout", call.kwargs)
            self.assertFalse(call.kwargs["allow_redirects"])

    def test_update_existing_page_uses_blob_sha(self):
        replies = responses()
        replies[3] = response(200, sha="previous-blob")
        self.http.side_effect = replies
        publishing.publish(self.result)
        self.assertEqual(self.http.call_args_list[4].kwargs["json"]["sha"], "previous-blob")

    def test_review_failure_prevents_all_writes(self):
        self.result["qa_result"]["overall_verdict"] = "fail"
        with self.assertRaises(RuntimeError):
            publishing.publish(self.result)
        self.http.assert_not_called()

    def test_missing_settings_stop_before_new_generation(self):
        del os.environ["SENDGRID_TO_EMAIL"]
        self.generate.reset_mock()
        with redirect_stdout(StringIO()):
            self.assertEqual(main.main(["--publish"]), 1)
        self.generate.assert_not_called()
        self.http.assert_not_called()

    def test_failures_stop_at_the_first_unconfirmed_step(self):
        cases = [
            (2, response(422)), (4, response(500)), (5, response(403)),
            (4, response(201, commit={"sha": None})), (6, response(201, number=2, html_url=None)),
            (6, response(422)), (7, response(403)), (8, response(401)),
            (9, response(400)), (9, requests.Timeout("private provider error")),
            (10, response(200, ok=False)), (11, response(200, ok=False)),
        ]
        for index, failure in cases:
            with self.subTest(index=index):
                self.http.reset_mock()
                self.http.side_effect = responses()[:index] + [failure]
                result = {**self.result, "receipts": {}}
                with self.assertRaises(RuntimeError) as failure_info:
                    publishing.publish(result)
                self.assertEqual(result["status"], "failed")
                self.assertNotIn("private", str(failure_info.exception))
                self.assertEqual(self.http.call_count, index + 1)
                self.assertNotIn("summary", result["receipts"])
                self.assertEqual("email" in result["receipts"], index > 9)

    def test_partial_publication_has_nonzero_exit_and_visible_receipts(self):
        self.http.side_effect = responses()[:10] + [response(200, ok=False)]
        output = StringIO()
        self.generate.side_effect = [completion(answer) for answer in NORMAL]
        with redirect_stdout(output):
            self.assertEqual(main.main(["--publish"]), 1)
            with History() as history:
                saved = history.load(history.recent()[0]["id"])
            self.assertEqual(saved.status, "publish_failed")
            self.assertEqual(saved.receipts["email"], "accepted")
            self.assertNotIn("announcement", saved.receipts)
            self.assertEqual(main.main(["--resume", saved.run_id]), 1)
            self.assertEqual(self.http.call_count, 11)
        self.assertIn('"email": "accepted"', output.getvalue())
        self.assertNotIn("Published:", output.getvalue())
