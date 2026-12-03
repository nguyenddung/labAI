from __future__ import annotations

import json
import re
from pathlib import Path

from fastapi.testclient import TestClient

from app import logging_config
from app.main import app
from app.pii import hash_user_id


def test_chat_logs_context_and_scrubs_pii(monkeypatch, tmp_path: Path) -> None:
    log_path = tmp_path / "logs.jsonl"
    monkeypatch.setattr(logging_config, "LOG_PATH", log_path)
    request_id = "req-a1b2c3d4"
    message = "Email student@vinuni.edu.vn or call 090 123 4567"

    with TestClient(app) as client:
        response = client.post(
            "/chat",
            headers={"x-request-id": request_id},
            json={
                "user_id": "student-01",
                "session_id": "session-01",
                "feature": "qa",
                "message": message,
            },
        )

    assert response.status_code == 200
    assert response.headers["x-request-id"] == request_id
    assert float(response.headers["x-response-time-ms"]) >= 0
    assert response.json()["correlation_id"] == request_id

    raw_logs = log_path.read_text(encoding="utf-8")
    assert "student@vinuni.edu.vn" not in raw_logs
    assert "090 123 4567" not in raw_logs
    records = [json.loads(line) for line in raw_logs.splitlines()]
    request_log = next(record for record in records if record["event"] == "request_received")
    assert request_log["correlation_id"] == request_id
    assert request_log["user_id_hash"] == hash_user_id("student-01")
    assert request_log["session_id"] == "session-01"
    assert request_log["feature"] == "qa"
    assert request_log["model"]
    assert request_log["env"] == "dev"


def test_invalid_request_id_is_replaced() -> None:
    with TestClient(app) as client:
        response = client.get("/health", headers={"x-request-id": "unsafe-value"})

    generated_id = response.headers["x-request-id"]
    assert re.fullmatch(r"req-[0-9a-f]{8}", generated_id)
    assert generated_id != "unsafe-value"
