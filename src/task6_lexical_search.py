"""Task 6 - Vietnamese/English BM25 retrieval over Task 4 chunks."""

from __future__ import annotations

import re
import unicodedata
from functools import lru_cache

from .task4_chunking_indexing import chunk_documents, load_documents

CORPUS: list[dict] = []

# These words are frequent question scaffolding or platform boilerplate. Keeping
# them caused false positives such as ranking a refund page for "mua hàng ở quốc
# gia khác" merely because both passages contained "Shopee" and "hàng".
STOP_WORDS = {
    "a", "an", "and", "are", "do", "does", "for", "how", "in", "is", "of",
    "on", "the", "to", "what", "which", "with",
    "cac", "cach", "cho", "co", "cua", "da", "dang", "de", "duoc", "gi",
    "ho", "lam", "la", "mot", "nao", "nhung", "o", "sao", "shopee", "tai",
    "the", "thi", "toi", "tren", "tro", "va", "ve", "voi",
}

TOKEN_ALIASES = {
    "payment": ("thanh", "toan"),
    "methods": ("phuong", "thuc"),
    "refund": ("hoan", "tien"),
    "return": ("tra", "hang"),
    "tracking": ("theo", "doi", "van", "don"),
    "seller": ("nguoi", "ban"),
    "listing": ("niem", "yet", "dang", "ban"),
    "international": ("quoc", "te", "nuoc", "ngoai"),
    "overseas": ("nuoc", "ngoai", "quoc", "te"),
    "foreign": ("nuoc", "ngoai", "quoc", "gia", "khac"),
    "shipping": ("van", "chuyen", "giao", "hang"),
    "customs": ("hai", "quan", "thong", "quan"),
    "privacy": ("bao", "mat", "du", "lieu", "ca", "nhan"),
    "security": ("bao", "ve", "tai", "khoan", "otp"),
}

PHRASE_ALIASES = {
    "quoc gia khac": ("cross", "border", "foreign", "marketplace"),
    "nuoc ngoai": ("international", "overseas", "cross", "border"),
    "hang quoc te": ("international", "products", "imported", "goods"),
    "mua hang": ("purchase", "order", "checkout"),
    "dat hang": ("purchase", "order", "checkout"),
    "dang ban": ("seller", "listing", "niem", "yet"),
    "nguoi ban": ("seller", "listing"),
    "phuong thuc thanh toan": ("payment", "methods"),
    "doi phuong thuc": ("change", "payment"),
    "tra hang": ("return", "refund"),
    "hoan tien": ("refund", "return"),
    "ma van don": ("tracking", "shipment"),
    "du lieu ca nhan": ("privacy", "personal", "data"),
    "thong quan": ("customs", "import"),
}


def normalize_text(text: str) -> str:
    folded = unicodedata.normalize("NFD", str(text).casefold())
    # Vietnamese đ/Đ is a distinct letter and is not decomposed by Unicode NFD.
    # Map it explicitly so "địa chỉ" and "dia chi" share the same token form.
    return "".join(
        char for char in folded if unicodedata.category(char) != "Mn"
    ).replace("đ", "d")


def tokenize(
    text: str,
    *,
    expand_aliases: bool = True,
    remove_stopwords: bool = True,
) -> list[str]:
    """Normalize Vietnamese and optionally add bilingual domain aliases."""
    normalized = normalize_text(text)
    tokens = re.findall(r"[a-z0-9]+", normalized)
    if remove_stopwords:
        tokens = [token for token in tokens if token not in STOP_WORDS]
    if not expand_aliases:
        return tokens

    expanded = list(tokens)
    for token in tokens:
        expanded.extend(TOKEN_ALIASES.get(token, ()))
    for phrase, aliases in PHRASE_ALIASES.items():
        if phrase in normalized:
            expanded.extend(aliases)
    return expanded


def build_bm25_index(corpus: list[dict]):
    """Build a BM25Okapi index including title/topic aliases in each passage."""
    from rank_bm25 import BM25Okapi

    tokenized_corpus = []
    for document in corpus:
        metadata = document.get("metadata", {}) or {}
        searchable = " ".join(
            str(value)
            for value in (
                metadata.get("title", ""),
                metadata.get("topic", ""),
                metadata.get("aliases", ""),
                document.get("content", ""),
            )
        )
        tokenized_corpus.append(tokenize(searchable))
    return BM25Okapi(tokenized_corpus, k1=1.5, b=0.75)


@lru_cache(maxsize=1)
def _get_index():
    global CORPUS
    CORPUS = chunk_documents(load_documents())
    if not CORPUS:
        return None
    return build_bm25_index(CORPUS)


def refresh_index() -> None:
    """Clear cached corpus/index after standardized data changes."""
    global CORPUS
    CORPUS = []
    _get_index.cache_clear()


def lexical_search(query: str, top_k: int = 10) -> list[dict]:
    """Return positive BM25 matches sorted by descending score."""
    # Query term repetition should not count as extra evidence.
    query_tokens = list(dict.fromkeys(tokenize(query)))
    if not query_tokens or top_k <= 0:
        return []
    bm25 = _get_index()
    if bm25 is None:
        return []

    scores = bm25.get_scores(query_tokens)
    ranked_indices = sorted(
        range(len(scores)), key=lambda index: float(scores[index]), reverse=True
    )
    results: list[dict] = []
    for index in ranked_indices:
        score = float(scores[index])
        if score <= 0:
            continue
        document = CORPUS[index]
        results.append(
            {
                "content": document["content"],
                "score": round(score, 6),
                "metadata": dict(document.get("metadata", {})),
            }
        )
        if len(results) >= top_k:
            break
    return results


if __name__ == "__main__":
    for result in lexical_search("mua hàng Shopee ở quốc gia khác", top_k=5):
        print(f"[{result['score']:.3f}] {result['content'][:100]}...")
