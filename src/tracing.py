"""JSONL audit trace for real agent assignments and handoffs."""

from __future__ import annotations

import json
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class TraceLogger:
    def __init__(self, path: Path, *, reset: bool = False) -> None:
        self.path = Path(path)
        self._lock = threading.Lock()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if reset:
            self.path.write_text("", encoding="utf-8")

    def record(
        self,
        case_id: str,
        event: str,
        *,
        from_agent: str,
        to_agent: str | None = None,
        status: str = "success",
        payload_summary: dict[str, Any] | None = None,
    ) -> None:
        entry = {
            "case_id": case_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "event": event,
            "from_agent": from_agent,
            "to_agent": to_agent,
            "status": status,
            "payload_summary": payload_summary or {},
        }
        with self._lock:
            with self.path.open("a", encoding="utf-8", newline="\n") as handle:
                handle.write(
                    json.dumps(entry, ensure_ascii=False, separators=(",", ":"))
                )
                handle.write("\n")
