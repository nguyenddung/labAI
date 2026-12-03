"""Task 9 - hybrid retrieval, RRF fusion, Qwen reranking, and fallback."""

from __future__ import annotations

import os
from concurrent.futures import ThreadPoolExecutor

from .config import env_float, env_int
from .task5_semantic_search import semantic_search
from .task6_lexical_search import lexical_search, normalize_text, tokenize
from .task7_reranking import rerank, rerank_rrf
from .task8_pageindex_vectorless import pageindex_search

# Calibrated from the multilingual MiniLM scores in the Day 07 corpus: relevant
# questions were about 0.49-0.85. The lab specification also requires 0.48.
SCORE_THRESHOLD = env_float(
    "RETRIEVAL_SCORE_THRESHOLD", 0.48, minimum=-1.0, maximum=1.0
)
DEFAULT_TOP_K = env_int("RETRIEVAL_TOP_K", 5, minimum=1)
RERANK_METHOD = os.getenv("RERANK_METHOD", "cross_encoder")
if RERANK_METHOD not in {"cross_encoder", "rrf", "mmr"}:
    raise ValueError("RERANK_METHOD must be cross_encoder, rrf, or mmr")
EVIDENCE_THRESHOLD = env_float(
    "EVIDENCE_THRESHOLD", 0.38, minimum=0.0, maximum=1.0
)


def _bigrams(tokens: list[str]) -> set[tuple[str, str]]:
    return set(zip(tokens, tokens[1:]))


def evidence_score(query: str, item: dict) -> float:
    """Measure whether a passage actually covers the user's information need.

    Cosine alone can be high for an unrelated passage from the same platform.
    This gate combines bilingual content-term coverage with ordered phrase
    coverage and includes title/topic/aliases from the curated metadata.
    """
    query_tokens = list(dict.fromkeys(tokenize(query)))
    if not query_tokens:
        return 0.0
    metadata = item.get("metadata", {}) or {}
    searchable = " ".join(
        str(value)
        for value in (
            metadata.get("title", ""),
            metadata.get("topic", ""),
            metadata.get("aliases", ""),
            item.get("content", ""),
        )
    )
    document_tokens = set(tokenize(searchable))
    token_coverage = len(set(query_tokens) & document_tokens) / len(set(query_tokens))

    query_base = tokenize(query, expand_aliases=False)
    document_base = tokenize(searchable, expand_aliases=False)
    query_bigrams = _bigrams(query_base)
    phrase_coverage = (
        len(query_bigrams & _bigrams(document_base)) / len(query_bigrams)
        if query_bigrams
        else token_coverage
    )
    return round(0.75 * token_coverage + 0.25 * phrase_coverage, 6)


def _annotate_evidence(query: str, results: list[dict], route: str) -> list[dict]:
    annotated: list[dict] = []
    for result in results:
        item = {**result, "metadata": dict(result.get("metadata", {}))}
        item["metadata"]["evidence_score"] = evidence_score(query, item)
        item["metadata"]["retrieval_route"] = route
        annotated.append(item)
    return annotated


def infer_topics(query: str) -> set[str]:
    """Route explicit intents to corpus topics without requiring an LLM call."""
    normalized = normalize_text(query)
    topics: set[str] = set()
    is_international = any(
        marker in normalized
        for marker in (
            "quoc gia khac", "quoc te", "nuoc ngoai", "cross border",
            "cross-border", "international", "overseas", "foreign",
        )
    )
    if is_international:
        topics.update(
            {
                "cross_border_buying",
                "international_orders",
                "international_shipping",
                "international_customs",
            }
        )
    if any(marker in normalized for marker in ("thanh toan", "payment", "spaylater", "cod")):
        topics.add("payments")
    if any(marker in normalized for marker in ("tra hang", "hoan tien", "return", "refund")):
        topics.update({"returns_refunds", "returns_shipping"})
    if any(marker in normalized for marker in ("ma van don", "theo doi", "tracking", "shipment")):
        topics.add("order_tracking")
        if is_international:
            topics.add("international_shipping")
    if any(marker in normalized for marker in ("nguoi ban", "dang ban", "niem yet", "seller", "listing")):
        topics.add("seller_listing")
    if any(marker in normalized for marker in ("otp", "mat khau", "lua dao", "bao ve tai khoan", "security")):
        topics.add("account_security")
    if any(marker in normalized for marker in ("du lieu ca nhan", "quyen rieng tu", "privacy", "personal data")):
        topics.add("privacy")
    if any(marker in normalized for marker in ("mua hang", "dat hang", "purchase", "checkout")):
        topics.add("cross_border_buying" if is_international else "ordering")
    return topics


def _filter_by_intent(query: str, results: list[dict]) -> list[dict]:
    topics = infer_topics(query)
    matched = results
    if topics:
        topic_matches = [
            item
            for item in results
            if (item.get("metadata", {}) or {}).get("topic") in topics
        ]
        matched = topic_matches or matched

    normalized = normalize_text(query)
    subtopic_markers = {
        "napas_payment": ("napas",),
        "installment_payment": ("tra gop", "installment"),
        "cash_on_delivery": ("cod", "khi nhan hang"),
        "bank_application_payment": ("ung dung ngan hang", "bank app"),
        "credit_debit_card_payment": ("the tin dung", "the ghi no", "credit card"),
    }
    requested_subtopics = {
        subtopic
        for subtopic, markers in subtopic_markers.items()
        if any(marker in normalized for marker in markers)
    }
    if requested_subtopics:
        subtopic_matches = [
            item
            for item in matched
            if (item.get("metadata", {}) or {}).get("subtopic") in requested_subtopics
        ]
        matched = subtopic_matches or matched
    return matched


def retrieve(
    query: str,
    top_k: int = DEFAULT_TOP_K,
    score_threshold: float = SCORE_THRESHOLD,
    use_reranking: bool = True,
) -> list[dict]:
    """Run dense and sparse search, then RRF and optional Qwen3 reranking.

    Fallback is decided exclusively from the original dense cosine score, never
    from an RRF or cross-encoder score whose scale has a different meaning.
    """
    query = str(query).strip()
    if not query or top_k <= 0:
        return []
    candidate_k = max(top_k * 2, top_k)
    with ThreadPoolExecutor(max_workers=2) as executor:
        dense_future = executor.submit(semantic_search, query, candidate_k)
        sparse_future = executor.submit(lexical_search, query, candidate_k)
        dense_results = dense_future.result()
        sparse_results = sparse_future.result()

    best_dense_score = float(dense_results[0]["score"]) if dense_results else 0.0
    merged = rerank_rrf([dense_results, sparse_results], top_k=candidate_k)
    for item in merged:
        item["source"] = "hybrid"
        item["metadata"] = dict(item.get("metadata", {}))
        item["metadata"]["dense_best_score"] = round(best_dense_score, 6)

    # Route before reranking so the cross-encoder spends its limited candidate
    # budget on passages belonging to the user's explicit intent.
    routed_candidates = _filter_by_intent(query, merged)
    if use_reranking and routed_candidates:
        final_results = rerank(
            query, routed_candidates, top_k=top_k, method=RERANK_METHOD
        )
    else:
        final_results = routed_candidates[:top_k]

    final_results = _filter_by_intent(query, final_results)
    final_results = _annotate_evidence(query, final_results[:top_k], "hybrid")
    best_evidence = max(
        (item["metadata"]["evidence_score"] for item in final_results[:3]),
        default=0.0,
    )

    # Fallback on either weak cosine OR weak evidence coverage. The first check
    # preserves the lab requirement; the second catches same-domain false hits.
    if best_dense_score < float(score_threshold) or best_evidence < EVIDENCE_THRESHOLD:
        fallback = _filter_by_intent(query, pageindex_search(query, top_k=top_k))
        fallback = _annotate_evidence(query, fallback, "pageindex")
        fallback_evidence = max(
            (item["metadata"]["evidence_score"] for item in fallback[:3]),
            default=0.0,
        )
        if fallback and fallback_evidence >= EVIDENCE_THRESHOLD:
            return fallback[:top_k]

    # Returning no passages is safer than asking the generator to invent an
    # answer from same-platform but topically unrelated documents.
    if best_evidence < EVIDENCE_THRESHOLD:
        return []
    return final_results[:top_k]


if __name__ == "__main__":
    for question in (
        "Shopee hỗ trợ những phương thức thanh toán nào?",
        "Làm sao để yêu cầu trả hàng hoặc hoàn tiền?",
        "xyzabc123nonsense",
    ):
        print(f"\nQuery: {question}")
        for index, result in enumerate(retrieve(question, top_k=3), 1):
            print(
                f"{index}. [{result['score']:.3f}] [{result['source']}] "
                f"{result['content'][:80]}..."
            )
