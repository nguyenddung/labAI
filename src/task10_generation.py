"""Task 10 - grounded answer generation with inline citations and memory."""

from __future__ import annotations

import os
import re
from datetime import date

from .config import env_bool, env_float, env_int
from .task9_retrieval_pipeline import retrieve
from .task6_lexical_search import normalize_text, tokenize

TOP_K = env_int("GENERATION_TOP_K", 5, minimum=1)
TOP_P = env_float("LLM_TOP_P", 0.9, minimum=0.0, maximum=1.0)
TEMPERATURE = env_float("LLM_TEMPERATURE", 0.2, minimum=0.0, maximum=2.0)
LLM_MODEL = os.getenv("LLM_MODEL", "openai/gpt-4o-mini")

UNVERIFIED_ANSWER = "Tôi không thể xác minh thông tin này từ nguồn hiện có."

SYSTEM_PROMPT = """Bạn là trợ lý hỏi đáp chính sách thương mại điện tử.

Quy tắc bắt buộc:
1. Chỉ dùng bằng chứng trong CONTEXT; không dùng kiến thức bên ngoài và không bịa.
2. Mỗi khẳng định thực tế phải có trích dẫn ngay sau theo đúng nhãn [Tên nguồn, Năm].
3. Nếu context không đủ, trả lời đúng câu: "Tôi không thể xác minh thông tin này từ nguồn hiện có."
4. Trả lời bằng tiếng Việt, ngắn gọn và nêu rõ nếu quy định phụ thuộc điều kiện.
5. Với câu hỏi nối tiếp, dùng HISTORY chỉ để hiểu tham chiếu; bằng chứng vẫn phải đến từ CONTEXT."""


def reorder_for_llm(chunks: list[dict]) -> list[dict]:
    """Place high-ranked chunks at prompt edges: [1,3,5,4,2]."""
    if len(chunks) <= 2:
        return list(chunks)
    front = list(chunks[::2])
    back = list(chunks[1::2])
    return front + back[::-1]


def _source_label(chunk: dict, index: int) -> tuple[str, str]:
    metadata = chunk.get("metadata", {}) or {}
    source = str(metadata.get("source") or f"Nguồn {index}")
    year_value = str(
        metadata.get("document_version")
        or metadata.get("retrieved_at")
        or metadata.get("date_crawled")
        or date.today().year
    )
    year_match = re.search(r"\b(20\d{2})\b", year_value)
    year = year_match.group(1) if year_match else str(date.today().year)
    return source, year


def format_context(chunks: list[dict]) -> str:
    """Format passages with explicit, reusable citation labels."""
    context_parts: list[str] = []
    for index, chunk in enumerate(chunks, 1):
        source, year = _source_label(chunk, index)
        metadata = chunk.get("metadata", {}) or {}
        context_parts.append(
            f"[Tài liệu {index}]\n"
            f"Nhãn trích dẫn bắt buộc: [{source}, {year}]\n"
            f"Loại: {metadata.get('type', 'unknown')}\n"
            f"Nội dung:\n{str(chunk.get('content', '')).strip()}"
        )
    return "\n\n---\n\n".join(context_parts)


def _retrieval_query(query: str, chat_history: list[dict] | None) -> str:
    """Resolve short follow-ups by adding the preceding user turn to retrieval."""
    if not chat_history:
        return query
    previous_questions = [
        str(message.get("content", ""))
        for message in chat_history
        if message.get("role") == "user" and message.get("content")
    ]
    followup_markers = ("đó", "này", "vậy", "thế", "còn", "nó", "bao lâu", "tại sao")
    looks_like_followup = len(query.split()) <= 12 or any(
        marker in query.casefold() for marker in followup_markers
    )
    if previous_questions and looks_like_followup:
        return f"{previous_questions[-1]}\nCâu hỏi nối tiếp: {query}"
    return query


def _sentence_relevance(query: str, sentence: str) -> float:
    """Score an evidence sentence with small, deterministic intent boosts."""
    query_tokens = set(tokenize(query))
    sentence_tokens = set(tokenize(sentence))
    score = float(len(query_tokens & sentence_tokens))
    normalized_query = normalize_text(query)
    normalized_sentence = normalize_text(sentence)

    duration_markers = ("bao lau", "thoi han", "may ngay", "khi nao", "how long")
    if any(marker in normalized_query for marker in duration_markers):
        has_duration = bool(re.search(r"\b\d+\b", normalized_sentence)) and any(
            marker in normalized_sentence
            for marker in ("ngay", "gio", "thoi gian", "khoang")
        )
        if has_duration:
            score += 6.0

    procedure_markers = ("cach", "lam sao", "the nao", "how to")
    if any(marker in normalized_query for marker in procedure_markers) and any(
        marker in normalized_sentence
        for marker in ("buoc", "vao", "chon", "bam", "de mua", "thuc hien")
    ):
        score += 2.0

    if any(
        marker in normalized_query
        for marker in ("bao mat", "an toan", "security", "privacy")
    ) and any(
        marker in normalized_sentence
        for marker in ("bien phap bao mat", "an toan", "gioi han truy cap", "ma hoa")
    ):
        score += 4.0

    if any(
        marker in normalized_query
        for marker in ("quoc gia khac", "nuoc ngoai", "quoc te", "cross border")
    ) and "dia chi" in normalized_sentence and any(
        marker in normalized_sentence for marker in ("quoc gia", "viet nam", "lanh tho")
    ):
        score += 5.0

    list_markers = ("nhung", "nao", "liet ke", "what", "which")
    if any(marker in normalized_query for marker in list_markers) and any(
        marker in sentence for marker in (":", ";", "•")
    ):
        score += 2.0
    return score


def _extractive_answer(query: str, chunks: list[dict]) -> str:
    """Produce a cited offline answer when no hosted LLM is available."""
    if not chunks:
        return UNVERIFIED_ANSWER
    ranked_statements: list[tuple[float, int, str]] = []
    primary_source = (chunks[0].get("metadata", {}) or {}).get("source")
    for index, chunk in enumerate(chunks[:3], 1):
        chunk_source = (chunk.get("metadata", {}) or {}).get("source")
        if primary_source and chunk_source != primary_source:
            continue
        sentences = [
            sentence.strip(" -\n")
            for sentence in re.split(r"(?<=[.!?])\s+|\n+", chunk.get("content", ""))
            if len(sentence.strip()) >= 30 and not sentence.lstrip().startswith("#")
        ]
        if not sentences:
            continue
        for sentence in sentences:
            relevance = _sentence_relevance(query, sentence)
            source, year = _source_label(chunk, index)
            ranked_statements.append(
                (relevance, -index, f"- {sentence} [{source}, {year}]")
            )
    if not ranked_statements:
        return UNVERIFIED_ANSWER
    ranked_statements.sort(reverse=True)
    best_relevance = ranked_statements[0][0]
    if best_relevance <= 0:
        return UNVERIFIED_ANSWER
    minimum_relevance = max(1.0, best_relevance * 0.55)
    selected: list[str] = []
    for relevance, _, statement in ranked_statements:
        if relevance < minimum_relevance or statement in selected:
            continue
        selected.append(statement)
        if len(selected) == 3:
            break
    return "\n".join(selected) if selected else UNVERIFIED_ANSWER


def _call_llm(
    query: str,
    context: str,
    chat_history: list[dict] | None,
) -> str:
    from openai import OpenAI

    openrouter_key = os.getenv("OPENROUTER_API_KEY")
    openai_key = os.getenv("OPENAI_API_KEY")
    if openrouter_key:
        client = OpenAI(
            api_key=openrouter_key,
            base_url="https://openrouter.ai/api/v1",
            timeout=env_float("LLM_TIMEOUT_SECONDS", 30.0, minimum=1.0),
        )
        model = LLM_MODEL
    elif openai_key:
        client = OpenAI(
            api_key=openai_key,
            timeout=env_float("LLM_TIMEOUT_SECONDS", 30.0, minimum=1.0),
        )
        model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    else:
        raise RuntimeError("No LLM API key configured")

    history_text = "\n".join(
        f"{message.get('role', 'user')}: {message.get('content', '')}"
        for message in (chat_history or [])[-6:]
    )
    user_message = (
        f"HISTORY (chỉ để hiểu hội thoại):\n{history_text or '(không có)'}\n\n"
        f"CONTEXT:\n{context}\n\nQUESTION:\n{query}"
    )
    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_message},
        ],
        temperature=TEMPERATURE,
        top_p=TOP_P,
    )
    return str(response.choices[0].message.content or "").strip()


def generate_with_citation(
    query: str,
    top_k: int = TOP_K,
    chat_history: list[dict] | None = None,
) -> dict:
    """Run retrieval and return a cited answer, sources, and execution metadata."""
    query = str(query).strip()
    if not query:
        return {
            "answer": UNVERIFIED_ANSWER,
            "sources": [],
            "retrieval_source": "none",
            "generation_mode": "no_evidence",
        }
    retrieval_query = _retrieval_query(query, chat_history)
    chunks = retrieve(retrieval_query, top_k=top_k)
    if not chunks:
        return {
            "answer": UNVERIFIED_ANSWER,
            "sources": [],
            "retrieval_source": "none",
            "generation_mode": "no_evidence",
        }

    context = format_context(reorder_for_llm(chunks))
    generation_mode = "llm"
    try:
        if env_bool("RAG_OFFLINE", False):
            raise RuntimeError("Offline mode enabled")
        answer = _call_llm(query, context, chat_history)
        if not answer:
            raise RuntimeError("LLM returned an empty answer")
    except Exception:
        answer = _extractive_answer(query, chunks)
        generation_mode = "extractive_fallback"

    return {
        "answer": answer,
        "sources": chunks,
        "retrieval_source": chunks[0].get("source", "hybrid"),
        "generation_mode": generation_mode,
        "retrieval_query": retrieval_query,
    }


if __name__ == "__main__":
    for question in (
        "Shopee hỗ trợ những phương thức thanh toán nào?",
        "Thời hạn trả hàng là bao lâu?",
    ):
        response = generate_with_citation(question)
        print(f"\nQ: {question}\nA: {response['answer']}")
