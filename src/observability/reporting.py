from __future__ import annotations

from pathlib import Path
from typing import Any


def _format_value(value: Any) -> str:
    if value is None:
        return "N/A"
    if isinstance(value, float):
        return f"{value:.4f}"
    if isinstance(value, (list, tuple, set)):
        return ", ".join(str(item) for item in value) if value else "None"
    if isinstance(value, dict):
        return ", ".join(f"{key}={_format_value(item)}" for key, item in value.items())
    return str(value)


def _mapping_table(mapping: dict[str, Any]) -> str:
    lines = ["| Field | Value |", "|---|---|"]
    for key, value in mapping.items():
        safe_value = _format_value(value).replace("|", "\\|").replace("\n", " ")
        lines.append(f"| `{key}` | {safe_value} |")
    return "\n".join(lines)


def _metric_comparison_table(
    baseline: dict[str, Any],
    corrupted: dict[str, Any],
    repaired: dict[str, Any],
) -> str:
    keys = [
        "retrieval_hit_rate",
        "mean_token_f1",
        "judge_accuracy",
        "mean_judge_score",
        "samples",
    ]

    lines = [
        "| Metric | Baseline | Corrupted | Repaired |",
        "|---|---:|---:|---:|",
    ]

    for key in keys:
        lines.append(
            "| `{}` | {} | {} | {} |".format(
                key,
                _format_value(baseline.get(key)),
                _format_value(corrupted.get(key)),
                _format_value(repaired.get(key)),
            )
        )

    return "\n".join(lines)


def _quality_comparison_table(
    corrupted_quality: dict[str, Any],
    repaired_quality: dict[str, Any],
    corrupted_freshness: dict[str, Any],
    repaired_freshness: dict[str, Any],
) -> str:
    rows = [
        ("Quality status", corrupted_quality.get("status"), repaired_quality.get("status")),
        ("Quality score", corrupted_quality.get("quality_score"), repaired_quality.get("quality_score")),
        ("Duplicate ratio", corrupted_quality.get("duplicate_ratio"), repaired_quality.get("duplicate_ratio")),
        ("Missing summary ratio", corrupted_quality.get("missing_summary_ratio"), repaired_quality.get("missing_summary_ratio")),
        ("Noise ratio", corrupted_quality.get("noise_ratio"), repaired_quality.get("noise_ratio")),
        ("Freshness status", corrupted_freshness.get("status"), repaired_freshness.get("status")),
        ("Latest age (days)", corrupted_freshness.get("latest_age_days"), repaired_freshness.get("latest_age_days")),
    ]

    lines = [
        "| Check | Corrupted | Repaired |",
        "|---|---:|---:|",
    ]
    for label, corrupted, repaired in rows:
        lines.append(
            f"| {label} | {_format_value(corrupted)} | {_format_value(repaired)} |"
        )
    return "\n".join(lines)


def _write_markdown(report_path: str | Path, content: str) -> None:
    path = Path(report_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content.rstrip() + "\n", encoding="utf-8")


def generate_phase1_report(
    report_path,
    source_summary: dict[str, Any],
    metrics: dict[str, Any],
    quality: dict[str, Any],
    freshness: dict[str, Any],
) -> None:
    """Write the baseline observability and evaluation report."""
    content = f"""# Phase 1 Baseline Report

## Source summary

{_mapping_table(source_summary)}

## Retrieval and evaluation metrics

{_mapping_table(metrics)}

## Data quality

{_mapping_table(quality)}

## Freshness

{_mapping_table(freshness)}

## Baseline conclusion

- Retrieval hit rate: **{_format_value(metrics.get('retrieval_hit_rate'))}**
- Mean token F1: **{_format_value(metrics.get('mean_token_f1'))}**
- Judge accuracy: **{_format_value(metrics.get('judge_accuracy'))}**
- Data quality status: **{_format_value(quality.get('status'))}**
- Freshness status: **{_format_value(freshness.get('status'))}**
"""
    _write_markdown(report_path, content)


def generate_corruption_report(
    report_path,
    baseline_metrics: dict[str, Any],
    corrupted_metrics: dict[str, Any],
    repaired_metrics: dict[str, Any],
    corrupted_quality: dict[str, Any],
    repaired_quality: dict[str, Any],
    corrupted_freshness: dict[str, Any],
    repaired_freshness: dict[str, Any],
) -> None:
    """Write the baseline/corrupted/repaired comparison report."""
    hit_drop = (
        baseline_metrics.get("retrieval_hit_rate", 0.0)
        - corrupted_metrics.get("retrieval_hit_rate", 0.0)
    )
    hit_recovery = (
        repaired_metrics.get("retrieval_hit_rate", 0.0)
        - corrupted_metrics.get("retrieval_hit_rate", 0.0)
    )

    content = f"""# Corruption and Repair Comparison Report

## Evaluation comparison

{_metric_comparison_table(baseline_metrics, corrupted_metrics, repaired_metrics)}

## Data quality and freshness comparison

{_quality_comparison_table(corrupted_quality, repaired_quality, corrupted_freshness, repaired_freshness)}

## Impact summary

- Retrieval hit-rate change after corruption: **{-hit_drop:+.4f}**
- Retrieval hit-rate recovery after repair: **{hit_recovery:+.4f}**
- Corrupted quality status: **{_format_value(corrupted_quality.get('status'))}**
- Repaired quality status: **{_format_value(repaired_quality.get('status'))}**
- Corrupted freshness status: **{_format_value(corrupted_freshness.get('status'))}**
- Repaired freshness status: **{_format_value(repaired_freshness.get('status'))}**

The comparison should demonstrate whether data corruption reduces retrieval and answer quality, and whether rebuilding from repaired source data restores performance.
"""
    _write_markdown(report_path, content)