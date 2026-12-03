from __future__ import annotations

import pandas as pd

from core.config import Settings
from evaluation.rag_metrics import evaluate_retrieval
from evaluation.testset import load_or_create_test_set
from observability.quality import evaluate_dataframe_quality
from observability.reporting import write_report
from retrieval.embeddings import build_tfidf_index
from retrieval.vector_store import TfidfVectorStore


def _evaluate_dataset(df: pd.DataFrame, test_set: list[dict], settings: Settings) -> dict:
    vectorizer, matrix = build_tfidf_index(df, settings.paths.vectorizer_path, settings.paths.vector_matrix_path)
    store = TfidfVectorStore(df, vectorizer, matrix)
    retrieval = evaluate_retrieval(test_set, lambda query: store.search(query, top_k=5))
    return {"data_quality": evaluate_dataframe_quality(df), "retrieval": retrieval}


def run_evaluation_flow(settings: Settings | None = None) -> dict:
    settings = settings or Settings()
    settings.prepare()
    test_set = load_or_create_test_set(settings.paths.test_set_json)
    report = {}
    datasets = {
        "clean": settings.paths.clean_dataframe,
        "corrupted": settings.paths.corrupted_dataframe,
        "repaired": settings.paths.repaired_dataframe,
    }
    for name, path in datasets.items():
        if path.exists():
            report[name] = _evaluate_dataset(pd.read_parquet(path), test_set, settings)
    write_report(report, settings.paths.evaluation_report)
    return report


def main() -> None:
    print(run_evaluation_flow())


if __name__ == "__main__":
    main()
