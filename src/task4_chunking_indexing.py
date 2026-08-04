"""Task 4 - load, chunk, embed, and index the standardized corpus."""

from __future__ import annotations

import hashlib
import os
import re
from functools import lru_cache
from pathlib import Path
from typing import Iterable

STANDARDIZED_DIR = Path(__file__).parent.parent / "data" / "standardized"
CHROMA_DIR = Path(__file__).parent.parent / "chroma_db"

# Recursive character splitting keeps Markdown paragraphs/headings intact before
# falling back to sentence/word boundaries. 500 characters fits focused policy
# clauses; a 50-character overlap keeps conditions around a boundary together.
CHUNK_SIZE = 500
CHUNK_OVERLAP = 50
CHUNKING_METHOD = "recursive"

# This 384-dimensional model is multilingual, small enough for a classroom CPU,
# and was already validated on the Vietnamese Day 07 corpus. A deterministic
# character-ngram embedding is available when model weights are not cached.
EMBEDDING_MODEL = os.getenv(
    "EMBEDDING_MODEL",
    "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
)
EMBEDDING_DIM = 384
VECTOR_STORE = "chromadb"
COLLECTION_NAME = "ecommerce_support_docs"


def _parse_front_matter(text: str) -> tuple[dict, str]:
    """Parse the scalar YAML-like header emitted by Task 3 without PyYAML."""
    if not text.startswith("---\n"):
        return {}, text
    end = text.find("\n---\n", 4)
    if end < 0:
        return {}, text
    metadata: dict[str, str] = {}
    for line in text[4:end].splitlines():
        key, separator, value = line.partition(":")
        if separator and key.strip():
            metadata[key.strip()] = value.strip()
    return metadata, text[end + 5 :].lstrip()


def load_documents() -> list[dict]:
    """Read all non-empty Markdown documents with normalized metadata."""
    documents: list[dict] = []
    if not STANDARDIZED_DIR.exists():
        return documents
    for md_file in sorted(STANDARDIZED_DIR.rglob("*.md")):
        raw = md_file.read_text(encoding="utf-8-sig").strip()
        if not raw:
            continue
        front_matter, body = _parse_front_matter(raw)
        doc_type = front_matter.get(
            "type", "legal" if "legal" in md_file.parts else "news"
        )
        metadata = {
            **front_matter,
            "source": front_matter.get("source", md_file.name),
            "type": doc_type,
            "customer_role": front_matter.get("customer_role", "both"),
            "path": str(md_file.relative_to(STANDARDIZED_DIR)).replace("\\", "/"),
        }
        documents.append({"content": body or raw, "metadata": metadata})
    return documents


def _fallback_split(text: str) -> list[str]:
    """Dependency-free recursive splitter used only if LangChain is unavailable."""
    paragraphs = [part.strip() for part in re.split(r"\n\s*\n", text) if part.strip()]
    chunks: list[str] = []
    current = ""
    for paragraph in paragraphs:
        pending = paragraph
        while len(pending) > CHUNK_SIZE:
            cut = pending.rfind(" ", 0, CHUNK_SIZE + 1)
            cut = cut if cut > CHUNK_OVERLAP else CHUNK_SIZE
            piece = pending[:cut].strip()
            if current:
                chunks.append(current)
                current = ""
            chunks.append(piece)
            pending = pending[max(0, cut - CHUNK_OVERLAP) :].strip()
        proposal = f"{current}\n\n{pending}".strip() if current else pending
        if len(proposal) <= CHUNK_SIZE:
            current = proposal
        else:
            if current:
                chunks.append(current)
            overlap = current[-CHUNK_OVERLAP:].strip() if current else ""
            current = f"{overlap} {pending}".strip()
    if current:
        chunks.append(current)
    return chunks


def chunk_documents(documents: list[dict]) -> list[dict]:
    """Split documents and preserve source, role, and deterministic chunk index."""
    try:
        from langchain_text_splitters import RecursiveCharacterTextSplitter

        splitter = RecursiveCharacterTextSplitter(
            chunk_size=CHUNK_SIZE,
            chunk_overlap=CHUNK_OVERLAP,
            separators=["\n## ", "\n### ", "\n\n", "\n", ". ", " ", ""],
            length_function=len,
        )
        split_text = splitter.split_text
    except ImportError:
        split_text = _fallback_split

    chunks: list[dict] = []
    for document in documents:
        content = str(document.get("content", "")).strip()
        if not content:
            continue
        for index, chunk_text in enumerate(split_text(content)):
            chunk_text = chunk_text.strip()
            if not chunk_text:
                continue
            chunks.append(
                {
                    "content": chunk_text,
                    "metadata": {**document.get("metadata", {}), "chunk_index": index},
                }
            )
    return chunks


@lru_cache(maxsize=1)
def get_embedding_model():
    """Load the multilingual SentenceTransformer once, preferring cached weights."""
    from sentence_transformers import SentenceTransformer

    allow_downloads = os.getenv("RAG_ALLOW_MODEL_DOWNLOADS", "0") == "1"
    return SentenceTransformer(
        EMBEDDING_MODEL,
        local_files_only=not allow_downloads,
    )


def encode_texts(texts: Iterable[str]) -> list[list[float]]:
    """Encode texts to unit vectors, with a deterministic offline fallback."""
    values = [str(text) for text in texts]
    if not values:
        return []
    try:
        model = get_embedding_model()
        embeddings = model.encode(
            values,
            batch_size=16,
            show_progress_bar=False,
            normalize_embeddings=True,
        )
        return embeddings.tolist()
    except Exception:
        from sklearn.feature_extraction.text import HashingVectorizer

        vectorizer = HashingVectorizer(
            n_features=EMBEDDING_DIM,
            analyzer="char_wb",
            ngram_range=(3, 5),
            alternate_sign=False,
            norm="l2",
        )
        return vectorizer.transform(values).toarray().astype("float32").tolist()


def embed_chunks(chunks: list[dict]) -> list[dict]:
    """Return chunk copies with an ``embedding`` list attached."""
    embeddings = encode_texts(chunk.get("content", "") for chunk in chunks)
    return [
        {**chunk, "metadata": dict(chunk.get("metadata", {})), "embedding": embedding}
        for chunk, embedding in zip(chunks, embeddings)
    ]


@lru_cache(maxsize=1)
def get_chroma_client():
    import chromadb

    CHROMA_DIR.mkdir(parents=True, exist_ok=True)
    return chromadb.PersistentClient(path=str(CHROMA_DIR))


def index_to_vectorstore(chunks: list[dict], reset: bool = True):
    """Upsert chunks into the persistent cosine Chroma collection."""
    if not chunks:
        raise ValueError("Cannot index an empty chunk list")
    if "embedding" not in chunks[0]:
        chunks = embed_chunks(chunks)

    client = get_chroma_client()
    if reset:
        try:
            client.delete_collection(COLLECTION_NAME)
        except Exception:
            pass
    collection = client.get_or_create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine", "embedding_model": EMBEDDING_MODEL},
    )
    identifiers = []
    for chunk in chunks:
        meta = chunk.get("metadata", {})
        raw_id = f"{meta.get('source', 'document')}:{meta.get('chunk_index', 0)}:{chunk['content']}"
        identifiers.append(hashlib.sha1(raw_id.encode("utf-8")).hexdigest())
    collection.upsert(
        ids=identifiers,
        documents=[chunk["content"] for chunk in chunks],
        embeddings=[chunk["embedding"] for chunk in chunks],
        metadatas=[chunk.get("metadata", {}) for chunk in chunks],
    )
    return collection


def get_collection(auto_build: bool = True):
    """Return the collection, building it from standardized data when necessary."""
    client = get_chroma_client()
    try:
        collection = client.get_collection(COLLECTION_NAME)
        if collection.count() > 0:
            return collection
    except Exception:
        collection = None
    if not auto_build:
        return collection
    documents = load_documents()
    chunks = chunk_documents(documents)
    if not chunks:
        return None
    return index_to_vectorstore(embed_chunks(chunks), reset=True)


def run_pipeline():
    documents = load_documents()
    chunks = chunk_documents(documents)
    embedded = embed_chunks(chunks)
    collection = index_to_vectorstore(embedded, reset=True)
    print(
        f"Indexed {collection.count()} chunks from {len(documents)} documents "
        f"with {EMBEDDING_MODEL} into {CHROMA_DIR}"
    )


if __name__ == "__main__":
    run_pipeline()
