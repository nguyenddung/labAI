from __future__ import annotations

import contextlib
import io
import json
import sys
import traceback
from dataclasses import asdict, is_dataclass
from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parent
SRC_DIR = PROJECT_ROOT / "src"

if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

st.set_page_config(
    page_title="Data Pipeline & Observability Demo",
    page_icon="🔎",
    layout="wide",
)


def import_project():
    """Import project modules lazily so the UI can show useful errors."""
    from core.config import Settings, normalized_provider, require_llm_credentials
    from retrieval.index import LocalEmbeddingIndex
    from retrieval.llm import build_llm

    return (
        Settings,
        LocalEmbeddingIndex,
        build_llm,
        normalized_provider,
        require_llm_credentials,
    )


def get_path(settings: Any, *candidate_names: str) -> Path | None:
    """Resolve an artifact path across old/new config variants."""
    for name in candidate_names:
        value = getattr(settings.paths, name, None)
        if value is not None:
            return Path(value)
    return None


def read_json(path: Path | None, default: Any = None) -> Any:
    if path is None or not path.exists():
        return default

    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except UnicodeDecodeError:
        return json.loads(path.read_text(encoding="utf-8-sig"))


def to_serializable(value: Any) -> Any:
    if is_dataclass(value):
        return {key: to_serializable(item) for key, item in asdict(value).items()}
    if hasattr(value, "model_dump"):
        return to_serializable(value.model_dump())
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, dict):
        return {str(key): to_serializable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [to_serializable(item) for item in value]
    if isinstance(value, pd.Timestamp):
        return value.isoformat()
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    if hasattr(value, "__dict__"):
        return {
            key: to_serializable(item)
            for key, item in vars(value).items()
            if not key.startswith("_")
        }
    return str(value)


def capture_run(callable_obj, *args, **kwargs):
    """Run a pipeline while capturing print output for the UI."""
    stdout_buffer = io.StringIO()
    stderr_buffer = io.StringIO()

    try:
        with contextlib.redirect_stdout(stdout_buffer):
            with contextlib.redirect_stderr(stderr_buffer):
                result = callable_obj(*args, **kwargs)

        return {
            "ok": True,
            "result": result,
            "stdout": stdout_buffer.getvalue(),
            "stderr": stderr_buffer.getvalue(),
            "traceback": "",
        }
    except Exception:
        return {
            "ok": False,
            "result": None,
            "stdout": stdout_buffer.getvalue(),
            "stderr": stderr_buffer.getvalue(),
            "traceback": traceback.format_exc(),
        }


@st.cache_resource(show_spinner=False)
def load_embedding_index(manifest_path_text: str):
    Settings, LocalEmbeddingIndex, _, _, _ = import_project()
    settings = Settings()
    return LocalEmbeddingIndex.load(
        settings=settings,
        embeddings_path=Path(manifest_path_text),
    )


def clear_runtime_cache() -> None:
    load_embedding_index.clear()



def llm_content_to_text(content: Any) -> str:
    """Convert LangChain/OpenAI content into displayable text."""
    if content is None:
        return ""
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        parts: list[str] = []
        for block in content:
            if isinstance(block, str) and block.strip():
                parts.append(block.strip())
            elif isinstance(block, dict):
                value = (
                    block.get("text")
                    or block.get("content")
                    or block.get("output_text")
                )
                if isinstance(value, str) and value.strip():
                    parts.append(value.strip())
        return "\n\n".join(parts).strip()
    return str(content).strip()


def render_json_artifact(title: str, path: Path | None, expanded: bool = False) -> Any:
    with st.expander(title, expanded=expanded):
        if path is None:
            st.warning("Path chưa được khai báo trong Settings.")
            return None

        st.caption(str(path))

        if not path.exists():
            st.info("Artifact chưa được tạo.")
            return None

        payload = read_json(path)
        if payload is None:
            st.warning("Không đọc được JSON.")
            return None

        st.json(payload)
        return payload


def render_metric_cards(metrics: dict[str, Any]) -> None:
    keys = [
        ("retrieval_hit_rate", "Retrieval hit rate"),
        ("mean_token_f1", "Mean token F1"),
        ("judge_accuracy", "Judge accuracy"),
        ("mean_judge_score", "Mean judge score"),
    ]

    columns = st.columns(len(keys))
    for column, (key, label) in zip(columns, keys, strict=False):
        value = metrics.get(key)
        if isinstance(value, float):
            display_value = f"{value:.3f}"
        elif value is None:
            display_value = "N/A"
        else:
            display_value = str(value)
        column.metric(label, display_value)


def artifact_rows(settings: Any) -> list[dict[str, Any]]:
    candidates = [
        ("Raw API response", "raw_api_response"),
        ("Raw records", "raw_records_json"),
        ("Clean CSV", "clean_csv"),
        ("Clean JSON", "clean_json"),
        ("Clean Parquet", "clean_dataframe"),
        ("Baseline embedding manifest", "embeddings_json"),
        ("Chroma directory", "chroma_dir"),
        ("Evaluation test set", "test_set_json"),
        ("Baseline metrics", "baseline_metrics_json", "evaluation_report"),
        ("Baseline answers", "baseline_answers_json"),
        ("Baseline quality", "baseline_quality_json", "quality_report"),
        ("Baseline freshness", "baseline_freshness_json", "freshness_report"),
        ("Phase 1 report", "phase1_report_md", "phase1_report"),
        ("Corrupted data", "corrupted_dataframe"),
        ("Corruption log", "corruption_log"),
        ("Corrupted metrics", "corrupted_metrics_json"),
        ("Corrupted quality", "corrupted_quality_json"),
        ("Corrupted freshness", "corrupted_freshness_json"),
        ("Repaired data", "repaired_dataframe"),
        ("Repaired metrics", "repaired_metrics_json"),
        ("Repaired quality", "repaired_quality_json"),
        ("Repaired freshness", "repaired_freshness_json"),
        ("Corruption report", "corruption_report_md", "corruption_comparison_report"),
    ]

    rows: list[dict[str, Any]] = []
    for item in candidates:
        label = item[0]
        path = get_path(settings, *item[1:])
        if path is None:
            rows.append({"Artifact": label, "Exists": False, "Size (KB)": None, "Path": "Not configured"})
            continue

        exists = path.exists()
        size_kb = round(path.stat().st_size / 1024, 2) if exists and path.is_file() else None
        rows.append({"Artifact": label, "Exists": exists, "Size (KB)": size_kb, "Path": str(path)})

    return rows


def page_overview(settings: Any) -> None:
    st.title("Data Pipeline & Observability Demo")
    st.write(
        "Demo end-to-end cho Crossref ingestion, MiniLM embeddings, "
        "ChromaDB retrieval, evaluation, data quality, freshness, corruption và repair."
    )

    table = pd.DataFrame(artifact_rows(settings))
    existing_count = int(table["Exists"].sum())

    col1, col2, col3 = st.columns(3)
    col1.metric("Artifacts sẵn sàng", f"{existing_count}/{len(table)}")
    col2.metric("Embedding model", getattr(settings, "embedding_model", "N/A"))
    col3.metric("Top K", getattr(settings, "top_k", "N/A"))

    st.subheader("Trạng thái artifact")
    st.dataframe(table, use_container_width=True, hide_index=True)

    clean_path = get_path(settings, "clean_dataframe")
    if clean_path and clean_path.exists():
        clean_df = pd.read_parquet(clean_path)
        st.subheader("Clean dataset")
        c1, c2 = st.columns(2)
        c1.metric("Rows", len(clean_df))
        c2.metric("Columns", len(clean_df.columns))
        st.dataframe(clean_df.head(20), use_container_width=True)


def page_baseline(settings: Any) -> None:
    st.header("Baseline pipeline")
    st.write(
        "Luồng: raw records → cleaning → MiniLM → ChromaDB → "
        "test set → evaluation → quality/freshness → Markdown report."
    )

    if st.button("Chạy baseline pipeline", type="primary", use_container_width=True):
        from pipelines.phase1 import run_phase1

        with st.spinner("Đang chạy baseline pipeline..."):
            outcome = capture_run(run_phase1, settings)

        if outcome["stdout"]:
            st.code(outcome["stdout"], language="text")
        if outcome["stderr"]:
            st.warning(outcome["stderr"])

        if outcome["ok"]:
            clear_runtime_cache()
            st.success("Baseline pipeline hoàn tất.")
            st.json(to_serializable(outcome["result"]))
        else:
            st.error("Baseline pipeline thất bại.")
            st.code(outcome["traceback"], language="text")

    metrics_path = get_path(settings, "baseline_metrics_json", "evaluation_report")
    metrics = read_json(metrics_path, default={}) or {}

    if metrics:
        st.subheader("Baseline metrics")
        render_metric_cards(metrics)
        with st.expander("Chi tiết metrics"):
            st.json(metrics)

    report_path = get_path(settings, "phase1_report_md", "phase1_report")
    if report_path and report_path.exists():
        st.subheader("Phase 1 report")
        st.markdown(report_path.read_text(encoding="utf-8"))


def _extract_llm_text(response: Any) -> str:
    """Normalize LangChain/OpenAI response content into plain text."""
    content = getattr(response, "content", response)

    if content is None:
        return ""

    if isinstance(content, str):
        return content.strip()

    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, str):
                if item.strip():
                    parts.append(item.strip())
            elif isinstance(item, dict):
                value = (
                    item.get("text")
                    or item.get("content")
                    or item.get("output_text")
                    or ""
                )
                if str(value).strip():
                    parts.append(str(value).strip())
        return "\n\n".join(parts).strip()

    return str(content).strip()


def page_retrieval(settings: Any) -> None:
    st.header("RAG / Retrieval demo")
    st.write(
        "Luồng: câu hỏi → MiniLM/ChromaDB retrieval → "
        "retrieved context → OpenAI → LLM answer."
    )

    manifest_path = get_path(settings, "embeddings_json")
    if manifest_path is None or not manifest_path.exists():
        st.warning(
            "Chưa có baseline embedding manifest. "
            "Hãy chạy baseline pipeline trước."
        )
        return

    (
        _,
        _,
        build_llm,
        normalized_provider,
        require_llm_credentials,
    ) = import_project()

    provider = normalized_provider(settings)
    key_loaded = bool(
        getattr(settings, "openai_api_key", "").strip()
        if provider == "openai"
        else True
    )

    status_col1, status_col2, status_col3 = st.columns(3)
    status_col1.metric("Provider", provider)
    status_col2.metric("Model", getattr(settings, "model_name", "N/A"))
    status_col3.metric("API key", "Loaded" if key_loaded else "Missing")

    if "rag_answer" not in st.session_state:
        st.session_state.rag_answer = ""
    if "rag_error" not in st.session_state:
        st.session_state.rag_error = ""
    if "rag_documents" not in st.session_state:
        st.session_state.rag_documents = []
    if "rag_question" not in st.session_state:
        st.session_state.rag_question = (
            "Summarize the most relevant papers about "
            "retrieval augmented generation."
        )

    with st.form("rag_query_form"):
        question = st.text_area(
            "Câu hỏi",
            value=st.session_state.rag_question,
            height=100,
        )
        top_k = st.slider(
            "Top K",
            min_value=1,
            max_value=10,
            value=int(getattr(settings, "top_k", 4)),
        )
        submitted = st.form_submit_button(
            "Truy vấn RAG",
            type="primary",
            use_container_width=True,
        )

    if submitted:
        st.session_state.rag_question = question
        st.session_state.rag_answer = ""
        st.session_state.rag_error = ""
        st.session_state.rag_documents = []

        if not question.strip():
            st.session_state.rag_error = "Câu hỏi đang rỗng."
        else:
            try:
                require_llm_credentials(settings)

                with st.spinner("Đang truy vấn ChromaDB và gọi OpenAI..."):
                    index = load_embedding_index(str(manifest_path))
                    retrieved = index.search(
                        question.strip(),
                        top_k=top_k,
                    )

                    if not retrieved:
                        raise RuntimeError(
                            "ChromaDB không trả về tài liệu nào."
                        )

                    context_blocks: list[str] = []
                    documents: list[dict[str, Any]] = []

                    for position, item in enumerate(retrieved, start=1):
                        content = str(item.content).strip()
                        context_blocks.append(
                            f"[Document {position}]\n"
                            f"Paper ID: {item.paper_id}\n"
                            f"Title: {item.title}\n"
                            f"Content:\n{content[:6000]}"
                        )
                        documents.append(
                            {
                                "paper_id": item.paper_id,
                                "title": item.title,
                                "score": float(item.score),
                                "content": content,
                            }
                        )

                    context = "\n\n".join(context_blocks)
                    prompt = f"""
You are a research assistant answering questions from a retrieved scholarly paper corpus.

Rules:
- Use only the retrieved context below.
- Do not invent facts that are absent from the context.
- If the context is insufficient, state that clearly.
- Answer in the same language as the user's question.
- When possible, mention the titles of the documents used.

User question:
{question.strip()}

Retrieved context:
{context}

Answer:
""".strip()

                    llm = build_llm(
                        settings=settings,
                        temperature=0.0,
                    )
                    response = llm.invoke(prompt)
                    answer = _extract_llm_text(response)

                    if not answer:
                        raise RuntimeError(
                            "LLM returned an empty answer. "
                            f"Raw response: {response!r}"
                        )

                    st.session_state.rag_answer = answer
                    st.session_state.rag_documents = documents

            except Exception:
                st.session_state.rag_error = traceback.format_exc()

    if st.session_state.rag_error:
        st.error("Không thể hoàn thành truy vấn RAG.")
        st.code(st.session_state.rag_error, language="text")

    if st.session_state.rag_answer:
        st.success("OpenAI đã trả lời thành công.")
        st.subheader("LLM Answer")
        st.markdown(st.session_state.rag_answer)

    if st.session_state.rag_documents:
        st.subheader("Retrieved documents")
        for position, item in enumerate(
            st.session_state.rag_documents,
            start=1,
        ):
            with st.expander(
                f"{position}. {item['title']}",
                expanded=position == 1,
            ):
                st.caption(f"paper_id: {item['paper_id']}")
                st.caption(f"similarity score: {item['score']:.4f}")
                st.write(item["content"])


def page_evaluation(settings: Any) -> None:
    st.header("Evaluation")

    metrics_path = get_path(settings, "baseline_metrics_json", "evaluation_report")
    answers_path = get_path(settings, "baseline_answers_json")
    test_set_path = get_path(settings, "test_set_json")

    metrics = read_json(metrics_path, default={}) or {}
    if metrics:
        render_metric_cards(metrics)
        st.json(metrics)
    else:
        st.info("Chưa có baseline metrics.")

    test_set = read_json(test_set_path, default=[]) or []
    if test_set:
        st.subheader("Evaluation test set")
        st.dataframe(pd.DataFrame(test_set), use_container_width=True, hide_index=True)

    answers = read_json(answers_path, default=[]) or []
    if answers:
        st.subheader("Evaluation answers")
        answer_df = pd.DataFrame(answers)
        preferred_columns = [
            "id",
            "question_type",
            "question",
            "ground_truth",
            "answer",
            "retrieval_hit",
            "token_f1",
        ]
        shown_columns = [column for column in preferred_columns if column in answer_df.columns]
        st.dataframe(answer_df[shown_columns], use_container_width=True, hide_index=True)

        if "question_type" in answer_df.columns:
            aggregation: dict[str, tuple[str, str]] = {}
            if "retrieval_hit" in answer_df.columns:
                aggregation["retrieval_hit_rate"] = ("retrieval_hit", "mean")
            if "token_f1" in answer_df.columns:
                aggregation["mean_token_f1"] = ("token_f1", "mean")

            if aggregation:
                st.subheader("Kết quả theo question type")
                grouped = answer_df.groupby("question_type").agg(**aggregation).reset_index()
                st.dataframe(grouped, use_container_width=True, hide_index=True)


def page_observability(settings: Any) -> None:
    st.header("Data observability")

    quality_path = get_path(settings, "baseline_quality_json", "quality_report")
    freshness_path = get_path(settings, "baseline_freshness_json", "freshness_report")
    quality = read_json(quality_path, default={}) or {}
    freshness = read_json(freshness_path, default={}) or {}

    if not quality and not freshness:
        st.info("Chưa có quality/freshness artifacts.")
        return

    if quality:
        st.subheader("Data quality")
        c1, c2, c3 = st.columns(3)
        c1.metric("Status", quality.get("status", "N/A"))
        c2.metric("Quality score", quality.get("quality_score", "N/A"))
        c3.metric("Rows", quality.get("row_count", "N/A"))
        st.json(quality)

    if freshness:
        st.subheader("Freshness")
        c1, c2, c3 = st.columns(3)
        c1.metric("Status", freshness.get("status", "N/A"))
        c2.metric("Latest published", freshness.get("latest_published", freshness.get("max_published", "N/A")))
        c3.metric("Age (days)", freshness.get("age_days", freshness.get("freshness_days", "N/A")))
        st.json(freshness)


def page_corruption(settings: Any) -> None:
    st.header("Corruption → Repair demo")
    st.write(
        "Luồng: baseline clean data → corruption → rebuild index → "
        "re-evaluate → repair từ raw source → re-evaluate → comparison."
    )

    if st.button("Chạy corruption flow", type="primary", use_container_width=True):
        from pipelines.corruption_flow import run_corruption_flow

        with st.spinner("Đang chạy corruption và repair flow..."):
            outcome = capture_run(run_corruption_flow, settings)

        if outcome["stdout"]:
            st.code(outcome["stdout"], language="text")
        if outcome["stderr"]:
            st.warning(outcome["stderr"])

        if outcome["ok"]:
            clear_runtime_cache()
            st.success("Corruption flow hoàn tất.")
            st.json(to_serializable(outcome["result"]))
        else:
            st.error("Corruption flow thất bại.")
            st.code(outcome["traceback"], language="text")

    metric_paths = {
        "Baseline": get_path(settings, "baseline_metrics_json", "evaluation_report"),
        "Corrupted": get_path(settings, "corrupted_metrics_json"),
        "Repaired": get_path(settings, "repaired_metrics_json"),
    }

    comparison_rows: list[dict[str, Any]] = []
    for stage, path in metric_paths.items():
        payload = read_json(path, default={}) or {}
        if payload:
            comparison_rows.append(
                {
                    "Stage": stage,
                    "Retrieval hit rate": payload.get("retrieval_hit_rate"),
                    "Mean token F1": payload.get("mean_token_f1"),
                    "Judge accuracy": payload.get("judge_accuracy"),
                    "Mean judge score": payload.get("mean_judge_score"),
                }
            )

    if comparison_rows:
        st.subheader("Metrics comparison")
        st.dataframe(pd.DataFrame(comparison_rows), use_container_width=True, hide_index=True)

    quality_paths = {
        "Corrupted quality": get_path(settings, "corrupted_quality_json"),
        "Corrupted freshness": get_path(settings, "corrupted_freshness_json"),
        "Repaired quality": get_path(settings, "repaired_quality_json"),
        "Repaired freshness": get_path(settings, "repaired_freshness_json"),
    }

    for title, path in quality_paths.items():
        render_json_artifact(title, path)

    report_path = get_path(settings, "corruption_report_md", "corruption_comparison_report")
    if report_path and report_path.exists():
        st.subheader("Corruption report")
        if report_path.suffix.lower() == ".md":
            st.markdown(report_path.read_text(encoding="utf-8"))
        else:
            st.json(read_json(report_path, default={}))


def page_artifacts(settings: Any) -> None:
    st.header("Artifacts explorer")
    st.dataframe(pd.DataFrame(artifact_rows(settings)), use_container_width=True, hide_index=True)

    json_artifacts = [
        ("Baseline embedding manifest", get_path(settings, "embeddings_json")),
        ("Test set", get_path(settings, "test_set_json")),
        ("Baseline metrics", get_path(settings, "baseline_metrics_json", "evaluation_report")),
        ("Baseline answers", get_path(settings, "baseline_answers_json")),
        ("Baseline quality", get_path(settings, "baseline_quality_json", "quality_report")),
        ("Baseline freshness", get_path(settings, "baseline_freshness_json", "freshness_report")),
    ]

    for title, path in json_artifacts:
        render_json_artifact(title, path)


def main() -> None:
    try:
        Settings, _, _, _, _ = import_project()
        settings = Settings()
        settings.prepare()
    except Exception:
        st.error("Không import được project.")
        st.code(traceback.format_exc(), language="text")
        st.stop()

    with st.sidebar:
        st.title("Demo menu")
        page = st.radio(
            "Chọn luồng",
            [
                "Overview",
                "Baseline pipeline",
                "RAG retrieval",
                "Evaluation",
                "Observability",
                "Corruption & repair",
                "Artifacts",
            ],
        )

        st.divider()
        st.caption(f"Project: {PROJECT_ROOT}")
        st.caption(f"Embedding: {getattr(settings, 'embedding_model', 'N/A')}")
        st.caption(f"LLM provider: {getattr(settings, 'llm_provider', 'N/A')}")

        if st.button("Xóa cache index"):
            clear_runtime_cache()
            st.success("Đã xóa Streamlit resource cache.")

    pages = {
        "Overview": page_overview,
        "Baseline pipeline": page_baseline,
        "RAG retrieval": page_retrieval,
        "Evaluation": page_evaluation,
        "Observability": page_observability,
        "Corruption & repair": page_corruption,
        "Artifacts": page_artifacts,
    }

    pages[page](settings)


if __name__ == "__main__":
    main()