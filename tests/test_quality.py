"""Regression tests for the Vietnamese Shopee RAG answer quality."""

from __future__ import annotations

import os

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
