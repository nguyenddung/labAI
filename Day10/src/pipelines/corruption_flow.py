from __future__ import annotations

from dataclasses import asdict, dataclass

from core.config import Settings
from ingestion.cleaning import build_clean_dataframe
from ingestion.corruption import corrupt_clean_dataframe
from ingestion.crossref import load_raw_records
from observability.drift import compare_dataframes
from observability.quality import evaluate_dataframe_quality
from observability.reporting import write_report


@dataclass
class CorruptionFlowResult:
    clean_rows: int
    corrupted_rows: int
    repaired_rows: int
    clean_quality: dict
    corrupted_quality: dict
    repaired_quality: dict
    corrupted_drift: dict
    repaired_drift: dict


def run_corruption_flow(settings: Settings | None = None) -> CorruptionFlowResult:
    settings = settings or Settings()
    settings.prepare()
    raw_records = load_raw_records(settings.paths.raw_records_json, settings.paths.raw_api_response)

    clean_df = build_clean_dataframe(raw_records, settings.run_date)
    clean_df.to_parquet(settings.paths.clean_dataframe, index=False)
    clean_quality = evaluate_dataframe_quality(clean_df)

    corrupted_df = corrupt_clean_dataframe(clean_df, settings.paths.corruption_log)
    corrupted_df.to_parquet(settings.paths.corrupted_dataframe, index=False)
    corrupted_quality = evaluate_dataframe_quality(corrupted_df)

    repaired_df = build_clean_dataframe(raw_records, settings.run_date)
    repaired_df.to_parquet(settings.paths.repaired_dataframe, index=False)
    repaired_quality = evaluate_dataframe_quality(repaired_df)

    result = CorruptionFlowResult(
        clean_rows=len(clean_df),
        corrupted_rows=len(corrupted_df),
        repaired_rows=len(repaired_df),
        clean_quality=clean_quality,
        corrupted_quality=corrupted_quality,
        repaired_quality=repaired_quality,
        corrupted_drift=compare_dataframes(clean_df, corrupted_df),
        repaired_drift=compare_dataframes(clean_df, repaired_df),
    )
    write_report(asdict(result), settings.paths.corruption_comparison_report)
    return result


def main() -> None:
    result = run_corruption_flow()
    print("Corruption and repair flow completed")
    print(asdict(result))


if __name__ == "__main__":
    main()
