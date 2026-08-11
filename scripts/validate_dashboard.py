from __future__ import annotations

import argparse
import sys
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from app.cli import configure_utf8_stdio


REQUIRED_PANEL_IDS = frozenset(
    {"latency", "traffic", "errors", "cost", "tokens", "quality"}
)
REQUIRED_PANEL_FIELDS = (
    "title",
    "source",
    "events",
    "fields",
    "aggregations",
    "query",
    "unit",
    "threshold",
)


class DashboardConfigError(ValueError):
    pass


def load_dashboard_config(path: Path) -> dict:
    try:
        payload = yaml.safe_load(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise DashboardConfigError(f"Không tìm thấy dashboard config: {path}") from exc
    except yaml.YAMLError as exc:
        raise DashboardConfigError(f"Dashboard config không phải YAML hợp lệ: {exc}") from exc

    dashboard = payload.get("dashboard") if isinstance(payload, dict) else None
    if not isinstance(dashboard, dict):
        raise DashboardConfigError("Thiếu object 'dashboard'")
    if dashboard.get("schema_version") != 1:
        raise DashboardConfigError("'dashboard.schema_version' phải bằng 1")
    if dashboard.get("time_range_minutes") != 60:
        raise DashboardConfigError("'dashboard.time_range_minutes' phải bằng 60")
    refresh_seconds = dashboard.get("refresh_seconds")
    if not isinstance(refresh_seconds, int) or not 15 <= refresh_seconds <= 30:
        raise DashboardConfigError("'dashboard.refresh_seconds' phải nằm trong khoảng 15–30")

    panels = dashboard.get("panels")
    if not isinstance(panels, list) or len(panels) != 6:
        raise DashboardConfigError("Dashboard phải có đúng 6 panel")
    panel_ids = {
        panel.get("id") for panel in panels if isinstance(panel, dict) and panel.get("id")
    }
    if panel_ids != REQUIRED_PANEL_IDS:
        missing = ", ".join(sorted(REQUIRED_PANEL_IDS - panel_ids)) or "không"
        extra = ", ".join(sorted(panel_ids - REQUIRED_PANEL_IDS)) or "không"
        raise DashboardConfigError(
            f"Panel ID không đúng; thiếu: {missing}; không hỗ trợ: {extra}"
        )

    for panel in panels:
        if not isinstance(panel, dict):
            raise DashboardConfigError("Mỗi dashboard panel phải là một YAML object")
        panel_id = panel["id"]
        for field in REQUIRED_PANEL_FIELDS:
            if panel.get(field) in (None, "", []):
                raise DashboardConfigError(f"Thiếu hoặc rỗng: {panel_id}.{field}")
        if not all(isinstance(panel[field], list) for field in ("events", "fields", "aggregations")):
            raise DashboardConfigError(
                f"'{panel_id}.events/fields/aggregations' phải là danh sách"
            )

        threshold = panel["threshold"]
        if not isinstance(threshold, dict):
            raise DashboardConfigError(f"'{panel_id}.threshold' phải là một YAML object")
        if threshold.get("aggregation") not in panel["aggregations"]:
            raise DashboardConfigError(
                f"'{panel_id}.threshold.aggregation' phải thuộc aggregations của panel"
            )
        if threshold.get("operator") not in {"lte", "gte"}:
            raise DashboardConfigError(
                f"'{panel_id}.threshold.operator' chỉ nhận 'lte' hoặc 'gte'"
            )
        if not isinstance(threshold.get("value"), (int, float)):
            raise DashboardConfigError(f"'{panel_id}.threshold.value' phải là một số")

    # Cross-validation with slo.yaml and alert_rules.yaml if present
    config_dir = path.parent
    slo_path = config_dir / "slo.yaml"
    alert_path = config_dir / "alert_rules.yaml"

    if slo_path.is_file():
        validate_slo_config(slo_path, panels)

    if alert_path.is_file():
        validate_alert_config(alert_path, slo_path)

    return payload


def validate_slo_config(slo_path: Path, panels: list[dict]) -> dict:
    try:
        payload = yaml.safe_load(slo_path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise DashboardConfigError(f"Không thể đọc SLO config: {exc}") from exc

    if not isinstance(payload, dict) or "slis" not in payload:
        raise DashboardConfigError("SLO config phải chứa dict 'slis'")

    panel_by_id = {p["id"]: p for p in panels if isinstance(p, dict)}
    slis = payload["slis"]
    if not isinstance(slis, dict):
        raise DashboardConfigError("'slis' trong SLO config phải là một dict")

    for sli_name, sli_cfg in slis.items():
        if not isinstance(sli_cfg, dict):
            raise DashboardConfigError(f"SLI '{sli_name}' phải là dict")
        target_panel_id = sli_cfg.get("dashboard_panel")
        if target_panel_id not in panel_by_id:
            raise DashboardConfigError(
                f"SLI '{sli_name}' tham chiếu panel '{target_panel_id}' không tồn tại"
            )

        panel = panel_by_id[target_panel_id]
        agg = sli_cfg.get("aggregation")
        if agg not in panel["aggregations"]:
            raise DashboardConfigError(
                f"SLI '{sli_name}' aggregation '{agg}' không có trong panel '{target_panel_id}'"
            )

        panel_threshold = panel.get("threshold", {})
        if panel_threshold.get("aggregation") == agg:
            if panel_threshold.get("value") != sli_cfg.get("objective"):
                raise DashboardConfigError(
                    f"Threshold mismatch cho SLI '{sli_name}': dashboard={panel_threshold.get('value')}, slo={sli_cfg.get('objective')}"
                )
            if panel_threshold.get("operator") != sli_cfg.get("operator"):
                raise DashboardConfigError(
                    f"Operator mismatch cho SLI '{sli_name}': dashboard={panel_threshold.get('operator')}, slo={sli_cfg.get('operator')}"
                )

    return payload


def validate_alert_config(alert_path: Path, slo_path: Path) -> dict:
    try:
        payload = yaml.safe_load(alert_path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise DashboardConfigError(f"Không thể đọc alert config: {exc}") from exc

    alerts = payload.get("alerts") if isinstance(payload, dict) else None
    if not isinstance(alerts, list):
        raise DashboardConfigError("Alert config phải chứa list 'alerts'")

    slis = {}
    if slo_path.is_file():
        try:
            slo_payload = yaml.safe_load(slo_path.read_text(encoding="utf-8"))
            if isinstance(slo_payload, dict) and isinstance(slo_payload.get("slis"), dict):
                slis = slo_payload["slis"]
        except Exception:
            pass

    inverse_ops = {"lte": "gt", "gte": "lt", "lt": "gte", "gt": "lte"}

    for alert in alerts:
        if not isinstance(alert, dict):
            raise DashboardConfigError("Mỗi alert rule phải là một dict")
        alert_name = alert.get("name", "UnknownAlert")
        sli_ref = alert.get("sli")
        cond = alert.get("condition", {})

        if sli_ref and slis and sli_ref in slis:
            target_sli = slis[sli_ref]
            expected_op = inverse_ops.get(target_sli.get("operator", ""), "")
            if cond.get("operator") != expected_op:
                raise DashboardConfigError(
                    f"Alert '{alert_name}' operator '{cond.get('operator')}' không khớp với SLO operator '{target_sli.get('operator')}'"
                )
            if cond.get("threshold") != target_sli.get("objective"):
                raise DashboardConfigError(
                    f"Alert '{alert_name}' threshold '{cond.get('threshold')}' không khớp với SLO objective '{target_sli.get('objective')}'"
                )
            if cond.get("window_minutes") != target_sli.get("measurement_window_minutes"):
                raise DashboardConfigError(
                    f"Alert '{alert_name}' window_minutes '{cond.get('window_minutes')}' không khớp với SLO measurement_window_minutes '{target_sli.get('measurement_window_minutes')}'"
                )

    return payload


def main() -> int:
    configure_utf8_stdio()
    parser = argparse.ArgumentParser(description="Kiểm tra dashboard contract của Day 13")
    parser.add_argument(
        "--config",
        type=Path,
        default=REPO_ROOT / "config" / "dashboard.yaml",
        help="Đường dẫn tới dashboard YAML",
    )
    args = parser.parse_args()

    try:
        load_dashboard_config(args.config)
    except DashboardConfigError as exc:
        print(f"KHÔNG HỢP LỆ: {exc}")
        return 1

    print(f"HỢP LỆ: {len(REQUIRED_PANEL_IDS)}/6 panel có trong dashboard contract.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
