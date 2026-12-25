"""Draft generation, file storage and publication shared by both interfaces."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

from launchmind import publishing
from launchmind.agents.ceo_agent import run as run_ceo


def save_draft(result):
    """Install all four files together. Never overwrite an edited draft on resume."""
    folder = Path("drafts") / result["run_id"]
    files = {"index.html": result["engineer_result"]["html_preview"]}
    for key in ("product_spec", "marketing_result", "qa_result"):
        files[f"{key}.json"] = json.dumps(result[key], indent=2, ensure_ascii=False)
    if folder.exists():
        if all((folder / name).read_bytes() == text.encode() for name, text in files.items()):
            return folder
        raise FileExistsError("Different draft already exists")
    folder.parent.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=folder.parent) as tmp:
        staging = Path(tmp) / "draft"
        staging.mkdir()
        for name, text in files.items():
            (staging / name).write_bytes(text.encode())
        staging.rename(folder)
    return folder


def publish_run(run, result, history):
    # Persist the boundary before any external write, even if the process is killed.
    run.stage, run.status = "publish", "publishing"
    run.record("publish", "started")
    history.save(run)

    def receipt(key, value):
        run.receipts[key] = value
        run.record("publish", key)
        history.save(run)

    try:
        publishing.publish(result, on_receipt=receipt)
    except RuntimeError as exc:
        run.status, run.error = "publish_failed", str(exc)
        run.record("publish", run.status, run.error)
        history.save(run)
        print(f"Publishing stopped: {exc}")
        print("Confirmed actions:", json.dumps(run.receipts))
        return 1
    run.stage, run.status = "done", "published"
    run.record("publish", run.status)
    history.save(run)
    print("Published:", json.dumps(run.receipts))
    return 0


def generate_draft(run, history, *, publish=False):
    """Shared entry point for CLI and background dashboard generation."""
    print(f"Run {run.run_id} starting at {run.stage}", flush=True)
    try:
        result = run_ceo(run.idea, launch=run, checkpoint=history.save)
    except KeyboardInterrupt:
        history.interrupted(run.run_id)
        raise
    if result["status"] != "ready":
        print(f"{result['status']}: {result['error']}")
        print(f"Inspect: python main.py --show {run.run_id}")
        return 1

    try:
        folder = save_draft(result)
    except OSError:
        run.status, run.error = "failed", "Could not save the draft. Publishing blocked."
        run.record("save", run.status, run.error)
        history.save(run)
        print(run.error)
        return 1
    print(f"Reviewed draft saved to {folder}")
    run.record("save", "ready")
    if publish:
        return publish_run(run, result, history)
    run.stage = "done"
    history.save(run)
    print("Draft only. No GitHub, email or Slack actions.")
    return 0
