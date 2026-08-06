from __future__ import annotations

from datetime import datetime, timezone

import pandas as pd

from core.utils import normalize_text
from ingestion.crossref import PaperRecord


def build_clean_dataframe(records: list[PaperRecord], run_date: datetime) -> pd.DataFrame:
    rows: list[dict] = []
    run_ts = pd.Timestamp(run_date)
    if run_ts.tzinfo is None:
        run_ts = run_ts.tz_localize(timezone.utc)

    for record in records:
        title = normalize_text(record.title)
        summary = normalize_text(record.summary)
        authors = [normalize_text(value) for value in record.authors if normalize_text(value)]
        categories = [normalize_text(value) for value in record.categories if normalize_text(value)]
        published = pd.to_datetime(record.published, errors="coerce", utc=True)
        updated = pd.to_datetime(record.updated, errors="coerce", utc=True)
        age_days = (run_ts - published).days if pd.notna(published) else None
        authors_joined = ", ".join(authors)
        categories_joined = ", ".join(categories)
        text_for_embedding = normalize_text(
            f"Title: {title}. Abstract: {summary}. Authors: {authors_joined}. Categories: {categories_joined}."
        )
        rows.append(
            {
                "paper_id": normalize_text(record.paper_id).lower(),
                "title": title,
                "summary": summary,
                "authors": authors,
                "categories": categories,
                "primary_category": normalize_text(record.primary_category),
                "published": published,
                "updated": updated,
                "age_days": age_days,
                "abs_url": normalize_text(record.abs_url),
                "pdf_url": normalize_text(record.pdf_url),
                "comment": normalize_text(record.comment),
                "authors_joined": authors_joined,
                "categories_joined": categories_joined,
                "summary_chars": len(summary),
                "text_for_embedding": text_for_embedding,
            }
        )

    df = pd.DataFrame(rows)
    if df.empty:
        return df
    df = df[df["paper_id"].ne("") & df["title"].ne("")]
    df = df.drop_duplicates(subset=["paper_id"], keep="last")
    df = df[df["text_for_embedding"].str.len().ge(20)]
    return df.sort_values(["published", "paper_id"], ascending=[False, True], na_position="last").reset_index(drop=True)
