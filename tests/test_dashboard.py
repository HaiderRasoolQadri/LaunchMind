"""Exercise the local HTTP interface, workflow, and storage with no remote calls."""

import json
import os
import threading
import time
from contextlib import chdir, redirect_stdout
from http.client import HTTPConnection
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from launchmind.dashboard.server import make_server
from launchmind.run_history import History
from tests.fixtures import CONFIG, NORMAL, completion, responses


class DashboardTests(TestCase):
    def setUp(self):
        self.enterContext(chdir(self.enterContext(TemporaryDirectory())))
        self.enterContext(redirect_stdout(StringIO()))
        self.enterContext(patch.dict(os.environ, CONFIG, clear=True))
        self.http = self.enterContext(patch("launchmind.publishing.requests.request"))
        self.http.side_effect = AssertionError("Unexpected external request")
        sdk = self.enterContext(patch("launchmind.llm_utils.Groq"))
        self.generate = sdk.return_value.__enter__.return_value.chat.completions.create
        self.answers(NORMAL)
        self.server = self.enterContext(make_server(0))
        thread = threading.Thread(target=self.server.serve_forever, args=(0.01,), daemon=True)
        thread.start()
        self.addCleanup(thread.join, 5)
        self.addCleanup(self.server.shutdown)
        self.addCleanup(self.wait_for_job)

    def answers(self, script):
        self.generate.side_effect = [completion(item) for item in script]

    def wait_for_job(self):
        deadline = time.monotonic() + 5
        while self.server.app.busy and time.monotonic() < deadline:
            time.sleep(0.01)
        self.assertIsNone(self.server.app.busy)

    def request(self, path, data=None, *, status=200, **headers):
        client = HTTPConnection(*self.server.server_address, timeout=5)
        try:
            if data is None:
                client.request("GET", path, headers=headers)
            else:
                headers.setdefault("X-LaunchMind", "dashboard")
                headers.setdefault("Content-Type", "application/json")
                client.request("POST", path, body=json.dumps(data), headers=headers)
            response = client.getresponse()
            body = response.read()
            self.assertEqual(response.status, status, body[:150])
            if response.headers.get_content_type() == "application/json":
                return json.loads(body)
            return body
        finally:
            client.close()

    def job(self, action="new", **data):
        result = self.request("/api/" + action, data or {"idea": "Grow, a gardening app"})
        self.wait_for_job()
        return self.detail(result["id"])

    def detail(self, run_id):
        return self.request("/api/runs/" + run_id)

    @staticmethod
    def ref(run):
        return {"id": run["run_id"], "version": run["version"]}

    def test_example_is_static_and_separate_from_local_history(self):
        self.assertIn(b"LaunchMind", self.request("/"))
        self.assertIn(b"Agent workflow", self.request("/app.js"))
        self.assertIn(b"TutorConnect", self.request("/example.html"))
        self.assertEqual(self.request("/example.json")["run_id"], "demo")
        page = self.request("/outputs/demo/index.html")
        self.assertIn(b"data:image/png;base64,", page)
        self.assertNotIn(b"/books.png", page)
        self.request("/outputs/demo/messages.json", status=404)
        for path in ("/.env", "/../.env", "/.launchmind/history.sqlite3", "/api/runs/demo"):
            self.request(path, status=404)
        self.request("/api/approve", {"id": "demo", "version": 1}, status=409)
        workspace = self.request("/api/workspace")
        self.assertEqual(workspace["runs"], [])
        self.assertNotIn("offline", json.dumps(workspace))
        self.assertNotIn("@example.invalid", json.dumps(workspace))
        self.http.assert_not_called()
        self.generate.assert_not_called()

    def test_bundled_assets_resolve_without_exposing_project_files(self):
        # The server runs in a temporary working directory, like an external launcher.
        self.assertIn(b"/agents.png", self.request("/app.css"))
        for path in ("/agents.png", "/books.png"):
            with self.subTest(path=path):
                self.assertTrue(self.request(path).startswith(b"\x89PNG\r\n\x1a\n"))
        for path in ("/server.py", "/docs/artwork.md", "/launchmind/dashboard/server.py"):
            with self.subTest(path=path):
                self.request(path, status=404)

    def test_refuse_untrusted_or_invalid_requests_before_creating_a_run(self):
        self.request("/api/workspace", Host="external.invalid", status=403)
        for headers in ({"Origin": "https://external.invalid"}, {"X-LaunchMind": ""},
                        {"Content-Type": "text/plain"}):
            self.request("/api/new", {"idea": "Grow"}, status=403, **headers)
        self.request("/api/new", ["Grow"], status=400)
        for idea in ("  ", "x" * 2001, None):
            self.request("/api/new", {"idea": idea}, status=409)
        del os.environ["GROQ_API_KEY"]
        self.request("/api/new", {"idea": "Grow"}, status=409)
        self.assertFalse(self.request("/api/workspace")["runs"])
        self.generate.assert_not_called()

    def test_draft_and_approval_are_local_and_versioned(self):
        draft = self.job()
        self.assertEqual(draft["status"], "ready")
        self.assertFalse(draft["active"])
        self.assertNotIn("messages", draft)
        self.assertNotIn("source", draft["engineer_result"])
        self.assertNotIn("candidate", draft)
        page = Path("drafts", draft["run_id"], "index.html")
        self.assertEqual(draft["engineer_result"]["html_preview"], page.read_text(encoding="utf8"))
        folder = "/outputs/" + draft["run_id"] + "/"
        self.assertEqual(self.request(folder + "index.html"), page.read_bytes())
        for key in ("product_spec", "marketing_result", "qa_result"):
            self.assertEqual(self.request(folder + key + ".json"), draft[key])
        approved = self.job("approve", **self.ref(draft))
        self.assertEqual(approved["review"], "approved")
        self.assertEqual(self.request("/api/workspace")["runs"][0]["review"], "approved")
        self.request("/api/approve", self.ref(draft), status=409)
        self.request("/api/approve", self.ref(approved), status=409)
        self.request("/api/publish", dict(self.ref(approved), confirm="PUBLISH"), status=409)
        self.http.assert_not_called()

    def test_revision_preserves_parent_and_requires_fresh_approval(self):
        draft = self.job()
        self.answers(NORMAL[4:])
        child = self.job("revise", **self.ref(draft), target="marketing", feedback="Focus on herbs")
        self.assertEqual(child["parent_run_id"], draft["run_id"])
        self.assertIsNone(child["review"])
        self.assertEqual(child["status"], "ready")
        self.assertEqual(child["engineer_result"], draft["engineer_result"])
        parent = self.detail(draft["run_id"])
        self.assertEqual(parent["review"], "changes_requested")
        self.request("/api/approve", self.ref(parent), status=409)
        self.http.assert_not_called()

    def test_failed_generation_can_resume_but_cannot_be_approved(self):
        self.answers([NORMAL[0], "invalid"])
        failed = self.job()
        self.assertEqual(failed["stage"], "product")
        self.request("/api/approve", self.ref(failed), status=409)
        self.answers(NORMAL[1:])
        draft = self.job("resume", **self.ref(failed))
        self.assertEqual(draft["run_id"], failed["run_id"])
        self.assertEqual(draft["status"], "ready")
        with History() as history:
            run = history.load(draft["run_id"])
            run.qa_result["overall_verdict"] = "fail"
            history.save(run)
        self.request("/api/approve", self.ref(self.detail(run.run_id)), status=409)
        self.http.assert_not_called()

    def test_active_job_blocks_overlapping_launches(self):
        release = threading.Event()
        with patch("launchmind.dashboard.server.generate_draft", side_effect=lambda *_: release.wait(4)):
            try:
                result = self.request("/api/new", {"idea": "Grow"})
                self.assertEqual(self.request("/api/workspace")["active"], result["id"])
                self.assertTrue(self.detail(result["id"])["active"])
                self.request("/api/new", {"idea": "Another launch"}, status=409)
            finally:
                release.set()
                self.wait_for_job()

    def test_enabled_publishing_requires_review_confirmation_and_unchanged_files(self):
        self.server.app.allow_publish = True
        draft = self.job()
        self.request("/api/publish", dict(self.ref(draft), confirm="PUBLISH"), status=409)
        approved = self.job("approve", **self.ref(draft))
        self.request("/api/publish", dict(self.ref(approved), confirm="yes"), status=409)
        page = Path("drafts", draft["run_id"], "index.html")
        original = page.read_bytes()
        page.write_bytes(b"Edited")
        self.request("/api/publish", dict(self.ref(approved), confirm="PUBLISH"), status=500)
        self.assertEqual(page.read_bytes(), b"Edited")
        self.http.assert_not_called()
        page.write_bytes(original)
        self.http.side_effect = responses()
        published = self.job("publish", **self.ref(approved), confirm="PUBLISH")
        self.assertEqual(published["status"], "published")
        self.assertEqual(published["receipts"]["summary"], "posted")
        self.request("/api/publish", dict(self.ref(published), confirm="PUBLISH"), status=409)
        self.assertEqual(self.http.call_count, 12)
