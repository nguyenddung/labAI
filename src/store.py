from __future__ import annotations

from typing import Any, Callable

from .chunking import _dot
from .embeddings import _mock_embed
from .models import Document


class EmbeddingStore:
    """
    A vector store for text chunks.

    Tries to use ChromaDB if available; falls back to an in-memory store.
    The embedding_fn parameter allows injection of mock embeddings for tests.
    """

    def __init__(
        self,
        collection_name: str = "documents",
        embedding_fn: Callable[[str], list[float]] | None = None,
    ) -> None:
        self._embedding_fn = embedding_fn or _mock_embed
        self._collection_name = collection_name
        self._use_chroma = False
        self._store: list[dict[str, Any]] = []
        self._collection = None
        self._client = None
        self._next_index = 0

        try:
            import chromadb

            self._client = chromadb.Client()
            try:
                # ``configuration`` is the current Chroma API for choosing a
                # distance metric.  Passing our own embeddings avoids invoking
                # Chroma's default embedding model.
                self._collection = self._client.get_or_create_collection(
                    name=collection_name,
                    configuration={"hnsw": {"space": "cosine"}},
                    embedding_function=None,
                )
            except TypeError:
                # Chroma versions predating the configuration API used a
                # collection metadata key for the same setting.
                self._collection = self._client.get_or_create_collection(
                    name=collection_name,
                    metadata={"hnsw:space": "cosine"},
                )
            self._next_index = int(self._collection.count())
            self._use_chroma = True
        except Exception:
            self._use_chroma = False
            self._collection = None
            self._client = None

    def _make_record(self, doc: Document) -> dict[str, Any]:
        metadata = dict(doc.metadata or {})
        metadata.setdefault("doc_id", doc.id)

        record = {
            "id": f"{doc.id}::{self._next_index}",
            "content": doc.content,
            "embedding": [float(value) for value in self._embedding_fn(doc.content)],
            "metadata": metadata,
        }
        self._next_index += 1
        return record

    def _search_records(self, query: str, records: list[dict[str, Any]], top_k: int) -> list[dict[str, Any]]:
        if top_k <= 0 or not records:
            return []

        query_embedding = [float(value) for value in self._embedding_fn(query)]
        return self._rank_records(query_embedding, records, top_k)

    @staticmethod
    def _rank_records(
        query_embedding: list[float],
        records: list[dict[str, Any]],
        top_k: int,
    ) -> list[dict[str, Any]]:
        ranked = [
            {
                "id": record["id"],
                "content": record["content"],
                "score": float(_dot(query_embedding, record["embedding"])),
                "metadata": dict(record["metadata"]),
            }
            for record in records
        ]
        ranked.sort(key=lambda result: result["score"], reverse=True)
        return ranked[:top_k]

    @staticmethod
    def _chroma_filter(metadata_filter: dict) -> dict:
        """Translate the lab's all-fields-must-match filter to Chroma's DSL."""
        if len(metadata_filter) <= 1:
            return dict(metadata_filter)
        return {"$and": [{key: value} for key, value in metadata_filter.items()]}

    @staticmethod
    def _first_query_batch(values: Any) -> list:
        """Return the first query batch from Chroma's column-major response."""
        if not values:
            return []
        first = values[0]
        return list(first) if isinstance(first, (list, tuple)) else list(values)

    def _format_chroma_results(self, raw_results: Any, top_k: int) -> list[dict[str, Any]]:
        ids = self._first_query_batch(raw_results.get("ids"))
        documents = self._first_query_batch(raw_results.get("documents"))
        metadatas = self._first_query_batch(raw_results.get("metadatas"))
        distances = self._first_query_batch(raw_results.get("distances"))

        results: list[dict[str, Any]] = []
        for index, content in enumerate(documents):
            distance = distances[index] if index < len(distances) else None
            results.append(
                {
                    "id": ids[index] if index < len(ids) else "",
                    "content": content,
                    "score": 1.0 - float(distance) if distance is not None else 0.0,
                    "metadata": dict(metadatas[index] or {}) if index < len(metadatas) else {},
                }
            )
        results.sort(key=lambda result: result["score"], reverse=True)
        return results[:top_k]

    def _search_chroma(
        self,
        query: str,
        top_k: int,
        metadata_filter: dict | None = None,
    ) -> list[dict[str, Any]]:
        if self._collection is None or top_k <= 0 or self.get_collection_size() == 0:
            return []

        query_embedding = [float(value) for value in self._embedding_fn(query)]
        query_args: dict[str, Any] = {
            "query_embeddings": [query_embedding],
            "n_results": min(top_k, self.get_collection_size()),
            "include": ["documents", "metadatas", "distances"],
        }
        if metadata_filter:
            query_args["where"] = self._chroma_filter(metadata_filter)
        return self._format_chroma_results(self._collection.query(**query_args), top_k)

    def _fall_back_to_memory(self) -> None:
        self._use_chroma = False
        self._collection = None
        self._client = None

    def add_documents(self, docs: list[Document]) -> None:
        """
        Embed each document's content and store it.

        For ChromaDB: use collection.add(ids=[...], documents=[...], embeddings=[...])
        For in-memory: append dicts to self._store
        """
        if not docs:
            return

        records = [self._make_record(doc) for doc in docs]
        if self._use_chroma and self._collection is not None:
            try:
                self._collection.add(
                    ids=[record["id"] for record in records],
                    documents=[record["content"] for record in records],
                    embeddings=[record["embedding"] for record in records],
                    metadatas=[record["metadata"] for record in records],
                )
            except Exception:
                # The in-memory mirror keeps the required lab functionality
                # available if an optional Chroma installation is incompatible
                # with a document's metadata or runtime environment.
                self._fall_back_to_memory()

        self._store.extend(records)

    def search(self, query: str, top_k: int = 5) -> list[dict[str, Any]]:
        """
        Find the top_k most similar documents to query.

        For in-memory: compute dot product of query embedding vs all stored embeddings.
        """
        if top_k <= 0 or not self._store:
            return []

        if self._use_chroma:
            try:
                return self._search_chroma(query, top_k)
            except Exception:
                self._fall_back_to_memory()
        return self._search_records(query, self._store, top_k)

    def get_collection_size(self) -> int:
        """Return the total number of stored chunks."""
        # The mirror is authoritative for this wrapper and remains available if
        # Chroma fails after one or more successful writes.
        return len(self._store)

    def search_with_filter(self, query: str, top_k: int = 3, metadata_filter: dict = None) -> list[dict]:
        """
        Search with optional metadata pre-filtering.

        First filter stored chunks by metadata_filter, then run similarity search.
        """
        if not metadata_filter:
            return self.search(query, top_k=top_k)
        if top_k <= 0 or not self._store:
            return []

        if self._use_chroma:
            try:
                return self._search_chroma(query, top_k, metadata_filter=metadata_filter)
            except Exception:
                self._fall_back_to_memory()

        filtered_records = [
            record
            for record in self._store
            if all(record["metadata"].get(key) == value for key, value in metadata_filter.items())
        ]
        return self._search_records(query, filtered_records, top_k)

    def delete_document(self, doc_id: str) -> bool:
        """
        Remove all chunks belonging to a document.

        Returns True if any chunks were removed, False otherwise.
        """
        matching_ids = [
            record["id"]
            for record in self._store
            if record["metadata"].get("doc_id") == doc_id
        ]
        if not matching_ids:
            return False

        if self._use_chroma and self._collection is not None:
            try:
                self._collection.delete(ids=matching_ids)
            except Exception:
                self._fall_back_to_memory()

        ids_to_delete = set(matching_ids)
        self._store = [record for record in self._store if record["id"] not in ids_to_delete]
        return True
