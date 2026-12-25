"""Synchronous, per-run message bus. There is no shared backlog across launches."""

from copy import deepcopy
from datetime import datetime, timezone
from uuid import uuid4


class MessageBus:
    def __init__(self, run_id=None, log=None):
        self.run_id = run_id or uuid4().hex
        self.log = log if log is not None else []

    def send(self, sender, recipient, kind, payload, parent_id=None):
        message = {
            "run_id": self.run_id,
            "message_id": uuid4().hex,
            "from_agent": sender,
            "to_agent": recipient,
            "message_type": kind,
            "payload": deepcopy(payload),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "parent_message_id": parent_id,
        }
        self.log.append(deepcopy(message))
        return message

    def request(self, role, handler, payload, parent_id=None):
        """Dispatch exactly one task and correlate its result to that task."""
        kind = "revision_request" if payload.get("issues") else "task"
        task = self.send("ceo", role, kind, payload, parent_id)
        result = handler(task)
        return self.send(role, "ceo", "result", result, task["message_id"])
