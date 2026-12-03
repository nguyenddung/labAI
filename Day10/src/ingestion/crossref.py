from __future__ import annotations

import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import requests

from core.config import Settings
from core.utils import load_json, normalize_text, save_json


@dataclass(frozen=True)
class PaperRecord:
    paper_id: str
    title: str
    summary: str
    authors: list[str]
    categories: list[str]
    primary_category: str
    published: str
    updated: str
    abs_url: str
    pdf_url: str
    comment: str


def _extract_date(item: dict[str, Any], field: str) -> str:
    date_parts = (item.get(field) or {}).get("date-parts") or []
    if not date_parts or not date_parts[0]:
        return ""
    parts = date_parts[0]
    if not parts or parts[0] is None:
        return ""
    try:
        year = int(parts[0])
    except (TypeError, ValueError):
        return ""
    month = 1
    day = 1
    if len(parts) > 1 and parts[1] is not None:
        try:
            month = int(parts[1])
        except (TypeError, ValueError):
            month = 1
    if len(parts) > 2 and parts[2] is not None:
        try:
            day = int(parts[2])
        except (TypeError, ValueError):
            day = 1
    return f"{year:04d}-{month:02d}-{day:02d}"


def _extract_authors(item: dict[str, Any]) -> list[str]:
    authors: list[str] = []
    for author in item.get("author") or []:
        name = normalize_text(f"{author.get('given', '')} {author.get('family', '')}")
        if name:
            authors.append(name)
    return authors


def _extract_urls(item: dict[str, Any], doi: str) -> tuple[str, str]:
    abs_url = normalize_text(item.get("URL")) or (f"https://doi.org/{doi}" if doi else "")
    pdf_url = ""
    for link in item.get("link") or []:
        url = normalize_text(link.get("URL"))
        content_type = normalize_text(link.get("content-type")).lower()
        if url and ("pdf" in content_type or url.lower().endswith(".pdf")):
            pdf_url = url
            break
    return abs_url, pdf_url


def parse_crossref_payload(payload: dict) -> list[PaperRecord]:
    records: list[PaperRecord] = []
    for item in payload.get("message", {}).get("items", []):
        doi = normalize_text(item.get("DOI")).lower()
        title_values = item.get("title") or []
        title = normalize_text(title_values[0] if title_values else "")
        if not doi or not title:
            continue

        summary = normalize_text(item.get("abstract"))
        authors = _extract_authors(item)
        categories = [normalize_text(value) for value in item.get("subject") or []]
        categories = [value for value in categories if value]
        published = (
            _extract_date(item, "published-print")
            or _extract_date(item, "published-online")
            or _extract_date(item, "published")
            or _extract_date(item, "issued")
        )
        updated = _extract_date(item, "indexed") or _extract_date(item, "deposited") or published
        abs_url, pdf_url = _extract_urls(item, doi)
        records.append(
            PaperRecord(
                paper_id=doi,
                title=title,
                summary=summary,
                authors=authors,
                categories=categories,
                primary_category=categories[0] if categories else "",
                published=published,
                updated=updated,
                abs_url=abs_url,
                pdf_url=pdf_url,
                comment=normalize_text(item.get("publisher")),
            )
        )
    return records


def fetch_source_records(settings: Settings) -> list[PaperRecord]:
    settings.prepare()
    params: dict[str, Any] = {
        "query": settings.source_query,
        "rows": settings.max_results,
        "mailto": settings.crossref_mailto,
    }
    if settings.source_filter:
        params["filter"] = settings.source_filter

    headers = {
        "User-Agent": f"DataObservabilityLab/1.0 (mailto:{settings.crossref_mailto})"
    }

    response: requests.Response | None = None
    for attempt in range(5):
        response = requests.get(settings.source_url, params=params, headers=headers, timeout=60)
        if response.status_code == 200:
            break
        if response.status_code in {429, 500, 502, 503, 504}:
            time.sleep(2**attempt)
            continue
        response.raise_for_status()

    if response is None:
        raise RuntimeError("Crossref request was not executed")
    response.raise_for_status()

    payload = response.json()
    save_json(payload, settings.paths.raw_api_response)
    records = parse_crossref_payload(payload)
    save_json([asdict(record) for record in records], settings.paths.raw_records_json)
    return records


def load_raw_records(path: Path, raw_api_response_path: Path | None = None) -> list[PaperRecord]:
    if path.exists():
        return [PaperRecord(**item) for item in load_json(path)]

    if raw_api_response_path is not None and raw_api_response_path.exists():
        payload = load_json(raw_api_response_path)
        records = parse_crossref_payload(payload)
        save_json([asdict(record) for record in records], path)
        return records

    raise FileNotFoundError(f"Raw records file not found: {path}")
