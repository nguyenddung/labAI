from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from core.utils import write_json


REQUIRED_COLUMNS = [
    "paper_id",
    "title",
    "summary",
    "published",
    "text_for_embedding",
]


def _ratio(value: int, total: int) -> float:
    return round(value / total, 4) if total else 0.0


def _blank_count(df: pd.DataFrame, column: str) -> int:
    if column not in df.columns:
        return len(df)

    values = df[column].fillna("").astype(str).str.strip()
    return int(values.eq("").sum())


def _write_report(output_path: str | Path | None, report: dict[str, Any]) -> None:
    if output_path is None:
        return

    write_json(Path(output_path), report)


def evaluate_dataframe_quality(df: pd.DataFrame) -> dict[str, Any]:
    """Evaluate completeness, validity, uniqueness, and corruption signals."""
    total = len(df)
    missing_columns = [column for column in REQUIRED_COLUMNS if column not in df.columns]

    duplicate_rows = (
        int(df.duplicated(subset=["paper_id"]).sum())
        if "paper_id" in df.columns
        else total
    )

    short_titles = (
        int(
            df["title"]
            .fillna("")
            .astype(str)
            .str.strip()
            .str.len()
            .lt(10)
            .sum()
        )
        if "title" in df.columns
        else total
    )

    noise_rows = (
        int(
            df["text_for_embedding"]
            .fillna("")
            .astype(str)
            .str.contains("CORRUPTED_NOISE", regex=False)
            .sum()
        )
        if "text_for_embedding" in df.columns
        else 0
    )

    if "published" in df.columns:
        parsed_dates = pd.to_datetime(df["published"], errors="coerce", utc=True)
        invalid_dates = int(parsed_dates.isna().sum())
        now = pd.Timestamp.now(tz="UTC")
        future_dates = int(parsed_dates.gt(now).fillna(False).sum())
    else:
        invalid_dates = total
        future_dates = 0

    missing_title = _blank_count(df, "title")
    missing_summary = _blank_count(df, "summary")
    missing_embedding_text = _blank_count(df, "text_for_embedding")
    missing_paper_id = _blank_count(df, "paper_id")

    checks: dict[str, Any] = {
        "row_count": total,
        "required_columns": REQUIRED_COLUMNS,
        "missing_columns": missing_columns,
        "duplicate_rows": duplicate_rows,
        "duplicate_ratio": _ratio(duplicate_rows, total),
        "missing_paper_id": missing_paper_id,
        "missing_paper_id_ratio": _ratio(missing_paper_id, total),
        "missing_title": missing_title,
        "missing_title_ratio": _ratio(missing_title, total),
        "missing_summary": missing_summary,
        "missing_summary_ratio": _ratio(missing_summary, total),
        "missing_embedding_text": missing_embedding_text,
        "missing_embedding_text_ratio": _ratio(missing_embedding_text, total),
        "short_titles": short_titles,
        "short_title_ratio": _ratio(short_titles, total),
        "noise_rows": noise_rows,
        "noise_ratio": _ratio(noise_rows, total),
        "invalid_dates": invalid_dates,
        "invalid_date_ratio": _ratio(invalid_dates, total),
        "future_dates": future_dates,
        "future_date_ratio": _ratio(future_dates, total),
    }

    weighted_penalty = (
        1.5 * checks["duplicate_ratio"]
        + 2.0 * checks["missing_paper_id_ratio"]
        + 1.5 * checks["missing_title_ratio"]
        + 1.0 * checks["missing_summary_ratio"]
        + 1.5 * checks["missing_embedding_text_ratio"]
        + 0.5 * checks["short_title_ratio"]
        + 1.0 * checks["noise_ratio"]
        + 1.0 * checks["invalid_date_ratio"]
        + 0.5 * checks["future_date_ratio"]
    ) / 10.5

    checks["quality_score"] = round(max(0.0, 1.0 - weighted_penalty), 4)

    critical_failure = bool(
        missing_columns
        or total == 0
        or checks["missing_paper_id_ratio"] > 0.0
        or checks["missing_embedding_text_ratio"] > 0.1
    )

    checks["status"] = (
        "pass"
        if not critical_failure and checks["quality_score"] >= 0.9
        else "fail"
    )

    checks["generated_at"] = datetime.now(timezone.utc).isoformat()
    return checks


def run_data_quality_checks(
    df: pd.DataFrame,
    output_path: str | Path | None = None,
) -> dict[str, Any]:
    """Run data-quality checks and optionally persist the JSON artifact."""
    report = evaluate_dataframe_quality(df)
    _write_report(output_path, report)
    return report


def build_freshness_report(
    df: pd.DataFrame,
    output_path: str | Path | None = None,
    reference_time: datetime | pd.Timestamp | None = None,
) -> dict[str, Any]:
    """Measure corpus freshness using the latest valid publication date."""
    generated_at = pd.Timestamp(reference_time or datetime.now(timezone.utc))

    if generated_at.tzinfo is None:
        generated_at = generated_at.tz_localize("UTC")
    else:
        generated_at = generated_at.tz_convert("UTC")

    report: dict[str, Any] = {
        "generated_at": generated_at.isoformat(),
        "date_column": "published",
        "row_count": len(df),
    }

    if "published" not in df.columns:
        report.update(
            {
                "valid_date_count": 0,
                "invalid_date_count": len(df),
                "latest_published": None,
                "oldest_published": None,
                "latest_age_days": None,
                "future_date_count": 0,
                "status": "fail",
                "reason": "Missing required 'published' column.",
            }
        )
        _write_report(output_path, report)
        return report

    dates = pd.to_datetime(df["published"], errors="coerce", utc=True)
    valid_dates = dates.dropna()

    report["valid_date_count"] = int(valid_dates.size)
    report["invalid_date_count"] = int(dates.isna().sum())

    if valid_dates.empty:
        report.update(
            {
                "latest_published": None,
                "oldest_published": None,
                "latest_age_days": None,
                "future_date_count": 0,
                "status": "fail",
                "reason": "No valid publication dates are available.",
            }
        )
        _write_report(output_path, report)
        return report

    latest = valid_dates.max()
    oldest = valid_dates.min()
    future_date_count = int(valid_dates.gt(generated_at).sum())
    latest_age_days = max(0, int((generated_at - latest).total_seconds() // 86400))

    if latest_age_days <= 365:
        status = "fresh"
    elif latest_age_days <= 730:
        status = "warning"
    else:
        status = "stale"

    if future_date_count > 0:
        status = "warning"

    report.update(
        {
            "latest_published": latest.isoformat(),
            "oldest_published": oldest.isoformat(),
            "latest_age_days": latest_age_days,
            "future_date_count": future_date_count,
            "fresh_threshold_days": 365,
            "stale_threshold_days": 730,
            "status": status,
        }
    )

    _write_report(output_path, report)
    return report