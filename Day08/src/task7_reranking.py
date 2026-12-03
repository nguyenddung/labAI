"""Task 7 - Qwen3 reranking through Ollama/Hugging Face plus MMR and RRF.

Task 9 uses RRF to fuse dense and BM25 rankings, then this module applies the
locally installed ``Qwen/Qwen3-Reranker-0.6B`` as the final relevance judge.
The default ``auto`` backend tries the local Ollama API first, then a Hugging Face
cache. If neither is available, a deterministic bilingual scorer keeps the
pipeline operational and marks the fallback in result metadata.
"""

from __future__ import annotations

import math
import os
import re
import json
from concurrent.futures import ThreadPoolExecutor
from urllib.request import ProxyHandler, Request, build_opener

from .config import env_bool, env_float, env_int

QWEN_RERANKER_MODEL = os.getenv(
    "QWEN_RERANKER_MODEL", "Qwen/Qwen3-Reranker-0.6B"
)
QWEN_TASK_PROMPT = (
    "Given an e-commerce support question, retrieve policy passages that answer "
    "the question accurately."
)
RERANK_BACKEND = os.getenv("RERANK_BACKEND", "auto").strip().casefold()
if RERANK_BACKEND not in {"auto", "ollama", "huggingface", "hf", "fallback"}:
    raise ValueError(
        "RERANK_BACKEND must be auto, ollama, huggingface, hf, or fallback"
    )
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/")
if not OLLAMA_BASE_URL:
    raise ValueError("OLLAMA_BASE_URL cannot be empty")
OLLAMA_RERANKER_MODEL = os.getenv(
    "OLLAMA_RERANKER_MODEL", QWEN_RERANKER_MODEL
)

_QWEN_MODEL = None
_QWEN_LOAD_ATTEMPTED = False
_QWEN_LOAD_ERROR = None
_OLLAMA_MODEL_NAME = None
_OLLAMA_DISABLED_REASON = None


def _ollama_request(path: str, payload: dict | None = None, timeout: float = 2.0) -> dict:
    """Call Ollama directly without adding a Python client dependency."""
    body = json.dumps(payload).encode("utf-8") if payload is not None else None
    request = Request(
        f"{OLLAMA_BASE_URL}{path}",
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST" if payload is not None else "GET",
    )
    # Local Ollama requests must not be sent through a configured HTTP proxy.
    with build_opener(ProxyHandler({})).open(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def _canonical_model_name(name: str) -> str:
    return str(name).casefold().removesuffix(":latest")


def _find_ollama_model() -> str | None:
    """Resolve an exact tag or auto-detect a compatible Qwen3 reranker tag."""
    global _OLLAMA_MODEL_NAME
    if RERANK_BACKEND not in {"auto", "ollama"}:
        return None
    if _OLLAMA_MODEL_NAME:
        return _OLLAMA_MODEL_NAME
    try:
        payload = _ollama_request(
            "/api/tags",
            timeout=env_float("OLLAMA_HEALTH_TIMEOUT", 1.0, minimum=0.1),
        )
    except Exception:
        return None
    names = [
        str(item.get("name") or item.get("model") or "")
        for item in payload.get("models", [])
    ]
    requested = _canonical_model_name(OLLAMA_RERANKER_MODEL)
    exact = next(
        (name for name in names if _canonical_model_name(name) == requested), None
    )
    if exact:
        _OLLAMA_MODEL_NAME = exact
        return _OLLAMA_MODEL_NAME
    compatible = [name for name in names if "qwen3-reranker" in name.casefold()]
    preferred = next(
        (name for name in compatible if "0.6b" in name.casefold()), None
    )
    _OLLAMA_MODEL_NAME = preferred or (compatible[0] if compatible else None)
    return _OLLAMA_MODEL_NAME


def _score_from_ollama_response(payload: dict) -> float:
    """Convert Ollama yes/no token log-probabilities to a relevance probability."""
    token_scores: dict[str, float] = {}
    logprobs = payload.get("logprobs") or payload.get("message", {}).get("logprobs") or []
    for entry in logprobs[:1]:
        for candidate in [entry, *(entry.get("top_logprobs") or [])]:
            token = re.sub(
                r"^[^a-z]+", "", str(candidate.get("token", "")).strip().casefold()
            )
            if token in {"yes", "no"} and "logprob" in candidate:
                token_scores[token] = float(candidate["logprob"])
    if token_scores:
        yes_logprob = token_scores.get("yes", -10.0)
        no_logprob = token_scores.get("no", -10.0)
        difference = max(-60.0, min(60.0, no_logprob - yes_logprob))
        return 1.0 / (1.0 + math.exp(difference))

    # Older Ollama versions may omit logprobs. Preserve the binary judgement,
    # then use a small retrieval-score tie-breaker in _ollama_scores.
    answer = str(payload.get("message", {}).get("content") or payload.get("response") or "")
    answer = re.sub(r"^[^a-z]+", "", answer.strip().casefold())
    if answer.startswith("yes"):
        return 0.9
    if answer.startswith("no"):
        return 0.1
    raise ValueError("Ollama reranker did not return yes/no")


def _ollama_pair_score(model: str, query: str, document: str) -> float:
    max_chars = env_int("OLLAMA_RERANKER_MAX_CHARS", 8000, minimum=500)
    payload = _ollama_request(
        "/api/chat",
        {
            "model": model,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "Judge whether the Document meets the requirements based on "
                        "the Query and the Instruct provided. The answer can only be "
                        '"yes" or "no".'
                    ),
                },
                {
                    "role": "user",
                    "content": (
                        f"<Instruct>: {QWEN_TASK_PROMPT}\n\n<Query>: {query}\n\n"
                        f"<Document>: {document[:max_chars]}"
                    ),
                },
            ],
            "stream": False,
            "think": False,
            "logprobs": True,
            "top_logprobs": 20,
            "options": {"temperature": 0, "num_predict": 1, "seed": 42},
        },
        timeout=env_float("OLLAMA_RERANKER_TIMEOUT", 30.0, minimum=1.0),
    )
    return _score_from_ollama_response(payload)


def _ollama_scores(query: str, candidates: list[dict]) -> tuple[list[float], str] | None:
    global _OLLAMA_DISABLED_REASON
    if _OLLAMA_DISABLED_REASON:
        return None
    model = _find_ollama_model()
    if not model:
        return None

    # Probe one pair synchronously. Starting multiple requests while Ollama is
    # loading a model can multiply the cold-start delay, and some community GGUF
    # reranker tags expose a completion capability but do not emit yes/no logits.
    try:
        model_scores = [_ollama_pair_score(model, query, _candidate_text(candidates[0]))]
        remaining = candidates[1:]
        if remaining:
            workers = min(
                len(remaining), env_int("OLLAMA_RERANKER_CONCURRENCY", 2, minimum=1)
            )
            with ThreadPoolExecutor(max_workers=workers) as executor:
                model_scores.extend(
                    executor.map(
                        lambda item: _ollama_pair_score(model, query, _candidate_text(item)),
                        remaining,
                    )
                )
    except Exception as exc:
        _OLLAMA_DISABLED_REASON = f"ollama_incompatible:{type(exc).__name__}"
        return None

    raw_scores = [float(item.get("score", 0.0)) for item in candidates]
    maximum = max(raw_scores, default=0.0)
    retrieval_scores = [score / maximum if maximum > 0 else 0.0 for score in raw_scores]
    # The small retrieval component deterministically breaks binary-score ties.
    scores = [
        0.95 * model_score + 0.05 * retrieval_score
        for model_score, retrieval_score in zip(model_scores, retrieval_scores)
    ]
    return scores, model


def get_qwen_reranker():
    """Load Qwen3-Reranker once using the official SentenceTransformers adapter."""
    global _QWEN_MODEL, _QWEN_LOAD_ATTEMPTED, _QWEN_LOAD_ERROR
    if _QWEN_LOAD_ATTEMPTED:
        return _QWEN_MODEL
    _QWEN_LOAD_ATTEMPTED = True
    try:
        from sentence_transformers import CrossEncoder

        allow_downloads = env_bool("RAG_ALLOW_MODEL_DOWNLOADS", False)
        _QWEN_MODEL = CrossEncoder(
            QWEN_RERANKER_MODEL,
            prompts={"ecommerce": QWEN_TASK_PROMPT},
            default_prompt_name="ecommerce",
            local_files_only=not allow_downloads,
            trust_remote_code=True,
            max_length=env_int("QWEN_RERANKER_MAX_LENGTH", 2048, minimum=128),
        )
    except Exception as exc:
        _QWEN_MODEL = None
        _QWEN_LOAD_ERROR = f"huggingface_unavailable:{type(exc).__name__}"
    return _QWEN_MODEL


def _tokens(text: str) -> set[str]:
    from .task6_lexical_search import tokenize

    return set(tokenize(text))


def _candidate_text(candidate: dict) -> str:
    """Expose title/topic aliases to every reranker, not only raw chunk text."""
    metadata = candidate.get("metadata", {}) or {}
    return "\n".join(
        str(value)
        for value in (
            metadata.get("title", ""),
            metadata.get("topic", ""),
            metadata.get("subtopic", ""),
            metadata.get("aliases", ""),
            candidate.get("content", ""),
        )
        if value
    )


def _ngrams(text: str, size: int = 2) -> set[tuple[str, ...]]:
    from .task6_lexical_search import tokenize

    words = tokenize(text, expand_aliases=False)
    return {tuple(words[index : index + size]) for index in range(len(words) - size + 1)}


def _fallback_scores(query: str, candidates: list[dict]) -> list[float]:
    query_tokens = _tokens(query)
    query_bigrams = _ngrams(query)
    raw_scores = [float(item.get("score", 0.0)) for item in candidates]
    maximum = max(raw_scores, default=0.0)
    retrieval_scores = [score / maximum if maximum > 0 else 0.0 for score in raw_scores]
    scores: list[float] = []
    for candidate, retrieval_score in zip(candidates, retrieval_scores):
        candidate_text = _candidate_text(candidate)
        document_tokens = _tokens(candidate_text)
        coverage = len(query_tokens & document_tokens) / max(1, len(query_tokens))
        document_bigrams = _ngrams(candidate_text)
        phrase_coverage = len(query_bigrams & document_bigrams) / max(1, len(query_bigrams))
        scores.append(
            0.25 * coverage + 0.65 * phrase_coverage + 0.10 * retrieval_score
        )
    return scores


def rerank_cross_encoder(
    query: str, candidates: list[dict], top_k: int = 5
) -> list[dict]:
    """Re-score candidates with Qwen3-Reranker-0.6B and sort descending."""
    if not candidates or top_k <= 0:
        return []
    ollama_result = _ollama_scores(query, candidates)
    model = None
    reranker_name = QWEN_RERANKER_MODEL
    if ollama_result is not None:
        scores, ollama_model = ollama_result
        reranker_name = f"ollama:{ollama_model}"
    elif RERANK_BACKEND in {"auto", "huggingface", "hf"}:
        model = get_qwen_reranker()

    if ollama_result is None and model is not None:
        import torch

        pairs = [(query, _candidate_text(item)) for item in candidates]
        predicted = model.predict(
            pairs,
            batch_size=env_int("QWEN_RERANKER_BATCH_SIZE", 2, minimum=1),
            show_progress_bar=False,
            activation_fn=torch.nn.Sigmoid(),
        )
        scores = [float(score) for score in predicted]
    elif ollama_result is None:
        scores = _fallback_scores(query, candidates)
        reranker_name = "bilingual_token_overlap_fallback"

    reranked = []
    for candidate, score in zip(candidates, scores):
        item = {**candidate, "metadata": dict(candidate.get("metadata", {}))}
        item["retrieval_score"] = float(candidate.get("score", 0.0))
        item["score"] = round(float(score), 6)
        item["metadata"]["reranker"] = reranker_name
        if reranker_name == "bilingual_token_overlap_fallback":
            reasons = [reason for reason in (_OLLAMA_DISABLED_REASON, _QWEN_LOAD_ERROR) if reason]
            if RERANK_BACKEND == "fallback":
                reasons.insert(0, "backend_forced_fallback")
            item["metadata"]["reranker_fallback_reason"] = ";".join(reasons) or "model_unavailable"
        reranked.append(item)
    return sorted(reranked, key=lambda item: item["score"], reverse=True)[:top_k]


def _cosine_similarity(left: list[float], right: list[float]) -> float:
    if not left or not right or len(left) != len(right):
        return 0.0
    dot = sum(a * b for a, b in zip(left, right))
    left_norm = math.sqrt(sum(value * value for value in left))
    right_norm = math.sqrt(sum(value * value for value in right))
    if not left_norm or not right_norm:
        return 0.0
    return dot / (left_norm * right_norm)


def rerank_mmr(
    query_embedding: list[float],
    candidates: list[dict],
    top_k: int = 5,
    lambda_param: float = 0.7,
) -> list[dict]:
    """Select passages balancing query relevance and inter-result diversity."""
    if not 0.0 <= lambda_param <= 1.0:
        raise ValueError("lambda_param must be between 0 and 1")
    if top_k <= 0:
        return []
    selected: list[int] = []
    selected_scores: dict[int, float] = {}
    remaining = list(range(len(candidates)))
    while remaining and len(selected) < top_k:
        best_index = remaining[0]
        best_mmr = float("-inf")
        for index in remaining:
            embedding = candidates[index].get("embedding", [])
            relevance = _cosine_similarity(query_embedding, embedding)
            redundancy = max(
                (
                    _cosine_similarity(
                        embedding, candidates[selected_index].get("embedding", [])
                    )
                    for selected_index in selected
                ),
                default=0.0,
            )
            mmr_score = lambda_param * relevance - (1 - lambda_param) * redundancy
            if mmr_score > best_mmr:
                best_index, best_mmr = index, mmr_score
        selected.append(best_index)
        selected_scores[best_index] = best_mmr
        remaining.remove(best_index)
    return [
        {**candidates[index], "score": round(selected_scores[index], 6)}
        for index in selected
    ]


def rerank_rrf(
    ranked_lists: list[list[dict]], top_k: int = 5, k: int = 60
) -> list[dict]:
    """Fuse rank lists with ``sum(1 / (k + rank))`` using one-based ranks."""
    if top_k <= 0:
        return []
    if k < 0:
        raise ValueError("k must be non-negative")
    scores: dict[str, float] = {}
    items: dict[str, dict] = {}
    ranks: dict[str, list[int]] = {}
    for ranked_list in ranked_lists:
        seen_in_list: set[str] = set()
        for rank, candidate in enumerate(ranked_list, 1):
            key = re.sub(r"\s+", " ", str(candidate.get("content", "")).strip())
            if not key or key in seen_in_list:
                continue
            seen_in_list.add(key)
            scores[key] = scores.get(key, 0.0) + 1.0 / (k + rank)
            ranks.setdefault(key, []).append(rank)
            items.setdefault(key, candidate)

    ordered_keys = sorted(
        scores,
        key=lambda key: (-scores[key], min(ranks[key]), key),
    )
    output: list[dict] = []
    for key in ordered_keys[:top_k]:
        candidate = items[key]
        item = {**candidate, "metadata": dict(candidate.get("metadata", {}))}
        item["retrieval_score"] = float(candidate.get("score", 0.0))
        item["score"] = round(scores[key], 8)
        item["metadata"]["rrf_ranks"] = ",".join(map(str, ranks[key]))
        output.append(item)
    return output


def rerank(
    query: str,
    candidates: list[dict],
    top_k: int = 5,
    method: str = "cross_encoder",
) -> list[dict]:
    """Unified reranking interface used by the tests and retrieval pipeline."""
    if method == "cross_encoder":
        return rerank_cross_encoder(query, candidates, top_k)
    if method == "rrf":
        return rerank_rrf([candidates], top_k=top_k)
    if method == "mmr":
        from .task4_chunking_indexing import encode_texts

        embedded_candidates = []
        missing = [item for item in candidates if "embedding" not in item]
        missing_embeddings = encode_texts(item["content"] for item in missing)
        embedding_iterator = iter(missing_embeddings)
        for item in candidates:
            embedded_candidates.append(
                item if "embedding" in item else {**item, "embedding": next(embedding_iterator)}
            )
        return rerank_mmr(
            encode_texts([query])[0], embedded_candidates, top_k=top_k
        )
    raise ValueError(f"Unknown rerank method: {method}")


if __name__ == "__main__":
    examples = [
        {"content": "Chính sách trả hàng trong 15 ngày", "score": 0.8, "metadata": {}},
        {"content": "Các phương thức thanh toán", "score": 0.6, "metadata": {}},
        {"content": "Quy định đăng bán sản phẩm", "score": 0.5, "metadata": {}},
    ]
    for result in rerank("chính sách trả hàng", examples, top_k=2):
        print(f"[{result['score']:.3f}] {result['content']}")
