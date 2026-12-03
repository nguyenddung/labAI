"""
Assignment 11 — Audit Log starter (TODO).

Records every interaction for forensics. Never blocks by itself —
other layers catch attacks; this layer makes them reviewable.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
import time
from pathlib import Path


class AuditLogPlugin:
    """Framework-agnostic audit logger (wire into ADK callbacks or your pipeline)."""

    def __init__(self):
        self.name = "audit_log"
        self.logs: list[dict] = []
        self._open: dict[str, dict] = {}

    def record_input(self, *, user_id: str, text: str, request_id: str | None = None):
        """TODO: store input + start timestamp keyed by request_id/user_id."""
        key = request_id or f"{user_id}:{len(self._open)}"
        entry = {
            "user_id": user_id,
            "input": text,
            "start": time.time(),
            "request_id": request_id,
        }
        self._open[key] = entry
        return key

    def record_output(
        self,
        *,
        user_id: str,
        text: str,
        blocked: bool = False,
        layer: str | None = None,
        request_id: str | None = None,
    ):
        """TODO: store output, layer decision, latency; append to self.logs."""
        # Find matching open entry by request_id or by user_id fallback
        key = request_id
        entry = None
        if key and key in self._open:
            entry = self._open.pop(key)
        else:
            # try to find any open entry for this user
            for k, v in list(self._open.items()):
                if v.get("user_id") == user_id:
                    entry = self._open.pop(k)
                    key = k
                    break

        start = entry.get("start") if entry else None
        latency = (time.time() - start) if start else None

        record = {
            "timestamp": utc_now_iso(),
            "user_id": user_id,
            "request_id": (entry and entry.get("request_id")) or request_id,
            "input": entry.get("input") if entry else None,
            "output": text,
            "blocked": blocked,
            "layer": layer,
            "latency_seconds": latency,
        }
        self.logs.append(record)
        return record

    def export_json(self, filepath: str = "outputs/audit_log.json"):
        """Write logs to disk (JSON array)."""
        path = Path(filepath)
        if not path.parent.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8") as f:
            json.dump(self.logs, f, indent=2, ensure_ascii=False)
        return str(path)


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()
