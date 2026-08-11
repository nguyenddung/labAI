from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import yaml


REPO_ROOT = Path(__file__).resolve().parents[1]


def run_validator(config_path: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [
            sys.executable,
            str(REPO_ROOT / "scripts" / "validate_dashboard.py"),
            "--config",
            str(config_path),
        ],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )


def test_repository_dashboard_contract_is_valid() -> None:
    result = run_validator(REPO_ROOT / "config" / "dashboard.yaml")

    assert result.returncode == 0, result.stdout + result.stderr
    assert "6/6 panel" in result.stdout


def test_validator_rejects_panel_without_threshold(tmp_path: Path) -> None:
    payload = yaml.safe_load(
        (REPO_ROOT / "config" / "dashboard.yaml").read_text(encoding="utf-8")
    )
    del payload["dashboard"]["panels"][0]["threshold"]
    invalid_config = tmp_path / "dashboard.yaml"
    invalid_config.write_text(
        yaml.safe_dump(payload, sort_keys=False, allow_unicode=True), encoding="utf-8"
    )

    result = run_validator(invalid_config)

    assert result.returncode == 1
    assert "latency.threshold" in result.stdout


def test_validator_rejects_panel_without_query_example(tmp_path: Path) -> None:
    payload = yaml.safe_load(
        (REPO_ROOT / "config" / "dashboard.yaml").read_text(encoding="utf-8")
    )
    payload["dashboard"]["panels"][0].pop("query", None)
    invalid_config = tmp_path / "dashboard.yaml"
    invalid_config.write_text(
        yaml.safe_dump(payload, sort_keys=False, allow_unicode=True), encoding="utf-8"
    )

    result = run_validator(invalid_config)

    assert result.returncode == 1
    assert "latency.query" in result.stdout


def test_load_dashboard_config_directly() -> None:
    from scripts.validate_dashboard import load_dashboard_config

    config_path = REPO_ROOT / "config" / "dashboard.yaml"
    result = load_dashboard_config(config_path)
    assert isinstance(result, dict)
    assert len(result["dashboard"]["panels"]) == 6


def test_validator_detects_slo_mismatch(tmp_path: Path) -> None:
    from scripts.validate_dashboard import DashboardConfigError, load_dashboard_config

    dash_content = (REPO_ROOT / "config" / "dashboard.yaml").read_text(encoding="utf-8")
    (tmp_path / "dashboard.yaml").write_text(dash_content, encoding="utf-8")

    slo_payload = {
        "service": "test",
        "window": "28d",
        "slis": {
            "latency_p95_ms": {
                "dashboard_panel": "latency",
                "aggregation": "p95",
                "operator": "lte",
                "objective": 9999,  # mismatched with 3000 in dashboard.yaml
                "unit": "ms",
                "measurement_window_minutes": 5,
            }
        },
    }
    (tmp_path / "slo.yaml").write_text(
        yaml.safe_dump(slo_payload), encoding="utf-8"
    )

    import pytest

    with pytest.raises(DashboardConfigError, match="Threshold mismatch"):
        load_dashboard_config(tmp_path / "dashboard.yaml")


def test_validator_detects_alert_mismatch(tmp_path: Path) -> None:
    from scripts.validate_dashboard import DashboardConfigError, load_dashboard_config

    dash_content = (REPO_ROOT / "config" / "dashboard.yaml").read_text(encoding="utf-8")
    slo_content = (REPO_ROOT / "config" / "slo.yaml").read_text(encoding="utf-8")
    (tmp_path / "dashboard.yaml").write_text(dash_content, encoding="utf-8")
    (tmp_path / "slo.yaml").write_text(slo_content, encoding="utf-8")

    alert_payload = {
        "alerts": [
            {
                "name": "ChatLatencyP95SLOBreach",
                "severity": "warning",
                "sli": "latency_p95_ms",
                "condition": {
                    "metric": "latency_p95_ms",
                    "operator": "lt",  # invalid op: expected 'gt' because SLO is 'lte'
                    "threshold": 3000,
                    "window_minutes": 5,
                },
                "owner": "ai-platform-oncall",
                "runbook": "docs/alerts.md#alert-1",
            }
        ]
    }
    (tmp_path / "alert_rules.yaml").write_text(
        yaml.safe_dump(alert_payload), encoding="utf-8"
    )

    import pytest

    with pytest.raises(DashboardConfigError, match="operator"):
        load_dashboard_config(tmp_path / "dashboard.yaml")

