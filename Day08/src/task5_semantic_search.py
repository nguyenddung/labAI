"""Task 5 - multilingual dense retrieval over the Task 4 Chroma index."""

from __future__ import annotations

from .task4_chunking_indexing import encode_texts, get_collection


def expand_query(query: str) -> str:
    """Add a few domain aliases (lightweight query expansion, no LLM call)."""
    normalized = query.casefold()
    aliases = {
        "payment": "thanh toán phương thức trả tiền",
        "refund": "hoàn tiền trả hàng",
        "return": "trả hàng hoàn trả",
        "seller": "người bán nhà bán hàng",
        "tracking": "theo dõi vận chuyển mã vận đơn",
        "thanh toán": "payment methods",
        "hoàn tiền": "refund return",
        "trả hàng": "return refund",
        "người bán": "seller listing",
        "theo dõi": "order tracking",
        "quốc gia khác": "mua hàng xuyên biên giới foreign marketplace local delivery address",
        "nước ngoài": "international overseas cross-border Hàng Quốc tế",
        "hàng quốc tế": "international products overseas seller nhập khẩu",
        "cross-border": "xuyên biên giới quốc gia khác nước ngoài",
        "international": "quốc tế nước ngoài xuyên biên giới",
        "mua hàng": "đặt hàng purchase order checkout",
        "đặt hàng": "mua hàng purchase order checkout",
        "vận chuyển": "shipping delivery logistics mã vận đơn",
        "cccd": "thông tin người mua nhập khẩu thông quan",
        "hải quan": "customs thông quan nhập khẩu",
        "bảo mật": "security privacy OTP mật khẩu",
        "dữ liệu cá nhân": "privacy personal data bảo mật",
    }
    additions = [value for key, value in aliases.items() if key in normalized]
    return " ".join([query, *additions]).strip()


def semantic_search(
    query: str,
    top_k: int = 10,
    metadata_filter: dict | None = None,
) -> list[dict]:
    """Return cosine-similarity results sorted from most to least relevant."""
    query = str(query).strip()
    if not query or top_k <= 0:
        return []
    collection = get_collection(auto_build=True)
    if collection is None or collection.count() == 0:
        return []

    count = min(int(top_k), collection.count())
    kwargs = {
        "query_embeddings": [encode_texts([expand_query(query)])[0]],
        "n_results": count,
        "include": ["documents", "metadatas", "distances"],
    }
    if metadata_filter:
        kwargs["where"] = metadata_filter
    response = collection.query(**kwargs)

    documents = (response.get("documents") or [[]])[0]
    metadatas = (response.get("metadatas") or [[]])[0]
    distances = (response.get("distances") or [[]])[0]
    results = [
        {
            "content": document,
            "score": round(float(1.0 - distance), 6),
            "metadata": metadata or {},
        }
        for document, metadata, distance in zip(documents, metadatas, distances)
    ]
    return sorted(results, key=lambda item: item["score"], reverse=True)[:count]


if __name__ == "__main__":
    for result in semantic_search("quy định trả hàng hoàn tiền shopee", top_k=5):
        print(f"[{result['score']:.3f}] {result['content'][:100]}...")
