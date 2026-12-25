"""Local LaunchMind dashboard. Run with the project's Python interpreter."""

import argparse
import base64
import json
import os
import re
import sqlite3
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import load_dotenv

from launchmind import PROJECT_ROOT, publishing
from launchmind.agents.ceo_agent import revise
from launchmind.llm_utils import current_model
from launchmind.run_history import History, HistoryError, Launch
from launchmind.workflow import generate_draft, publish_run, save_draft

STATIC = Path(__file__).resolve().parent / "static"
DEMO = Path(__file__).resolve().parent / "demo"

# Keep public URLs stable and serve only these bundled assets.
ASSETS = {
    "/": STATIC / "index.html",
    "/app.js": STATIC / "app.js",
    "/app.css": STATIC / "app.css",
    "/agents.png": STATIC / "agents.png",
    "/books.png": DEMO / "books.png",
    "/example.html": DEMO / "tutorconnect.html",
    "/example.json": DEMO / "tutorconnect.json",
}
MIME = {".html": "text/html", ".js": "text/javascript", ".css": "text/css",
        ".json": "application/json", ".png": "image/png"}
OUTPUTS = {"index.html", "product_spec.json", "marketing_result.json", "qa_result.json"}


def review_state(run):
    return next((e.outcome for e in reversed(run.events) if e.stage == "review"), None)


def required(data, key, limit=2000):
    value = data.get(key)
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise HistoryError(f"Enter a valid {key} (up to {limit} characters).")
    return value.strip()


def configuration():
    def configured(*keys):
        return all(os.getenv(key, "").strip() for key in keys)

    return {
        "model": current_model(),
        "groq": configured("GROQ_API_KEY"),
        "github": configured("GITHUB_REPO", "GITHUB_TOKEN"),
        "slack": configured("SLACK_BOT_TOKEN"),
        "sendgrid": configured("SENDGRID_API_KEY", "SENDGRID_FROM_EMAIL", "SENDGRID_TO_EMAIL"),
        "repo": os.getenv("GITHUB_REPO", ""),
        "channel": os.getenv("SLACK_CHANNEL") or "#launches",
    }


class Dashboard:
    def __init__(self, allow_publish=False):
        self.allow_publish = allow_publish
        self.lock = threading.Lock()
        self.busy = None

    def workspace(self):
        with History() as history:
            runs = [dict(row) for row in history.recent(limit=-1)]
        return {"config": configuration(), "runs": runs, "active": self.busy,
                "allow_publish": self.allow_publish}

    def detail(self, run_id):
        with History() as history:
            run = history.load(run_id)
            hidden = {"messages": True, "candidate": True, "engineer_result": {"source"}}
            return {**run.model_dump(exclude=hidden), "review": review_state(run),
                    "version": history.versions[run_id], "active": self.busy == run_id}

    def output(self, run_id, name):
        """Use the same reviewed content for the preview and the downloaded file."""
        if run_id == "demo":
            if name == "index.html":
                # Embed the illustration so the downloaded example works offline.
                image = base64.b64encode(ASSETS["/books.png"].read_bytes())
                page = ASSETS["/example.html"].read_bytes()
                return page.replace(b"/books.png", b"data:image/png;base64," + image)
            data = json.loads(ASSETS["/example.json"].read_bytes())
        else:
            data = self.detail(run_id)
        if name == "index.html":
            html = (data.get("engineer_result") or {}).get("html_preview")
            if html:
                return html.encode()
        elif name in OUTPUTS:
            value = data.get(Path(name).stem)
            if value:
                return json.dumps(value, indent=2, ensure_ascii=False).encode()
        raise HistoryError("This output is unavailable.")

    def action(self, action, data):
        with self.lock, History() as history:
            if self.busy:
                raise HistoryError("A launch is in progress. Wait for it to finish.")
            if action in ("new", "revise") and not configuration()["groq"]:
                raise HistoryError("Set GROQ_API_KEY in .env and restart the dashboard first.")
            if action == "new":
                run = Launch(idea=required(data, "idea"), model=current_model())
            else:
                run = history.load(required(data, "id", 32))
                if history.versions[run.run_id] != data.get("version"):
                    raise HistoryError("This run changed. Refresh before continuing.")
                if action == "resume":
                    if not run.resumable:
                        raise HistoryError("This run cannot be resumed.")
                    if run.stage != "save" and not configuration()["groq"]:
                        raise HistoryError("Set GROQ_API_KEY in .env and restart the dashboard first.")
                    run.model = current_model()
                    run.record("resume", run.stage, f"Model: {run.model}")
                elif action == "revise":
                    target = data.get("target")
                    if target not in ("product", "engineer", "marketing"):
                        raise HistoryError("Select the agent that should revise this draft.")
                    child = revise(run, target, required(data, "feedback"))
                    if run.status == "ready":
                        run.record("review", "changes_requested", f"Revision assigned to {target}.")
                        history.save(run)
                    run = child
                elif action in ("approve", "publish"):
                    if (run.status != "ready" or run.stage != "done" or run.receipts
                            or not run.qa_result or run.qa_result.get("overall_verdict") != "pass"
                            or run.html_issues or run.copy_issues or not run.product_spec
                            or not run.marketing_result or not run.engineer_result
                            or not run.engineer_result.get("html_preview")
                            or run.engineer_result.get("issues") or run.qa_result.get("html_issues")
                            or run.qa_result.get("copy_issues")):
                        raise HistoryError("Only a completed draft that passed QA can be approved.")
                    if action == "approve":
                        if review_state(run):
                            raise HistoryError("This review has already been decided.")
                        run.record("review", "approved", "Approved locally. No external actions taken.")
                        history.save(run)
                        return run.run_id
                    if not self.allow_publish or review_state(run) != "approved":
                        raise HistoryError("Publishing requires an enabled server and explicit approval.")
                    if data.get("confirm") != "PUBLISH":
                        raise HistoryError("Type PUBLISH to confirm.")
                    publishing.validate_config()
                    save_draft(run.model_dump())  # Refuse local edits to the approved files.
                else:
                    raise HistoryError("Unknown action.")

            if action != "publish":
                run.status, run.error = "running", None
                history.save(run)
            self.busy = run.run_id
            threading.Thread(
                target=self._work, args=(run.run_id, history.versions[run.run_id], action),
                daemon=True,
            ).start()
            return run.run_id

    def _work(self, run_id, version, action):
        try:
            with History() as history:
                run = history.load(run_id)
                if history.versions[run_id] != version:
                    return
                if action == "publish":
                    publish_run(run, run.model_dump(), history)
                else:
                    generate_draft(run, history)
        except (HistoryError, sqlite3.Error, OSError):
            print("Dashboard job stopped. Check local history before continuing.", flush=True)
        finally:
            with self.lock:
                self.busy = None


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def send(self, status, body, mime="application/json"):
        if not isinstance(body, bytes):
            body = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", mime if mime == "image/png" else mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "private, max-age=3600" if mime == "image/png" else "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "same-origin")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        policy = ("default-src 'self'; object-src 'none'; frame-ancestors 'self'; "
                  "base-uri 'none'; form-action 'none'; style-src 'self' 'unsafe-inline'; "
                  "img-src 'self' data:; frame-src 'self'")
        if self.path.startswith("/outputs/") and mime == "text/html":
            policy = ("sandbox; default-src 'none'; style-src 'unsafe-inline'; img-src data:; "
                      "frame-ancestors 'self'; base-uri 'none'; form-action 'none'")
        self.send_header("Content-Security-Policy", policy)
        self.end_headers()
        self.wfile.write(body)

    def local(self):
        hosts = {f"{name}:{self.server.server_port}" for name in ("localhost", "127.0.0.1")}
        host = self.headers.get("Host")
        return host in hosts and self.headers.get("Origin", f"http://{host}") == f"http://{host}"

    def do_GET(self):
        if not self.local():
            return self.send(403, {"error": "Local requests only."})
        path = urlsplit(self.path).path
        try:
            if path in ASSETS:
                asset = ASSETS[path]
                return self.send(200, asset.read_bytes(), MIME[asset.suffix])
            if path == "/api/workspace":
                return self.send(200, self.server.app.workspace())
            output = re.fullmatch(r"/outputs/(demo|[a-f0-9]{32})/([a-z_.]+)", path)
            if output and output[2] in OUTPUTS:
                body = self.server.app.output(output[1], output[2])
                return self.send(200, body, MIME[Path(output[2]).suffix])
            match = re.fullmatch(r"/api/runs/([a-f0-9]{32})", path)
            if match:
                return self.send(200, self.server.app.detail(match[1]))
            return self.send(404, {"error": "Not found."})
        except HistoryError as exc:
            self.send(404, {"error": str(exc)})
        except (OSError, sqlite3.Error):
            self.send(500, {"error": "Cannot read local files."})

    def do_POST(self):
        if (not self.local() or self.headers.get("X-LaunchMind") != "dashboard"
                or self.headers.get_content_type() != "application/json"):
            return self.send(403, {"error": "Only local dashboard actions are allowed."})
        if not re.fullmatch(r"/api/(new|resume|revise|approve|publish)", self.path):
            return self.send(404, {"error": "Not found."})
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 16384:
                raise ValueError
            data = json.loads(self.rfile.read(size))
            if not isinstance(data, dict):
                raise ValueError
            run_id = self.server.app.action(self.path[5:], data)
            self.send(200, {"id": run_id})
        except (HistoryError, RuntimeError) as exc:
            self.send(409, {"error": str(exc)})
        except ValueError:
            self.send(400, {"error": "Invalid request."})
        except (OSError, sqlite3.Error):
            self.send(500, {"error": "Cannot save this run. Check permissions or edited draft files."})


class LocalServer(ThreadingHTTPServer):
    # On Windows SO_REUSEADDR can let two dashboards serve the same port.
    allow_reuse_address = os.name != "nt"


def make_server(port=8765, *, allow_publish=False):
    server = LocalServer(("127.0.0.1", port), Handler)
    server.app = Dashboard(allow_publish)
    return server


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--allow-publish", action="store_true",
                        help="Enable live publication after approval and typed confirmation")
    args = parser.parse_args(argv)
    os.chdir(PROJECT_ROOT)
    load_dotenv(PROJECT_ROOT / ".env")
    with make_server(args.port, allow_publish=args.allow_publish) as server:
        print(f"LaunchMind at http://127.0.0.1:{server.server_port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
