"""Task 4 - load, chunk, embed, and index the standardized corpus."""

from __future__ import annotations

import hashlib
import os
import re
from functools import lru_cache
from pathlib import Path
from typing import Iterable

from .config import PROJECT_DIR, env_bool, env_int, env_path

STANDARDIZED_DIR = env_path("STANDARDIZED_DIR", PROJECT_DIR / "data" / "standardized")
CHROMA_DIR = env_path("CHROMA_DIR", PROJECT_DIR / "chroma_db")

# Recursive character splitting keeps Markdown paragraphs/headings intact before
# falling back to sentence/word boundaries. 500 characters fits focused policy
# clauses; a 50-character overlap keeps conditions around a boundary together.
CHUNK_SIZE = env_int("CHUNK_SIZE", 500, minimum=100)
CHUNK_OVERLAP = env_int("CHUNK_OVERLAP", 50, minimum=0)
if CHUNK_OVERLAP >= CHUNK_SIZE:
    raise ValueError("CHUNK_OVERLAP must be smaller than CHUNK_SIZE")
CHUNKING_METHOD = "recursive"

# This 384-dimensional model is multilingual, small enough for a classroom CPU,
# and was already validated on the Vietnamese Day 07 corpus. A deterministic
# character-ngram embedding is available when model weights are not cached.
EMBEDDING_MODEL = os.getenv(
    "EMBEDDING_MODEL",
    "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
)
EMBEDDING_DIM = env_int("EMBEDDING_DIM", 384, minimum=32)
EMBEDDING_BATCH_SIZE = env_int("EMBEDDING_BATCH_SIZE", 16, minimum=1)
VECTOR_STORE = "chromadb"
COLLECTION_NAME = os.getenv("CHROMA_COLLECTION", "ecommerce_support_docs").strip()
if not COLLECTION_NAME:
    raise ValueError("CHROMA_COLLECTION cannot be empty")


def _standardized_markdown_files() -> list[Path]:
    """Return retrievable documents, excluding JSON metadata sidecars."""
    if not STANDARDIZED_DIR.exists():
        return []
    return [
        path
        for path in sorted(STANDARDIZED_DIR.rglob("*.md"))
        if path.name != "documents_metadata.md" and not path.name.endswith(".metadata.md")
    ]


def corpus_fingerprint() -> str:
    """Hash paths and bytes so a changed corpus automatically invalidates Chroma."""
    digest = hashlib.sha256()
    for path in _standardized_markdown_files():
        digest.update(str(path.relative_to(STANDARDIZED_DIR)).replace("\\", "/").encode())
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()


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
    for md_file in _standardized_markdown_files():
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

    allow_downloads = env_bool("RAG_ALLOW_MODEL_DOWNLOADS", False)
    return SentenceTransformer(
        EMBEDDING_MODEL,
        local_files_only=not allow_downloads,
    )


@lru_cache(maxsize=1)
def get_embedding_backend() -> str:
    """Resolve and freeze the embedding space used by indexing and querying."""
    try:
        get_embedding_model()
        return f"sentence_transformers:{EMBEDDING_MODEL}"
    except Exception:
        return f"hashing_char_ngram:{EMBEDDING_DIM}"


def encode_texts(texts: Iterable[str]) -> list[list[float]]:
    """Encode texts to unit vectors, with a deterministic offline fallback."""
    values = [str(text) for text in texts]
    if not values:
        return []
    if get_embedding_backend().startswith("sentence_transformers:"):
        model = get_embedding_model()
        embeddings = model.encode(
            values,
            batch_size=EMBEDDING_BATCH_SIZE,
            show_progress_bar=False,
            normalize_embeddings=True,
        )
        return embeddings.tolist()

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


def _index_metadata() -> dict:
    signature_payload = "|".join(
        (
            get_embedding_backend(),
            str(CHUNK_SIZE),
            str(CHUNK_OVERLAP),
            CHUNKING_METHOD,
            corpus_fingerprint(),
        )
    )
    return {
        "hnsw:space": "cosine",
        "embedding_model": EMBEDDING_MODEL,
        "embedding_backend": get_embedding_backend(),
        "chunk_size": CHUNK_SIZE,
        "chunk_overlap": CHUNK_OVERLAP,
        "chunking_method": CHUNKING_METHOD,
        "corpus_fingerprint": corpus_fingerprint(),
        "index_signature": hashlib.sha256(signature_payload.encode()).hexdigest(),
    }


def _collection_matches_config(collection) -> bool:
    actual = collection.metadata or {}
    expected = _index_metadata()
    return all(str(actual.get(key)) == str(value) for key, value in expected.items())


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
        metadata=_index_metadata(),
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
        if collection.count() > 0 and _collection_matches_config(collection):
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
        f"with {get_embedding_backend()} into {CHROMA_DIR}"
    )


if __name__ == "__main__":
    run_pipeline()
