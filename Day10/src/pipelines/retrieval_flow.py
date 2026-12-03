from __future__ import annotations

import pandas as pd

from core.config import Settings
from core.utils import save_json
from retrieval.embeddings import build_tfidf_index
from retrieval.rag import answer_query
from retrieval.vector_store import TfidfVectorStore


def run_retrieval_flow(query: str, settings: Settings | None = None) -> dict:
    settings = settings or Settings()
    settings.prepare()
    df = pd.read_parquet(settings.paths.clean_dataframe)
    vectorizer, matrix = build_tfidf_index(df, settings.paths.vectorizer_path, settings.paths.vector_matrix_path)
    store = TfidfVectorStore(df, vectorizer, matrix)
    result = answer_query(query, store)
    save_json(result, settings.paths.retrieval_results)
    return result


def main() -> None:
    query = input("Query: ").strip() or "retrieval augmented generation"
    print(run_retrieval_flow(query))


if __name__ == "__main__":
    main()
