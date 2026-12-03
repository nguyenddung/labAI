from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from core.utils import normalize_text, save_json


def _sample_indexes(rng: np.random.Generator, index: pd.Index, fraction: float) -> list:
    count = min(len(index), max(0, int(round(len(index) * fraction))))
    if count == 0:
        return []
    return list(rng.choice(index.to_numpy(), size=count, replace=False))


def _rebuild_embedding_text(df: pd.DataFrame) -> pd.Series:
    return df.apply(
        lambda row: normalize_text(
            f"Title: {row.get('title', '')}. Abstract: {row.get('summary', '')}. "
            f"Authors: {row.get('authors_joined', '')}. Categories: {row.get('categories_joined', '')}."
        ),
        axis=1,
    )


def corrupt_clean_dataframe(df: pd.DataFrame, output_log_path) -> pd.DataFrame:
    seed = 42
    rng = np.random.default_rng(seed)
    corrupted = df.copy(deep=True)
    log: list[dict] = []

    latest = corrupted.sort_values("published", ascending=False).head(max(1, len(corrupted) // 20)).index
    if len(latest):
        removed_ids = corrupted.loc[latest, "paper_id"].tolist()
        corrupted = corrupted.drop(index=latest)
        log.append({"type": "drop_latest", "count": len(removed_ids), "paper_ids": removed_ids})

    blank_idx = _sample_indexes(rng, corrupted.index, 0.10)
    corrupted.loc[blank_idx, "summary"] = ""
    log.append({"type": "blank_summary", "count": len(blank_idx), "paper_ids": corrupted.loc[blank_idx, "paper_id"].tolist()})

    noise_idx = _sample_indexes(rng, corrupted.index, 0.10)
    corrupted.loc[noise_idx, "summary"] = corrupted.loc[noise_idx, "summary"].astype(str) + " ###CORRUPTED_NOISE### xyzxyzxyz"
    log.append({"type": "inject_noise", "count": len(noise_idx), "paper_ids": corrupted.loc[noise_idx, "paper_id"].tolist()})

    truncate_idx = _sample_indexes(rng, corrupted.index, 0.08)
    corrupted.loc[truncate_idx, "title"] = corrupted.loc[truncate_idx, "title"].astype(str).str.slice(0, 8)
    log.append({"type": "truncate_title", "count": len(truncate_idx), "paper_ids": corrupted.loc[truncate_idx, "paper_id"].tolist()})

    old_date_idx = _sample_indexes(rng, corrupted.index, 0.08)
    corrupted.loc[old_date_idx, "published"] = corrupted.loc[old_date_idx, "published"] - pd.to_timedelta(3650, unit="D")
    log.append({"type": "shift_published_date", "count": len(old_date_idx), "paper_ids": corrupted.loc[old_date_idx, "paper_id"].tolist()})

    duplicate_idx = _sample_indexes(rng, corrupted.index, 0.05)
    duplicates = corrupted.loc[duplicate_idx].copy()
    corrupted = pd.concat([corrupted, duplicates], ignore_index=True)
    log.append({"type": "duplicate_rows", "count": len(duplicate_idx), "paper_ids": duplicates["paper_id"].tolist()})

    corrupted["summary_chars"] = corrupted["summary"].fillna("").astype(str).str.len()
    corrupted["text_for_embedding"] = _rebuild_embedding_text(corrupted)
    save_json({"seed": seed, "events": log}, output_log_path)
    return corrupted.reset_index(drop=True)
