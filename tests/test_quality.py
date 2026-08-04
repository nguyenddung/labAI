"""Regression tests for the Vietnamese Shopee RAG answer quality."""

from __future__ import annotations

import os
import json
from pathlib import Path

os.environ["RAG_OFFLINE"] = "1"

from src.task9_retrieval_pipeline import retrieve
from src.task10_generation import UNVERIFIED_ANSWER, generate_with_citation


def _doc_ids(results: list[dict]) -> list[str]:
    return [str(item.get("metadata", {}).get("doc_id", "")) for item in results]


def test_cross_country_question_retrieves_verified_guide():
    results = retrieve("Cách mua hàng trên Shopee của quốc gia khác?", top_k=3)

    assert results
    assert results[0]["metadata"]["topic"] == "cross_border_buying"
    assert "shopee-buy-from-another-country" in _doc_ids(results)
    assert results[0]["metadata"]["source_url"].startswith("https://help.shopee.vn/")


def test_cross_country_answer_is_actionable_and_cited():
    result = generate_with_citation(
        "Cách mua hàng trên Shopee của quốc gia khác?", top_k=3
    )

    answer = result["answer"]
    assert answer != UNVERIFIED_ANSWER
    assert "Singapore" in answer
    assert "địa chỉ" in answer
    assert "[" in answer and ", 2026]" in answer


def test_international_shipping_answer_prioritizes_duration():
    answer = generate_with_citation(
        "Đơn quốc tế giao trong bao lâu?", top_k=3
    )["answer"]

    assert "7" in answer and "15" in answer
    assert "ngày" in answer


def test_change_payment_answer_uses_eligible_order_state():
    answer = generate_with_citation(
        "Làm sao đổi phương thức thanh toán?", top_k=3
    )["answer"]

    assert "Chờ xác nhận" in answer
    assert "đổi phương thức thanh toán" in answer.casefold()


def test_napas_question_routes_to_detailed_payment_subtopic():
    result = generate_with_citation("Thanh toán NAPAS có điều kiện gì?", top_k=3)

    assert result["sources"]
    assert all(
        source["metadata"].get("subtopic") == "napas_payment"
        for source in result["sources"]
    )
    assert "10.000 VNĐ" in result["answer"]
    assert "Internet banking" in result["answer"]


def test_unknown_question_is_not_answered_from_irrelevant_shopee_text():
    query = "xyzabc123nonsense"

    assert retrieve(query, top_k=3) == []
    assert generate_with_citation(query, top_k=3)["answer"] == UNVERIFIED_ANSWER


def test_task7_prefers_ollama_scores_when_available(monkeypatch):
    from src import task7_reranking

    candidates = [
        {"content": "irrelevant", "score": 0.8, "metadata": {}},
        {"content": "relevant payment guide", "score": 0.7, "metadata": {}},
    ]
    monkeypatch.setattr(
        task7_reranking,
        "_ollama_scores",
        lambda query, rows: ([0.1, 0.9], "qwen3-reranker:0.6b"),
    )

    results = task7_reranking.rerank_cross_encoder(
        "payment methods", candidates, top_k=1
    )

    assert results[0]["content"] == "relevant payment guide"
    assert results[0]["metadata"]["reranker"] == "ollama:qwen3-reranker:0.6b"


def test_task7_converts_ollama_yes_no_logprobs_to_probability():
    from src.task7_reranking import _score_from_ollama_response

    score = _score_from_ollama_response(
        {
            "logprobs": [
                {
                    "token": " yes",
                    "logprob": -0.1,
                    "top_logprobs": [{"token": " no", "logprob": -2.1}],
                }
            ]
        }
    )

    assert 0.85 < score < 0.9


def test_task7_quarantines_an_incompatible_ollama_model(monkeypatch):
    from src import task7_reranking

    calls = {"count": 0}

    def invalid_score(model, query, document):
        calls["count"] += 1
        raise ValueError("model did not emit yes/no")

    monkeypatch.setattr(task7_reranking, "_OLLAMA_DISABLED_REASON", None)
    monkeypatch.setattr(
        task7_reranking, "_find_ollama_model", lambda: "broken-reranker:latest"
    )
    monkeypatch.setattr(task7_reranking, "_ollama_pair_score", invalid_score)
    candidates = [{"content": "document", "score": 1.0, "metadata": {}}]

    assert task7_reranking._ollama_scores("query", candidates) is None
    assert task7_reranking._ollama_scores("query", candidates) is None
    assert calls["count"] == 1
    assert task7_reranking._OLLAMA_DISABLED_REASON == "ollama_incompatible:ValueError"


def test_env_example_covers_every_runtime_config_group():
    project_dir = Path(__file__).parent.parent
    configured = {
        line.split("=", 1)[0].strip()
        for line in (project_dir / ".env.example").read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#") and "=" in line
    }
    required = {
        "CHUNK_SIZE",
        "CHUNK_OVERLAP",
        "EMBEDDING_MODEL",
        "CHROMA_COLLECTION",
        "RETRIEVAL_SCORE_THRESHOLD",
        "EVIDENCE_THRESHOLD",
        "RERANK_BACKEND",
        "OLLAMA_BASE_URL",
        "OLLAMA_RERANKER_MODEL",
        "LLM_TIMEOUT_SECONDS",
    }

    assert required <= configured


def test_every_news_json_has_a_supported_content_schema():
    project_dir = Path(__file__).parent.parent
    files = sorted((project_dir / "data" / "landing" / "news").glob("*.json"))

    assert len(files) >= 19
    for path in files:
        payload = json.loads(path.read_text(encoding="utf-8"))
        assert str(payload.get("content_markdown") or payload.get("content") or "").strip()
        assert str(payload.get("url") or payload.get("final_url") or "").startswith("http")


def test_metadata_markdown_sidecars_are_not_retrieval_documents():
    from src.task4_chunking_indexing import load_documents

    paths = {item["metadata"]["path"] for item in load_documents()}

    assert paths
    assert not any(path.endswith(".metadata.md") for path in paths)
    assert not any(path.endswith("documents_metadata.md") for path in paths)


def test_chroma_index_signature_matches_current_corpus():
    from src.task4_chunking_indexing import (
        chunk_documents,
        corpus_fingerprint,
        get_collection,
        load_documents,
    )

    collection = get_collection(auto_build=True)

    assert collection is not None
    assert collection.metadata["corpus_fingerprint"] == corpus_fingerprint()
    assert collection.count() == len(chunk_documents(load_documents()))
