from __future__ import annotations

from core.config import Settings
from ingestion.cleaning import build_clean_dataframe
from ingestion.crossref import fetch_source_records
from observability.quality import evaluate_dataframe_quality
from observability.reporting import write_report


def run_ingestion_flow(settings: Settings | None = None):
    settings = settings or Settings()
    settings.prepare()
    records = fetch_source_records(settings)
    clean_df = build_clean_dataframe(records, settings.run_date)
    clean_df.to_parquet(settings.paths.clean_dataframe, index=False)
    quality = evaluate_dataframe_quality(clean_df)
    write_report({"clean": quality}, settings.paths.quality_report)
    return clean_df, quality


def main() -> None:
    df, quality = run_ingestion_flow()
    print(f"Fetched and cleaned {len(df)} records")
    print(quality)


if __name__ == "__main__":
    main()
