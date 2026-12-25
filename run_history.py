"""Local CLI and dashboard checkpoints. Each transaction saves a complete run snapshot."""

import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, ValidationError


def now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


class Event(BaseModel):
    stage: str
    outcome: str
    detail: str = ""
    elapsed_ms: int = 0
    at: str = Field(default_factory=now)


Stage = Literal[
    "plan", "product", "product_review", "engineer", "marketing", "marketing_review",
    "qa_html", "qa_copy", "save", "publish", "done", "stopped",
]
Status = Literal[
    "running", "interrupted", "failed", "needs_review", "ready", "publishing", "published", "publish_failed",
]


class Launch(BaseModel):
    """Everything needed to continue, without credentials or raw provider responses."""

    model_config = ConfigDict(extra="forbid", strict=True, validate_assignment=True)
    schema_version: Literal[1] = 1
    run_id: str = Field(default_factory=lambda: uuid4().hex, pattern="^[0-9a-f]{32}$")
    idea: str
    model: str
    created_at: str = Field(default_factory=now)
    status: Status = "running"
    stage: Stage = "plan"
    error: str | None = None
    parent_run_id: str | None = None
    target: Literal["product", "engineer", "marketing"] | None = None
    feedback: str | None = None
    messages: list[dict] = Field(default_factory=list)
    events: list[Event] = Field(default_factory=list)
    receipts: dict[str, str] = Field(default_factory=dict)

    plan: dict | None = None
    candidate: dict | None = None
    spec_version: int = 0
    product_attempts: int = 0
    qa_attempts: int = 0
    product_spec: dict | None = None
    engineer_result: dict | None = None
    marketing_result: dict | None = None
    qa_result: dict | None = None
    html_review: dict | None = None
    product_issues: list[str] = Field(default_factory=list)
    html_issues: list[str] = Field(default_factory=list)
    copy_issues: list[str] = Field(default_factory=list)
    marketing_objections: list[str] = Field(default_factory=list)

    def record(self, stage, outcome, detail="", elapsed_ms=0):
        self.events.append(Event(stage=stage, outcome=outcome, detail=detail, elapsed_ms=elapsed_ms))

    @property
    def resumable(self):
        return self.stage not in ("publish", "done", "stopped")


class HistoryError(Exception):
    pass


class History:
    def __init__(self, path=Path(".launchmind/history.sqlite3")):
        path = Path(path)
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.db = sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row
        self.versions = {}
        self.db.execute("""
            CREATE TABLE IF NOT EXISTS runs (
                id TEXT PRIMARY KEY, updated TEXT NOT NULL, status TEXT NOT NULL,
                stage TEXT NOT NULL, idea TEXT NOT NULL, version INTEGER NOT NULL,
                snapshot TEXT NOT NULL
            )
        """)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.db.close()

    def recent(self, limit=20):
        # A human decision is the last event on a reviewed, unpublished draft.
        # Select just its outcome so the dashboard doesn't load every page and prompt.
        return self.db.execute(
            """SELECT id, updated, status, stage, idea,
                      CASE WHEN status='ready' AND json_valid(snapshot) THEN
                          CASE WHEN json_extract(snapshot, '$.events[#-1].stage')='review'
                               THEN json_extract(snapshot, '$.events[#-1].outcome') END
                      END AS review
               FROM runs ORDER BY updated DESC, rowid DESC LIMIT ?""",
            (limit,),
        ).fetchall()

    def load(self, run_id):
        row = self.db.execute("SELECT version, snapshot FROM runs WHERE id = ?", (run_id,)).fetchone()
        if row is None:
            raise HistoryError("Unknown run ID. Use --history to list local runs.")
        try:
            run = Launch.model_validate_json(row["snapshot"])
        except ValidationError:
            raise HistoryError("Unreadable or incompatible checkpoint. Original data preserved.") from None
        if run.run_id != run_id:
            raise HistoryError("Checkpoint ID mismatch.")
        self.versions[run_id] = row["version"]
        return run

    def save(self, run):
        # A stale process must stop before overwriting another invocation's progress.
        version = self.versions.get(run.run_id, 0)
        values = (now(), run.status, run.stage, run.idea, run.model_dump_json(), run.run_id)
        with self.db:
            if version == 0:
                self.db.execute(
                    "INSERT INTO runs(updated,status,stage,idea,snapshot,id,version) VALUES(?,?,?,?,?,?,1)",
                    values,
                )
            else:
                updated = self.db.execute(
                    """UPDATE runs SET updated=?, status=?, stage=?, idea=?, snapshot=?, version=version+1
                       WHERE id=? AND version=?""",
                    (*values, version),
                )
                if updated.rowcount != 1:
                    raise HistoryError("Another process updated this run. Inspect it with --show.")
        self.versions[run.run_id] = version + 1

    def interrupted(self, run_id):
        """Mark the last complete snapshot, discarding any half-finished action."""
        expected = self.versions.get(run_id)
        if expected is None:
            return
        snapshot = self.load(run_id)
        if expected == self.versions[run_id] and snapshot.status == "running":
            snapshot.status = "interrupted"
            snapshot.record(snapshot.stage, "interrupted")
            self.save(snapshot)
