"""Task 3 - normalize legal PDFs and crawled JSON articles to Markdown."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from .task1_collect_legal_docs import LEGAL_DOCUMENTS

LANDING_DIR = Path(__file__).parent.parent / "data" / "landing"
OUTPUT_DIR = Path(__file__).parent.parent / "data" / "standardized"


def _legal_role(filename: str) -> str:
    return "both" if "returns-refund-policy" in filename else "buyer"


LEGAL_METADATA = {document["filename"]: document for document in LEGAL_DOCUMENTS}


def convert_legal_docs() -> list[Path]:
    """Convert every supported legal document and preserve retrieval metadata."""
    from markitdown import MarkItDown

    legal_dir = LANDING_DIR / "legal"
    output_dir = OUTPUT_DIR / "legal"
    output_dir.mkdir(parents=True, exist_ok=True)
    converter = MarkItDown()
    outputs: list[Path] = []

    for filepath in sorted(legal_dir.iterdir()):
        if filepath.suffix.lower() not in {".pdf", ".docx", ".doc"}:
            continue
        result = converter.convert(str(filepath))
        body = (result.text_content or "").strip()
        if not body:
            raise ValueError(f"No text extracted from {filepath}")
        source_metadata = LEGAL_METADATA.get(filepath.name, {})
        header = (
            "---\n"
            f"source: {filepath.name}\n"
            "type: legal\n"
            f"title: {source_metadata.get('title', filepath.stem)}\n"
            f"source_url: {source_metadata.get('source_url', 'N/A')}\n"
            f"customer_role: {source_metadata.get('customer_role', _legal_role(filepath.name))}\n"
            f"retrieved_at: {date.today().isoformat()}\n"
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
        body = str(data.get("content_markdown", "")).strip()
        if not body:
            raise ValueError(f"Missing content_markdown in {filepath}")
        title = str(data.get("title", filepath.stem)).replace("\n", " ")
        source_url = str(data.get("url", "N/A"))
        role = str(data.get("customer_role", "both"))
        header = (
            "---\n"
            f"source: {title}\n"
            f"source_file: {filepath.name}\n"
            "type: news\n"
            f"title: {title}\n"
            f"doc_id: {data.get('doc_id', filepath.stem)}\n"
            f"topic: {data.get('topic', 'ecommerce_support')}\n"
            f"platform: {data.get('platform', 'shopee_vietnam')}\n"
            f"language: {data.get('language', 'vi')}\n"
            f"aliases: {data.get('aliases', '')}\n"
            f"source_url: {source_url}\n"
            f"customer_role: {role}\n"
            f"date_crawled: {data.get('date_crawled', 'N/A')}\n"
            f"verified_at: {data.get('verified_at', 'N/A')}\n"
            f"word_count: {data.get('word_count', len(body.split()))}\n"
            f"content_sha256: {data.get('content_sha256', 'N/A')}\n"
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
