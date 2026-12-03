from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from core.config import Settings
from core.utils import write_json
from evaluation.metrics import evaluate_pipeline
from evaluation.testset import build_test_set
from ingestion.cleaning import build_clean_dataframe
from ingestion.crossref import (
    fetch_source_records,
    load_raw_records,
)
from observability.quality import (
    build_freshness_report,
    run_data_quality_checks,
)
from observability.reporting import generate_phase1_report
from retrieval.index import LocalEmbeddingIndex


def run_phase1(
    settings: Settings | None = None,
) -> dict[str, Any]:
    settings = settings or Settings()
    settings.prepare()

    print("1. Load or fetch raw records")

    if settings.paths.raw_records_json.exists():
        records = load_raw_records(
            settings.paths.raw_records_json
        )
    else:
        records = fetch_source_records(settings)

    if not records:
        raise RuntimeError(
            "No raw records are available."
        )

    print(f"Raw records: {len(records)}")

    print("2. Clean data")

    clean_df = build_clean_dataframe(
        records=records,
        run_date=datetime.now(timezone.utc),
    )

    if clean_df.empty:
        raise RuntimeError(
            "Cleaning produced an empty dataframe."
        )

    clean_df.to_csv(
        settings.paths.clean_csv,
        index=False,
        encoding="utf-8-sig",
    )

    clean_df.to_parquet(
        settings.paths.clean_dataframe,
        index=False,
    )

    write_json(
        settings.paths.clean_json,
        clean_df.to_dict(orient="records"),
    )

    print(f"Clean records: {len(clean_df)}")

    print("3. Build MiniLM embeddings and ChromaDB")

    index = LocalEmbeddingIndex.build(
        df=clean_df,
        settings=settings,
        embeddings_output_path=(
            settings.paths.embeddings_json
        ),
    )

    print("4. Build evaluation test set")

    build_test_set(
        clean_df,
        settings.paths.test_set_json,
    )

    print("5. Evaluate baseline")

    evaluation = evaluate_pipeline(
        settings=settings,
        index=index,
        test_set_path=settings.paths.test_set_json,
        metrics_output_path=(
            settings.paths.baseline_metrics_json
        ),
        answers_output_path=(
            settings.paths.baseline_answers_json
        ),
    )

    print("6. Run data quality checks")

    quality = run_data_quality_checks(
        clean_df,
        settings.paths.baseline_quality_json,
    )

    print("7. Build freshness report")

    freshness = build_freshness_report(
        clean_df,
        settings.paths.baseline_freshness_json,
    )

    source_summary = {
        "source": "Crossref API",
        "query": settings.source_query,
        "filter": settings.source_filter,
        "requested_records": settings.max_results,
        "raw_records": len(records),
        "clean_records": len(clean_df),
        "embedding_model": settings.embedding_model,
        "vector_store": "ChromaDB",
        "collection": settings.baseline_collection_name,
    }

    print("8. Generate phase 1 report")

    generate_phase1_report(
        report_path=settings.paths.phase1_report_md,
        source_summary=source_summary,
        metrics=evaluation.summary,
        quality=quality,
        freshness=freshness,
    )

    return {
        "source_summary": source_summary,
        "metrics": evaluation.summary,
        "quality": quality,
        "freshness": freshness,
    }


def main() -> None:
    result = run_phase1()

    print("\nPhase 1 completed successfully")
    print(
        "Retrieval hit rate:",
        result["metrics"].get(
            "retrieval_hit_rate",
            "N/A",
        ),
    )
    print(
        "Quality status:",
        result["quality"].get("status", "N/A"),
    )
    print(
        "Freshness status:",
        result["freshness"].get(
            "status",
            "N/A",
        ),
    )


if __name__ == "__main__":
    main()