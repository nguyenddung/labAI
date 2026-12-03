"""Task 8 - PageIndex retrieval with a local vectorless structural fallback."""

from __future__ import annotations

import json
import os
import re
import time
from pathlib import Path

from .config import PROJECT_DIR, env_float, env_path

PAGEINDEX_API_KEY = os.getenv("PAGEINDEX_API_KEY", "")
STANDARDIZED_DIR = env_path("STANDARDIZED_DIR", PROJECT_DIR / "data" / "standardized")
LEGAL_PDF_DIR = env_path("LEGAL_PDF_DIR", PROJECT_DIR / "data" / "landing" / "legal")
MANIFEST_PATH = PROJECT_DIR / "pageindex_doc_ids.json"


def upload_documents() -> list[dict]:
    """Upload the Task 1 PDFs and persist their PageIndex document IDs."""
    if not PAGEINDEX_API_KEY:
        raise ValueError("PAGEINDEX_API_KEY is not configured")
    from pageindex.client import PageIndexClient

    client = PageIndexClient(api_key=PAGEINDEX_API_KEY)
    uploaded: list[dict] = []
    for pdf_path in sorted(LEGAL_PDF_DIR.glob("*.pdf")):
        response = client.submit_document(str(pdf_path))
        doc_id = response.get("doc_id") or response.get("id")
        if not doc_id:
            raise RuntimeError(f"PageIndex did not return doc_id for {pdf_path.name}")
        uploaded.append({"doc_id": doc_id, "source": pdf_path.name})
        print(f"Uploaded: {pdf_path.name} -> {doc_id}")
    MANIFEST_PATH.write_text(
        json.dumps(uploaded, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return uploaded


def _parse_relevant_contents(payload: dict, source: str) -> list[dict]:
    results: list[dict] = []
    for node in payload.get("retrieved_nodes", []) or []:
        groups = node.get("relevant_contents", []) or []
        for group in groups:
            entries = group if isinstance(group, list) else [group]
            for entry in entries:
                if not isinstance(entry, dict):
                    continue
                content = str(entry.get("relevant_content", "")).strip()
                if content:
                    results.append(
                        {
                            "content": content,
                            "score": 1.0 / (len(results) + 1),
                            "metadata": {
                                "source": source,
                                "type": "legal",
                                "section": entry.get("section_title", ""),
                            },
                            "source": "pageindex",
                        }
                    )
    return results


def _remote_pageindex_search(query: str, top_k: int) -> list[dict]:
    if not PAGEINDEX_API_KEY or not MANIFEST_PATH.exists():
        return []
    from pageindex.client import PageIndexClient

    documents = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    client = PageIndexClient(api_key=PAGEINDEX_API_KEY)
    output: list[dict] = []
    deadline_seconds = env_float("PAGEINDEX_POLL_TIMEOUT", 30.0, minimum=1.0)
    for document in documents:
        if len(output) >= top_k:
            break
        response = client.submit_query(document["doc_id"], query, thinking=False)
        retrieval_id = response.get("retrieval_id") or response.get("id")
        if not retrieval_id:
            continue
        started = time.monotonic()
        while time.monotonic() - started < deadline_seconds:
            retrieval = client.get_retrieval(retrieval_id)
            status = str(retrieval.get("status", "")).lower()
            if status in {"completed", "success", "succeeded"} or retrieval.get(
                "retrieved_nodes"
            ):
                output.extend(
                    _parse_relevant_contents(retrieval, document.get("source", "PageIndex"))
                )
                break
            if status in {"failed", "error"}:
                break
            time.sleep(1)
    return output[:top_k]


def _markdown_sections() -> list[dict]:
    from .task4_chunking_indexing import (
        _parse_front_matter,
        _standardized_markdown_files,
    )

    sections: list[dict] = []
    for md_file in _standardized_markdown_files():
        raw_text = md_file.read_text(encoding="utf-8-sig")
        front_matter, text = _parse_front_matter(raw_text)
        matches = list(re.finditer(r"(?m)^#{1,3}\s+.+$", text))
        if not matches:
            matches = [re.match(r"", text)] if text.strip() else []
        for index, match in enumerate(matches):
            start = match.start()
            end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
            content = text[start:end].strip()
            if not content:
                continue
            heading = match.group(0).lstrip("# ").strip() if match.group(0) else md_file.stem
            sections.append(
                {
                    "content": content,
                    "metadata": {
                        **front_matter,
                        "source": front_matter.get("source", md_file.name),
                        "type": front_matter.get(
                            "type", "legal" if "legal" in md_file.parts else "news"
                        ),
                        "section": heading,
                        "vectorless_backend": "local_markdown_structure",
                    },
                }
            )
    return sections


def _local_structural_search(query: str, top_k: int) -> list[dict]:
    """Rank Markdown sections lexically without embeddings or a vector store."""
    from .task6_lexical_search import tokenize

    query_tokens = set(tokenize(query))
    ranked: list[tuple[float, dict]] = []
    for section in _markdown_sections():
        content_tokens = tokenize(section["content"])
        if not content_tokens:
            continue
        content_set = set(content_tokens)
        overlap = len(query_tokens & content_set)
        if overlap == 0:
            continue
        heading_tokens = set(tokenize(section["metadata"]["section"]))
        heading_overlap = len(query_tokens & heading_tokens)
        score = (overlap + 1.5 * heading_overlap) / max(1, len(query_tokens))
        ranked.append((score, section))
    ranked.sort(key=lambda pair: pair[0], reverse=True)
    return [
        {
            **section,
            "score": round(score, 6),
            "source": "pageindex",
        }
        for score, section in ranked[:top_k]
    ]


def pageindex_search(query: str, top_k: int = 5) -> list[dict]:
    """Use PageIndex when configured, otherwise search Markdown structure locally."""
    if not str(query).strip() or top_k <= 0:
        return []
    try:
        remote = _remote_pageindex_search(query, top_k)
        if remote:
            return remote
    except Exception:
        pass
    return _local_structural_search(query, top_k)


if __name__ == "__main__":
    if PAGEINDEX_API_KEY:
        print("PageIndex API configured; run upload_documents() once before remote search.")
    else:
        print("PAGEINDEX_API_KEY is absent; using local structural fallback.")
    for result in pageindex_search("danh sách sản phẩm cấm đăng bán", top_k=3):
        print(f"[{result['score']:.3f}] {result['content'][:100]}...")
