#!/usr/bin/env python3
"""Run the reproducible Phase 2 retrieval-strategy comparison.

Examples:
    python scripts/evaluate_phase2.py --provider lexical
    python scripts/evaluate_phase2.py --provider local --output report/phase2_results.json

The lexical provider is dependency-free and useful for a quick smoke test.  The
local provider uses the multilingual Sentence Transformers model configured by
``src.embeddings.LocalEmbedder`` and is the provider used for the final report.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from ingest import chunk_document, load_documents  # noqa: E402
from src import (  # noqa: E402
    ChunkingStrategyComparator,
    Document,
    EmbeddingStore,
    FixedSizeChunker,
    KnowledgeBaseAgent,
    LocalEmbedder,
    RecursiveChunker,
    SentenceChunker,
    _mock_embed,
)

TOKEN_PATTERN = re.compile(r"\w+", re.UNICODE)
SENTENCE_BOUNDARY = re.compile(r"(?<=[.!?])\s+|\n+")
STOP_WORDS = {
    "ai",
    "bao",
    "bị",
    "cho",
    "có",
    "của",
    "được",
    "gì",
    "khi",
    "là",
    "một",
    "như",
    "những",
    "phải",
    "sản",
    "theo",
    "thế",
    "thì",
    "trong",
    "từ",
    "và",
    "với",
}


def normalize_text(value: str) -> str:
    """Lowercase text and remove accents for deterministic matching."""
    decomposed = unicodedata.normalize("NFD", value.lower())
    without_accents = "".join(char for char in decomposed if unicodedata.category(char) != "Mn")
    return " ".join(TOKEN_PATTERN.findall(without_accents.replace("đ", "d")))


def content_tokens(value: str) -> list[str]:
    return [token for token in normalize_text(value).split() if token not in STOP_WORDS]


class TokenHashEmbedder:
    """Dependency-free token hashing baseline with meaningful lexical overlap."""

    def __init__(self, dim: int = 1024) -> None:
        self.dim = dim
        self._backend_name = f"token-hash-{dim}d"

    def __call__(self, text: str) -> list[float]:
        tokens = content_tokens(text)
        features = tokens + [f"{left}_{right}" for left, right in zip(tokens, tokens[1:])]
        vector = [0.0] * self.dim
        for feature in features:
            digest = hashlib.blake2b(feature.encode("utf-8"), digest_size=8).digest()
            index = int.from_bytes(digest[:4], "big") % self.dim
            sign = 1.0 if digest[4] & 1 else -1.0
            vector[index] += sign
        norm = math.sqrt(sum(value * value for value in vector)) or 1.0
        return [value / norm for value in vector]


class CachingEmbedder:
    """Cache exact text embeddings across strategies and repeated agent calls."""

    def __init__(self, backend: Callable[[str], list[float]]) -> None:
        self.backend = backend
        self.cache: dict[str, list[float]] = {}
        self._backend_name = getattr(backend, "_backend_name", backend.__class__.__name__)

    def __call__(self, text: str) -> list[float]:
        if text not in self.cache:
            self.cache[text] = self.backend(text)
        return list(self.cache[text])


class HeadingRecursiveChunker:
    """Preserve Markdown sections, then recursively split oversized sections."""

    def __init__(self, chunk_size: int = 700) -> None:
        self.chunk_size = chunk_size

    def chunk(self, text: str) -> list[str]:
        if not text or not text.strip():
            return []

        title_match = re.search(r"^#\s+.+$", text, flags=re.MULTILINE)
        title = title_match.group(0).strip() if title_match else ""
        body = text[title_match.end() :].strip() if title_match else text.strip()
        sections = re.split(r"(?=^##\s)", body, flags=re.MULTILINE)
        chunks: list[str] = []
        for section in sections:
            section = section.strip()
            if not section:
                continue
            prefix = f"{title}\n\n" if title else ""
            available_size = max(1, self.chunk_size - len(prefix))
            section_chunks = RecursiveChunker(chunk_size=available_size).chunk(section)
            chunks.extend(f"{prefix}{piece}".strip() for piece in section_chunks)
        return chunks


@dataclass(frozen=True)
class StrategySpec:
    member: str
    student_id: str
    name: str
    chunker_factory: Callable[[], Any]


STRATEGIES = [
    StrategySpec("Nguyễn Đức Dũng", "2A202601096", "fixed_500_overlap_50", lambda: FixedSizeChunker(500, 50)),
    StrategySpec("Nguyễn Châu Thanh", "2A202601382", "recursive_450", lambda: RecursiveChunker(chunk_size=450)),
    StrategySpec("Phan Văn Tình", "2A202601430", "sentences_2", lambda: SentenceChunker(2)),
    StrategySpec("Nguyễn Mai Hoàng Anh", "2A202601118", "heading_recursive_700", lambda: HeadingRecursiveChunker(700)),
]


class ExtractiveLLM:
    """Small offline answerer that returns the best evidence sentences."""

    def __call__(self, prompt: str) -> str:
        context = prompt.split("Context:\n", 1)[1].rsplit("\n\nQuestion:", 1)[0]
        question = prompt.rsplit("Question: ", 1)[1].split("\nAnswer:", 1)[0]
        query_tokens = set(content_tokens(question))

        candidates: list[str] = []
        for candidate in SENTENCE_BOUNDARY.split(context):
            candidate = candidate.strip()
            if not candidate or candidate.startswith("[Chunk "):
                continue
            if candidate not in candidates:
                candidates.append(candidate)

        ranked: list[tuple[float, int, str]] = []
        for index, candidate in enumerate(candidates):
            candidate_tokens = set(content_tokens(candidate))
            overlap = len(query_tokens & candidate_tokens)
            coverage = overlap / max(1, len(query_tokens))
            ranked.append((overlap + coverage, -index, candidate))
        ranked.sort(reverse=True)
        return " ".join(candidate for score, _, candidate in ranked if score > 0)


class FilteredStoreView:
    """Expose a filtered store through the interface expected by the agent."""

    def __init__(self, store: EmbeddingStore, metadata_filter: dict[str, Any]) -> None:
        self.store = store
        self.metadata_filter = metadata_filter

    def search(self, query: str, top_k: int = 3) -> list[dict[str, Any]]:
        return self.store.search_with_filter(query, top_k=top_k, metadata_filter=self.metadata_filter)


def load_benchmark(path: Path) -> list[dict[str, Any]]:
    loaded = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(loaded, list) or len(loaded) != 5:
        raise ValueError("benchmark_queries.json must contain exactly five queries")
    return loaded


def choose_embedder(provider: str) -> Callable[[str], list[float]]:
    if provider == "local":
        try:
            return CachingEmbedder(LocalEmbedder())
        except Exception as error:
            raise RuntimeError(
                "Local embedder is unavailable. Install requirements-local.txt, "
                "or run the smoke-test provider with --provider lexical."
            ) from error
    if provider == "lexical":
        return CachingEmbedder(TokenHashEmbedder())
    return CachingEmbedder(_mock_embed)


def build_strategy_store(
    documents: list[Document],
    chunker: Any,
    embedding_fn: Callable[[str], list[float]],
    collection_name: str,
) -> tuple[EmbeddingStore, list[Document]]:
    chunk_documents: list[Document] = []
    for document in documents:
        chunk_documents.extend(chunk_document(document, chunker))
    store = EmbeddingStore(collection_name=collection_name, embedding_fn=embedding_fn)
    store.add_documents(chunk_documents)
    return store, chunk_documents


def contains_all_terms(answer: str, terms: list[str]) -> bool:
    normalized_answer = normalize_text(answer)
    return all(normalize_text(term) in normalized_answer for term in terms)


def result_contains_evidence(result: dict[str, Any], item: dict[str, Any]) -> bool:
    if result["metadata"].get("doc_id") not in set(item["relevant_doc_ids"]):
        return False
    normalized_content = normalize_text(result["content"])
    term_hits = sum(
        normalize_text(term) in normalized_content for term in item["answer_terms"]
    )
    minimum_hits = max(1, math.ceil(len(item["answer_terms"]) / 2))
    return term_hits >= minimum_hits


def score_query(hit_rank: int | None, answer_correct: bool) -> int:
    if hit_rank == 1 and answer_correct:
        return 2
    if hit_rank is not None:
        return 1
    return 0


def run_baseline(documents: list[Document]) -> dict[str, Any]:
    selected_ids = {
        "shopee-return-eligibility",
        "shopee-return-shipping-fees",
        "tiktok-inconsistent-promotion",
    }
    comparator = ChunkingStrategyComparator()
    baseline: dict[str, Any] = {}
    for document in documents:
        if document.id not in selected_ids:
            continue
        comparison = comparator.compare(document.content, chunk_size=400)
        baseline[document.id] = {
            strategy: {"count": stats["count"], "avg_length": round(stats["avg_length"], 2)}
            for strategy, stats in comparison.items()
        }
    return baseline


def evaluate_strategy(
    spec: StrategySpec,
    documents: list[Document],
    benchmark: list[dict[str, Any]],
    embedding_fn: Callable[[str], list[float]],
) -> dict[str, Any]:
    store, chunks = build_strategy_store(
        documents,
        spec.chunker_factory(),
        embedding_fn,
        collection_name=f"phase2_{spec.name}",
    )
    query_results: list[dict[str, Any]] = []
    reciprocal_ranks: list[float] = []
    total_score = 0
    hit_at_1 = 0
    hit_at_3 = 0
    extractive_llm = ExtractiveLLM()

    for item in benchmark:
        metadata_filter = item.get("metadata_filter")
        if metadata_filter:
            results = store.search_with_filter(item["query"], top_k=3, metadata_filter=metadata_filter)
            agent_store: Any = FilteredStoreView(store, metadata_filter)
        else:
            results = store.search(item["query"], top_k=3)
            agent_store = store

        hit_rank = next(
            (
                rank
                for rank, result in enumerate(results, start=1)
                if result_contains_evidence(result, item)
            ),
            None,
        )
        answer = KnowledgeBaseAgent(agent_store, extractive_llm).answer(item["query"], top_k=3)
        answer_correct = contains_all_terms(answer, item["answer_terms"])
        points = score_query(hit_rank, answer_correct)
        total_score += points
        hit_at_1 += int(hit_rank == 1)
        hit_at_3 += int(hit_rank is not None)
        reciprocal_ranks.append(1.0 / hit_rank if hit_rank else 0.0)

        query_results.append(
            {
                "id": item["id"],
                "query": item["query"],
                "metadata_filter": metadata_filter,
                "hit_rank": hit_rank,
                "answer_correct": answer_correct,
                "points": points,
                "answer": answer,
                "top_3": [
                    {
                        "rank": rank,
                        "doc_id": result["metadata"].get("doc_id"),
                        "chunk_index": result["metadata"].get("chunk_index"),
                        "score": round(float(result["score"]), 6),
                        "preview": " ".join(result["content"].split())[:180],
                    }
                    for rank, result in enumerate(results, start=1)
                ],
            }
        )

    q5 = benchmark[-1]
    unfiltered_q5 = store.search(q5["query"], top_k=3)
    filtered_q5 = store.search_with_filter(
        q5["query"], top_k=3, metadata_filter=q5["metadata_filter"]
    )

    return {
        "member": spec.member,
        "student_id": spec.student_id,
        "strategy": spec.name,
        "chunk_count": len(chunks),
        "avg_chunk_length": round(sum(len(chunk.content) for chunk in chunks) / max(1, len(chunks)), 2),
        "hit_at_1": hit_at_1,
        "hit_at_3": hit_at_3,
        "mrr": round(sum(reciprocal_ranks) / len(reciprocal_ranks), 4),
        "score": total_score,
        "queries": query_results,
        "filter_comparison_q5": {
            "unfiltered_doc_ids": [result["metadata"].get("doc_id") for result in unfiltered_q5],
            "filtered_doc_ids": [result["metadata"].get("doc_id") for result in filtered_q5],
        },
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Compare Phase 2 retrieval strategies on the K4 corpus.")
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=ROOT_DIR / "data" / "k4_ecommerce",
        help="Directory containing the Phase 2 .md/.txt corpus",
    )
    parser.add_argument(
        "--benchmark",
        type=Path,
        default=ROOT_DIR / "data" / "k4_ecommerce" / "benchmark_queries.json",
        help="JSON file containing exactly five benchmark queries",
    )
    parser.add_argument(
        "--provider",
        choices=["local", "lexical", "mock"],
        default="local",
        help="Embedding backend; local is required for the final comparison",
    )
    parser.add_argument("--output", type=Path, help="Optional JSON output path")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    documents = load_documents(args.data_dir)
    if not 5 <= len(documents) <= 10:
        raise ValueError(f"Phase 2 requires 5-10 documents; found {len(documents)}")

    benchmark = load_benchmark(args.benchmark)
    embedding_fn = choose_embedder(args.provider)
    results = {
        "provider": args.provider,
        "backend": getattr(embedding_fn, "_backend_name", embedding_fn.__class__.__name__),
        "document_count": len(documents),
        "benchmark_count": len(benchmark),
        "baseline": run_baseline(documents),
        "strategies": [
            evaluate_strategy(spec, documents, benchmark, embedding_fn) for spec in STRATEGIES
        ],
    }

    print(f"Backend: {results['backend']}")
    print("strategy                       chunks  avg_len  hit@1  hit@3  MRR     score")
    for strategy in results["strategies"]:
        print(
            f"{strategy['strategy']:<30} "
            f"{strategy['chunk_count']:>6} "
            f"{strategy['avg_chunk_length']:>8.2f} "
            f"{strategy['hit_at_1']:>6}/5 "
            f"{strategy['hit_at_3']:>6}/5 "
            f"{strategy['mrr']:>7.4f} "
            f"{strategy['score']:>5}/10"
        )

    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"Saved detailed results to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
