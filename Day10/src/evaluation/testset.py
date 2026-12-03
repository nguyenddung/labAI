from __future__ import annotations

from typing import Any

import pandas as pd

from core.utils import first_sentence, write_json


REQUIRED_COLUMNS = {
    "paper_id",
    "title",
    "summary",
    "published",
    "authors_joined",
    "categories_joined",
}


def _as_text(value: Any) -> str:
    """Chuyển giá trị dataframe thành chuỗi sạch."""
    if value is None:
        return ""

    if isinstance(value, (list, tuple, set)):
        return ", ".join(
            str(item).strip()
            for item in value
            if str(item).strip()
        )

    try:
        if pd.isna(value):
            return ""
    except (TypeError, ValueError):
        pass

    return " ".join(str(value).split())


def _as_published_text(value: Any) -> str:
    """
    Chuẩn hóa ngày giống metadata được đưa vào ChromaDB.

    pandas.Timestamp sẽ thành ISO-8601, ví dụ:
    2026-10-22T00:00:00+00:00
    """
    if value is None:
        return ""

    try:
        timestamp = pd.Timestamp(value)

        if pd.isna(timestamp):
            return ""

        return timestamp.isoformat()
    except (TypeError, ValueError):
        return _as_text(value)


def _select_representative_rows(
    df: pd.DataFrame,
    sample_size: int = 5,
) -> pd.DataFrame:
    """
    Chọn paper đại diện.

    Chỉ bắt buộc paper_id và title. Các trường summary,
    authors, categories, published có thể thiếu; khi tạo
    test set sẽ bỏ qua câu hỏi không có ground truth.
    """
    valid = df.copy()

    # Chỉ hai trường này bắt buộc để lookup document.
    for column in ("paper_id", "title"):
        valid = valid[
            valid[column]
            .fillna("")
            .astype(str)
            .str.strip()
            .ne("")
        ]

    valid = valid.drop_duplicates(
        subset=["paper_id"],
        keep="first",
    ).reset_index(drop=True)

    if valid.empty:
        raise ValueError(
            "No papers with valid paper_id and title "
            "are available to build the test set."
        )

    # Ưu tiên các dòng có nhiều ground-truth field.
    optional_columns = [
        "summary",
        "authors_joined",
        "categories_joined",
        "published",
    ]

    valid["_testset_completeness"] = 0

    for column in optional_columns:
        if column not in valid.columns:
            continue

        available = (
            valid[column]
            .fillna("")
            .astype(str)
            .str.strip()
            .ne("")
        )

        valid["_testset_completeness"] += available.astype(int)

    valid = valid.sort_values(
        by="_testset_completeness",
        ascending=False,
        kind="stable",
    ).reset_index(drop=True)

    count = min(sample_size, len(valid))

    selected = valid.head(count).copy()

    return selected.drop(
        columns=["_testset_completeness"],
        errors="ignore",
    )


def build_test_set(
    df: pd.DataFrame,
    output_path,
) -> list[dict[str, Any]]:
    """Tạo evaluation set từ cleaned dataframe."""
    if df.empty:
        raise ValueError(
            "Cannot build a test set from an empty dataframe."
        )

    missing_columns = REQUIRED_COLUMNS - set(df.columns)

    if missing_columns:
        raise ValueError(
            "Missing required columns for test-set generation: "
            + ", ".join(sorted(missing_columns))
        )

    selected = _select_representative_rows(
        df,
        sample_size=10,
    )

    test_set: list[dict[str, Any]] = []
    question_number = 1

    for _, row in selected.iterrows():
        paper_id = _as_text(row["paper_id"])
        title = _as_text(row["title"])
        summary = _as_text(row["summary"])
        authors = _as_text(row["authors_joined"])
        categories = _as_text(row["categories_joined"])
        published = _as_published_text(row["published"])

        # qa.py trả về câu đầu tiên cho câu hỏi summary,
        # nên ground truth cũng dùng câu đầu tiên.
        summary_answer = first_sentence(summary)

        candidates = [
            {
                "question_type": "summary",
                "question": (
                    f"What is the main summary of the paper "
                    f"'{title}'?"
                ),
                "ground_truth": summary_answer,
            },
            {
                "question_type": "authors",
                "question": (
                    f"Who authored the paper '{title}'?"
                ),
                "ground_truth": authors,
            },
            {
                "question_type": "date",
                "question": (
                    f"When was the paper '{title}' published?"
                ),
                "ground_truth": published,
            },
            {
                "question_type": "categories",
                "question": (
                    f"What categories are associated with "
                    f"the paper '{title}'?"
                ),
                "ground_truth": categories,
            },
        ]

        for candidate in candidates:
            if not candidate["ground_truth"]:
                continue

            test_set.append(
                {
                    "id": f"eval-{question_number:03d}",
                    "question_type": candidate[
                        "question_type"
                    ],
                    "question": candidate["question"],
                    "ground_truth": candidate[
                        "ground_truth"
                    ],
                    "ground_truth_doc_ids": [paper_id],
                }
            )

            question_number += 1

    if not test_set:
        raise ValueError(
            "No valid evaluation questions were generated."
        )

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    write_json(output_path, test_set)

    return test_set