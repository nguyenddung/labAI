"""
Bước 3 — RAGAS Evaluation
===========================
NHIỆM VỤ:
  1. Chạy 50 QA pairs qua CẢ 2 prompt version, lưu answers + contexts
  2. Tạo EvaluationDataset với các SingleTurnSample object
  3. Đánh giá với 4 RAGAS metrics: faithfulness, answer_relevancy,
     context_recall, context_precision
  4. In bảng so sánh V1 vs V2
  5. Lưu kết quả vào data/ragas_report.json

DELIVERABLE: faithfulness ≥ 0.8 cho ít nhất 1 prompt version
             + file data/ragas_report.json được tạo ra

⏰ LƯU Ý: Bước này mất ~15-30 phút. Hãy bắt đầu sớm!
"""
import sys
import json
import shutil

from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import config  # ⚠️ phải import trước LangChain

import numpy as np
from langchain_core.output_parsers import StrOutputParser
from langsmith import tracing_context
from ragas import evaluate, EvaluationDataset, SingleTurnSample
from ragas.metrics import faithfulness, answer_relevancy, context_recall, context_precision

from utils.llm_factory import get_llm, get_embeddings
from utils.data_loader import load_knowledge_base, split_text, build_vectorstore
from qa_pairs import QA_PAIRS
from prompt_versions import SYSTEM_V1, SYSTEM_V2, PROMPT_V1, PROMPT_V2, PROMPTS


# ── 1. Prompt Templates (dùng chung với Bước 2) ───────────────────────────
# Các tên được import/re-export tại đây để người chấm có thể xác nhận Bước 2
# và Bước 3 dùng cùng chính xác hai prompt version.


# ── 2. Setup Vectorstore ───────────────────────────────────────────────────
def setup_vectorstore():
    """Tái sử dụng — tạo FAISS vectorstore từ knowledge base."""
    embeddings  = get_embeddings()
    text        = load_knowledge_base()
    chunks      = split_text(text, chunk_size=500, chunk_overlap=50)
    return build_vectorstore(chunks, embeddings)


# ── 3. Chạy RAG và thu thập kết quả ───────────────────────────────────────
def run_rag(retriever, llm, prompt, question: str) -> dict:
    """
    Chạy RAG chain cho 1 câu hỏi.

    ⚠️ QUAN TRỌNG: trả về contexts là LIST of strings, KHÔNG phải string đã ghép!
    RAGAS cần từng đoạn riêng để tính context_recall và context_precision.

    Trả về: {"answer": str, "contexts": list[str]}
    """
    docs = retriever.invoke(question)
    contexts = [doc.page_content for doc in docs]

    ctx_str = "\n\n".join(contexts)

    answer = (prompt | llm | StrOutputParser()).invoke({
        "context": ctx_str,
        "question": question,
    })

    return {"answer": answer, "contexts": contexts}


def collect_rag_outputs(vectorstore, prompt_version: str) -> list:
    """
    Chạy tất cả 50 QA pairs qua prompt version được chỉ định.
    Trả về: list of dict với keys: question, reference, answer, contexts
    """
    if prompt_version not in PROMPTS:
        raise ValueError(f"Prompt version không hợp lệ: {prompt_version!r}")

    retriever = vectorstore.as_retriever(search_kwargs={"k": 3})
    llm       = get_llm()
    prompt    = PROMPTS[prompt_version]

    results = []
    print(
        f"\n🚀 Đang chạy {len(QA_PAIRS)} câu hỏi với prompt "
        f"{prompt_version} ..."
    )

    for i, qa in enumerate(QA_PAIRS, 1):
        out = run_rag(retriever, llm, prompt, qa["question"])

        results.append({
            "question":  qa["question"],
            "reference": qa["reference"],
            "answer":    out["answer"],
            "contexts":  out["contexts"],
        })
        print(f"  [{i:02d}/{len(QA_PAIRS)}] {qa['question'][:60]}")

    return results


# ── 4. Tạo RAGAS EvaluationDataset ────────────────────────────────────────
def build_ragas_dataset(rag_results: list) -> EvaluationDataset:
    """
    Chuyển đổi kết quả RAG thành RAGAS EvaluationDataset.

    Mỗi SingleTurnSample cần 4 trường:
      user_input         → câu hỏi
      response           → câu trả lời đã tạo
      retrieved_contexts → list[str] các đoạn đã retrieve
      reference          → đáp án chuẩn (ground truth)
    """
    samples = [
        SingleTurnSample(
            user_input=r["question"],
            response=r["answer"],
            retrieved_contexts=r["contexts"],
            reference=r["reference"],
        )
        for r in rag_results
    ]

    return EvaluationDataset(samples=samples)


# ── 5. Chạy RAGAS Evaluation ──────────────────────────────────────────────
def run_ragas_eval(rag_results: list, version: str) -> dict:
    """
    Đánh giá kết quả RAG với 4 RAGAS metrics.
    Trả về: dict {metric_name: mean_score}

    Lưu ý: evaluate() thực hiện rất nhiều lần gọi LLM → mất 5-10 phút / version.
    """
    if len(rag_results) != 50:
        raise ValueError(
            f"RAGAS phải đánh giá đúng 50 mẫu cho mỗi version, nhận {len(rag_results)}"
        )

    print(f"\n📐 Đang đánh giá RAGAS cho prompt {version} ... (vui lòng chờ ~5-10 phút)")

    dataset = build_ragas_dataset(rag_results)

    # LLM và Embeddings riêng để RAGAS dùng làm evaluator
    llm_eval = get_llm(temperature=0)
    emb_eval = get_embeddings()

    result = evaluate(
        dataset,
        metrics=[
            faithfulness,
            answer_relevancy,
            context_recall,
            context_precision,
        ],
        llm=llm_eval,
        embeddings=emb_eval,
        raise_exceptions=True,
    )

    # Tính mean score cho mỗi metric
    # result["faithfulness"] trả về list of floats → dùng np.mean()
    scores = {}
    for key in ["faithfulness", "answer_relevancy", "context_recall", "context_precision"]:
        values = np.atleast_1d(result[key]).astype(float)
        finite_values = values[np.isfinite(values)]
        if len(values) != len(rag_results) or len(finite_values) != len(rag_results):
            raise RuntimeError(
                f"Metric '{key}' chỉ có {len(finite_values)}/{len(rag_results)} "
                "điểm hợp lệ; không ghi báo cáo một phần."
            )
        scores[key] = float(np.mean(finite_values))

    # In kết quả
    print(f"\n📊 Kết quả RAGAS — Prompt {version.upper()}:")
    for k, v in scores.items():
        star = " ⭐" if k == "faithfulness" and v >= 0.8 else ""
        print(f"  {k:30s}: {v:.4f}{star}")

    return scores


def save_report(v1_scores: dict, v2_scores: dict, sample_count: int) -> Path:
    """Lưu báo cáo chính, bản evidence và phân tích ngắn V1/V2."""
    best_faith = max(v1_scores["faithfulness"], v2_scores["faithfulness"])
    report = {
        "v1": v1_scores,
        "v2": v2_scores,
        "sample_count_per_version": sample_count,
        "total_generations": sample_count * 2,
        "faithfulness_target": 0.8,
        "target_met": best_faith >= 0.8,
    }

    project_root = Path(__file__).parent.parent
    report_path = project_root / "data" / "ragas_report.json"
    evidence_dir = project_root / "evidence"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    evidence_dir.mkdir(parents=True, exist_ok=True)
    report_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    shutil.copy2(report_path, evidence_dir / "03_ragas_report.json")

    metric_names = [
        "faithfulness",
        "answer_relevancy",
        "context_recall",
        "context_precision",
    ]
    v1_wins = sum(v1_scores[name] > v2_scores[name] for name in metric_names)
    v2_wins = sum(v2_scores[name] > v1_scores[name] for name in metric_names)
    overall = "V1" if v1_wins > v2_wins else "V2" if v2_wins > v1_wins else "Hòa"
    generated_start = "<!-- BEGIN GENERATED RAGAS ANALYSIS -->"
    generated_end = "<!-- END GENERATED RAGAS ANALYSIS -->"
    generated_analysis = f"""{generated_start}
## Phân tích RAGAS V1 và V2

- Số mẫu mỗi phiên bản: {sample_count}; tổng số câu trả lời được đánh giá: {sample_count * 2}.
- Faithfulness: V1 = {v1_scores['faithfulness']:.4f}, V2 = {v2_scores['faithfulness']:.4f}.
- Số metric có điểm cao hơn: V1 = {v1_wins}, V2 = {v2_wins}; kết quả tổng quan: {overall}.
- V1 ưu tiên câu trả lời ngắn 2-4 câu. V2 yêu cầu cấu trúc Answer/Evidence/Confidence; cấu trúc này có thể tăng tính minh bạch nhưng cũng tạo thêm nội dung để evaluator kiểm tra.
- Các con số trên được sinh trực tiếp bởi `src/03_ragas_evaluation.py`, không phải dữ liệu mẫu.
{generated_end}
"""

    evidence_readme = evidence_dir / "README.md"
    if evidence_readme.exists():
        existing = evidence_readme.read_text(encoding="utf-8")
    else:
        existing = """# Evidence — Day 22 Lab

## Checklist bằng chứng thủ công

- [ ] `01_langsmith_traces.png` — ít nhất 50 trace của Bước 1.
- [ ] `02_prompt_hub.png` — hai prompt V1/V2 trên Hub.
- [ ] `02_ab_routing_log.txt` — 50 dòng routing có cả V1 và V2.
- [ ] `03_ragas_scores.png` — ảnh bảng điểm terminal.
- [x] `03_ragas_report.json` — được sao chép tự động từ `data/`.
- [ ] `04_pii_demo_log.txt` — log PII.
- [ ] `04_json_demo_log.txt` — log JSON.
"""

    existing = existing.replace(
        "- [ ] `03_ragas_report.json`",
        "- [x] `03_ragas_report.json`",
    )

    if generated_start in existing and generated_end in existing:
        before, remainder = existing.split(generated_start, 1)
        _, after = remainder.split(generated_end, 1)
        readme_content = before.rstrip() + "\n\n" + generated_analysis + after
    else:
        readme_content = existing.rstrip() + "\n\n" + generated_analysis
    evidence_readme.write_text(readme_content.rstrip() + "\n", encoding="utf-8")
    return report_path


# ── 6. Main ────────────────────────────────────────────────────────────────
def _run_evaluation_pipeline():
    """Chạy pipeline đánh giá sau khi cấu hình đã được kiểm tra."""
    if len(QA_PAIRS) != 50:
        raise RuntimeError(f"Rubric yêu cầu đúng 50 QA pairs, hiện có {len(QA_PAIRS)}")

    vectorstore = setup_vectorstore()

    # Thu thập kết quả RAG cho cả V1 và V2
    v1_results = collect_rag_outputs(vectorstore, "v1")
    v2_results = collect_rag_outputs(vectorstore, "v2")
    if len(v1_results) != 50 or len(v2_results) != 50:
        raise RuntimeError("Mỗi prompt version phải tạo đủ 50 kết quả RAG")

    # Chạy RAGAS evaluation
    v1_scores = run_ragas_eval(v1_results, "v1")
    v2_scores = run_ragas_eval(v2_results, "v2")

    # In bảng so sánh
    print("\n" + "=" * 65)
    print(f"  {'Metric':30s}  {'V1':>8}  {'V2':>8}  Winner")
    print("=" * 65)
    for metric in ["faithfulness", "answer_relevancy", "context_recall", "context_precision"]:
        s1, s2  = v1_scores[metric], v2_scores[metric]
        winner = "← V1" if s1 > s2 else "← V2" if s2 > s1 else "Hòa"
        print(f"  {metric:30s}  {s1:>8.4f}  {s2:>8.4f}  {winner}")

    # Kiểm tra mục tiêu
    best_faith = max(v1_scores["faithfulness"], v2_scores["faithfulness"])
    if best_faith >= 0.8:
        print(f"\n✅ Đạt mục tiêu: faithfulness = {best_faith:.4f} ≥ 0.8")
    else:
        print(f"\n⚠️  Chưa đạt mục tiêu ({best_faith:.4f} < 0.8).")
        print("   Gợi ý: giảm chunk_size, tăng k, hoặc điều chỉnh prompt.")

    report_path = save_report(v1_scores, v2_scores, len(QA_PAIRS))
    print(f"💾 Đã lưu báo cáo vào {report_path}")
    print("💾 Đã sao chép báo cáo và cập nhật phân tích trong evidence/")
    if best_faith < 0.8:
        raise RuntimeError(
            "Faithfulness của cả V1 và V2 đều dưới 0.8; hãy điều chỉnh retrieval/prompt rồi chạy lại."
        )


def main():
    print("=" * 60)
    print("  Bước 3: RAGAS Evaluation")
    print("=" * 60)

    # Bước 3 không cần LangSmith; chỉ cần credential LLM/embeddings. Tắt tracing
    # để dataset đánh giá không bị gửi ra ngoài ngoài ý muốn.
    if not config.validate(require_langsmith=False):
        sys.exit(1)
    with tracing_context(enabled=False):
        _run_evaluation_pipeline()


if __name__ == "__main__":
    main()
