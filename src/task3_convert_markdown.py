"""Task 3 - normalize legal PDFs and crawled JSON articles to Markdown."""

from __future__ import annotations

import hashlib
import json
from datetime import date
from pathlib import Path

from .config import PROJECT_DIR, env_path
from .task1_collect_legal_docs import LEGAL_DOCUMENTS

LANDING_DIR = env_path("LANDING_DIR", PROJECT_DIR / "data" / "landing")
OUTPUT_DIR = env_path("STANDARDIZED_DIR", PROJECT_DIR / "data" / "standardized")


def _legal_role(filename: str) -> str:
    return "both" if "returns-refund-policy" in filename else "buyer"


LEGAL_TOPIC_BY_TYPE = {
    "return_refund_policy": "returns_refunds",
    "payment_methods": "payments",
    "privacy_policy": "privacy",
}


def _load_legal_metadata(legal_dir: Path) -> dict[str, dict]:
    """Merge built-in snapshot metadata with crawled PDF JSON sidecars."""
    metadata = {document["filename"]: dict(document) for document in LEGAL_DOCUMENTS}
    aggregate = legal_dir / "documents_metadata.json"
    if aggregate.exists():
        payload = json.loads(aggregate.read_text(encoding="utf-8"))
        if isinstance(payload, list):
            for item in payload:
                if isinstance(item, dict) and item.get("file_name"):
                    metadata[str(item["file_name"])] = item
    for sidecar in sorted(legal_dir.glob("*.metadata.json")):
        item = json.loads(sidecar.read_text(encoding="utf-8"))
        if isinstance(item, dict) and item.get("file_name"):
            metadata[str(item["file_name"])] = item
    return metadata


def _legal_topic(filename: str, metadata: dict) -> str:
    document_type = str(metadata.get("document_type", ""))
    if document_type in LEGAL_TOPIC_BY_TYPE:
        return LEGAL_TOPIC_BY_TYPE[document_type]
    if "shipping" in filename:
        return "returns_shipping"
    if "return" in filename or "refund" in filename:
        return "returns_refunds"
    return "ecommerce_policy"


def convert_legal_docs() -> list[Path]:
    """Convert every supported legal document and preserve retrieval metadata."""
    from markitdown import MarkItDown

    legal_dir = LANDING_DIR / "legal"
    output_dir = OUTPUT_DIR / "legal"
    output_dir.mkdir(parents=True, exist_ok=True)
    converter = MarkItDown()
    legal_metadata = _load_legal_metadata(legal_dir)
    outputs: list[Path] = []

    for filepath in sorted(legal_dir.iterdir()):
        if filepath.suffix.lower() not in {".pdf", ".docx", ".doc"}:
            continue
        result = converter.convert(str(filepath))
        body = (result.text_content or "").strip()
        if not body:
            raise ValueError(f"No text extracted from {filepath}")
        source_metadata = legal_metadata.get(filepath.name, {})
        title = str(source_metadata.get("title", filepath.stem)).replace("\n", " ")
        topic = _legal_topic(filepath.name, source_metadata)
        retrieved_at = str(
            source_metadata.get("collected_at") or date.today().isoformat()
        )
        header = (
            "---\n"
            f"source: {filepath.name}\n"
            f"source_file: {filepath.name}\n"
            "type: legal\n"
            f"title: {title}\n"
            f"doc_id: {filepath.stem}\n"
            f"topic: {topic}\n"
            f"platform: {source_metadata.get('platform', 'shopee_vietnam')}\n"
            f"language: {source_metadata.get('language', 'vi')}\n"
            f"source_url: {source_metadata.get('source_url', 'N/A')}\n"
            f"customer_role: {source_metadata.get('customer_role', _legal_role(filepath.name))}\n"
            f"retrieved_at: {retrieved_at}\n"
            "---\n\n"
        )
        output_path = output_dir / f"{filepath.stem}.md"
        output_path.write_text(header + body + "\n", encoding="utf-8")
        outputs.append(output_path)
        print(f"Saved: {output_path}")
    return outputs


def convert_news_articles() -> list[Path]:
    """Convert normalized news JSON files to attributed Markdown documents."""
    news_dir = LANDING_DIR / "news"
    output_dir = OUTPUT_DIR / "news"
    output_dir.mkdir(parents=True, exist_ok=True)
    outputs: list[Path] = []

    for filepath in sorted(news_dir.glob("*.json")):
        data = json.loads(filepath.read_text(encoding="utf-8"))
        nested_metadata = data.get("metadata", {})
        if not isinstance(nested_metadata, dict):
            nested_metadata = {}
        body = str(data.get("content_markdown") or data.get("content") or "").strip()
        if not body:
            raise ValueError(f"Missing content/content_markdown in {filepath}")
        from .task2_crawl_news import _clean_markdown

        body = _clean_markdown(body)
        title = str(data.get("title", filepath.stem)).replace("\n", " ")
        source_url = str(data.get("url") or data.get("final_url") or "N/A")
        role = str(
            data.get("customer_role") or nested_metadata.get("customer_role") or "both"
        )
        raw_topic = str(data.get("topic") or nested_metadata.get("topic") or "ecommerce_support")
        topic = "payments" if any(
            marker in raw_topic for marker in ("payment", "cash_on_delivery")
        ) else raw_topic
        date_crawled = str(data.get("date_crawled", "N/A"))
        content_hash = str(
            data.get("content_sha256")
            or hashlib.sha256(body.encode("utf-8")).hexdigest()
        )
        aliases = str(data.get("aliases") or nested_metadata.get("aliases") or title)
        header = (
            "---\n"
            f"source: {title}\n"
            f"source_file: {filepath.name}\n"
            "type: news\n"
            f"title: {title}\n"
            f"doc_id: {data.get('doc_id', filepath.stem)}\n"
            f"topic: {topic}\n"
            f"subtopic: {raw_topic}\n"
            f"platform: {data.get('platform') or nested_metadata.get('platform', 'shopee_vietnam')}\n"
            f"language: {data.get('language') or nested_metadata.get('language', 'vi')}\n"
            f"aliases: {aliases}\n"
            f"source_url: {source_url}\n"
            f"customer_role: {role}\n"
            f"date_crawled: {date_crawled}\n"
            f"verified_at: {data.get('verified_at', 'N/A')}\n"
            f"collection_mode: {data.get('collection_mode', 'crawled_snapshot')}\n"
            f"word_count: {len(body.split())}\n"
            f"content_sha256: {content_hash}\n"
            "---\n\n"
        )
        output_path = output_dir / f"{filepath.stem}.md"
        output_path.write_text(header + body + "\n", encoding="utf-8")
        outputs.append(output_path)
        print(f"Saved: {output_path}")
    return outputs


def convert_all() -> list[Path]:
    """Convert all landing files and return their output paths."""
    outputs = convert_legal_docs() + convert_news_articles()
    print(f"Converted {len(outputs)} files to {OUTPUT_DIR}")
    return outputs


if __name__ == "__main__":
    convert_all()
