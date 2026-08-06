# Phase 1 Baseline Report

## Source summary

| Field | Value |
|---|---|
| `source` | Crossref API |
| `query` | retrieval augmented generation |
| `filter` |  |
| `requested_records` | 100 |
| `raw_records` | 98 |
| `clean_records` | 98 |
| `embedding_model` | sentence-transformers/all-MiniLM-L6-v2 |
| `vector_store` | ChromaDB |
| `collection` | papers_baseline |

## Retrieval and evaluation metrics

| Field | Value |
|---|---|
| `samples` | 30 |
| `retrieval_hit_rate` | 1.0000 |
| `mean_token_f1` | 0.9653 |
| `judge_accuracy` | 0.9667 |
| `mean_judge_score` | 4.8667 |
| `ragas` | skipped=Set RUN_RAGAS=1 to enable the slower Ragas pass. |

## Data quality

| Field | Value |
|---|---|
| `row_count` | 98 |
| `required_columns` | paper_id, title, summary, published, text_for_embedding |
| `missing_columns` | None |
| `duplicate_rows` | 0 |
| `duplicate_ratio` | 0.0000 |
| `missing_paper_id` | 0 |
| `missing_paper_id_ratio` | 0.0000 |
| `missing_title` | 0 |
| `missing_title_ratio` | 0.0000 |
| `missing_summary` | 68 |
| `missing_summary_ratio` | 0.6939 |
| `missing_embedding_text` | 0 |
| `missing_embedding_text_ratio` | 0.0000 |
| `short_titles` | 2 |
| `short_title_ratio` | 0.0204 |
| `noise_rows` | 0 |
| `noise_ratio` | 0.0000 |
| `invalid_dates` | 10 |
| `invalid_date_ratio` | 0.1020 |
| `future_dates` | 3 |
| `future_date_ratio` | 0.0306 |
| `quality_score` | 0.9218 |
| `status` | pass |
<<<<<<< Updated upstream
| `generated_at` | 2026-08-06T09:27:14.135797+00:00 |
=======
| `generated_at` | 2026-08-06T09:56:46.519775+00:00 |
>>>>>>> Stashed changes

## Freshness

| Field | Value |
|---|---|
<<<<<<< Updated upstream
| `generated_at` | 2026-08-06T09:27:14.137726+00:00 |
=======
| `generated_at` | 2026-08-06T09:56:46.521720+00:00 |
>>>>>>> Stashed changes
| `date_column` | published |
| `row_count` | 98 |
| `valid_date_count` | 88 |
| `invalid_date_count` | 10 |
| `latest_published` | 2026-10-22T00:00:00+00:00 |
| `oldest_published` | 2024-01-01T00:00:00+00:00 |
| `latest_age_days` | 0 |
| `future_date_count` | 3 |
| `fresh_threshold_days` | 365 |
| `stale_threshold_days` | 730 |
| `status` | warning |

## Baseline conclusion

- Retrieval hit rate: **1.0000**
- Mean token F1: **0.9653**
- Judge accuracy: **0.9667**
- Data quality status: **pass**
- Freshness status: **warning**
