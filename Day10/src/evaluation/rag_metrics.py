from __future__ import annotations


def evaluate_retrieval(test_set: list[dict], query_fn) -> dict:
    details: list[dict] = []
    hits = 0
    reciprocal_ranks: list[float] = []

    for case in test_set:
        results = query_fn(case["query"])
        expected = [term.lower() for term in case.get("expected_terms", [])]
        rank = 0
        for position, item in enumerate(results, start=1):
            text = f"{item.get('title', '')} {item.get('summary', '')}".lower()
            if all(term in text for term in expected):
                rank = position
                break
        hit = rank > 0
        hits += int(hit)
        reciprocal_ranks.append(1 / rank if rank else 0.0)
        details.append({"query": case["query"], "hit": hit, "rank": rank, "top_results": results[:3]})

    total = len(test_set)
    return {
        "test_cases": total,
        "hit_rate": round(hits / total, 4) if total else 0.0,
        "mrr": round(sum(reciprocal_ranks) / total, 4) if total else 0.0,
        "details": details,
    }
