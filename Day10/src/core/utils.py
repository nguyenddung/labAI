from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any


def normalize_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, (list, tuple)):
        value = " ".join(str(item) for item in value if item is not None)
    text = re.sub(r"<[^>]+>", " ", str(value))
    return re.sub(r"\s+", " ", text).strip()


def save_json(data: Any, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2, default=str)


def load_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as file:
        return json.load(file)

def read_json(path):
    """Compatibility alias for modules using read_json()."""
    return load_json(path)


def write_json(path, data) -> None:
    """Compatibility alias for modules using write_json(path, data)."""
    save_json(data, path)

import re
import unicodedata


def normalize_whitespace(value: object) -> str:
    """Chuẩn hóa khoảng trắng trong chuỗi."""
    if value is None:
        return ""

    return " ".join(str(value).split())


def first_sentence(value: object) -> str:
    """Lấy câu đầu tiên từ một đoạn văn."""
    text = normalize_whitespace(value)

    if not text:
        return ""

    match = re.search(r"^(.+?[.!?])(?:\s|$)", text)

    if match:
        return match.group(1).strip()

    return text


def safe_slug(value: object) -> str:
    """
    Tạo tên an toàn để dùng làm Chroma collection name
    hoặc tên artifact.
    """
    text = normalize_whitespace(value).lower()

    text = unicodedata.normalize("NFKD", text)
    text = text.encode("ascii", "ignore").decode("ascii")

    text = re.sub(r"[^a-z0-9_-]+", "-", text)
    text = re.sub(r"-{2,}", "-", text)
    text = text.strip("-_")

    if not text:
        text = "default-collection"

    # Chroma collection name nên có ít nhất 3 ký tự.
    if len(text) < 3:
        text = f"{text}-collection"

    return text[:128]