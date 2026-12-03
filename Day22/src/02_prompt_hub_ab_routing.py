"""
Bước 2 — Prompt Hub & A/B Routing
===================================
NHIỆM VỤ:
  1. Viết 2 system prompt khác nhau (V1: ngắn gọn, V2: có cấu trúc)
  2. Push cả 2 lên LangSmith Prompt Hub qua client.push_prompt()
  3. Pull lại từ Hub qua client.pull_prompt()
  4. Implement A/B routing tất định: hash(request_id) % 2 → V1 hoặc V2
  5. Chạy 50 câu hỏi qua router → ≥ 50 LangSmith traces nữa

DELIVERABLE: 2 prompt version hiển thị trong Prompt Hub trên https://smith.langchain.com
"""
import sys
import hashlib
import os
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import config  # ⚠️ phải import trước LangChain

from langchain_core.output_parsers import StrOutputParser
from langchain_core.tracers.langchain import wait_for_all_tracers
from langsmith import Client, traceable

from utils.llm_factory import get_llm, get_embeddings
from utils.data_loader import load_knowledge_base, split_text, build_vectorstore
from qa_pairs import SAMPLE_QUESTIONS
from prompt_versions import SYSTEM_V1, SYSTEM_V2, PROMPT_V1, PROMPT_V2


# ── 1. Tên Prompt trên Hub ─────────────────────────────────────────────────
PROMPT_V1_NAME = os.getenv(
    "LANGSMITH_PROMPT_V1_NAME", f"{config.LANGSMITH_PROJECT}-rag-prompt-v1"
)
PROMPT_V2_NAME = os.getenv(
    "LANGSMITH_PROMPT_V2_NAME", f"{config.LANGSMITH_PROJECT}-rag-prompt-v2"
)


# ── 2. Hai prompt templates ───────────────────────────────────────────────
# Được import từ prompt_versions.py để Bước 2 và Bước 3 luôn dùng đúng cùng
# một nội dung prompt. Cả hai template đều chứa biến {context}.


# ── 3. Push Prompts lên Prompt Hub ─────────────────────────────────────────
def push_prompts_to_hub(client: Client) -> dict:
    """
    Upload cả 2 prompt templates lên LangSmith Prompt Hub.
    Gợi ý: client.push_prompt(name, object=template, description="...")
    """
    pushed = {}
    definitions = (
        (PROMPT_V1_NAME, PROMPT_V1, "V1 - concise and friendly"),
        (PROMPT_V2_NAME, PROMPT_V2, "V2 - structured expert analysis"),
    )
    for name, template, description in definitions:
        try:
            pushed[name] = client.push_prompt(
                name,
                object=template,
                description=description,
            )
            print(f"✅ Đã push '{name}' → {pushed[name]}")
        except Exception as exc:
            pushed[name] = None
            print(f"⚠️  Không thể push '{name}': {exc}")
    return pushed


# ── 4. Pull Prompts từ Prompt Hub ──────────────────────────────────────────
def pull_prompts_from_hub(client: Client, allow_local_fallback: bool = False) -> dict:
    """
    Tải 2 prompt từ LangSmith Prompt Hub.
    Chỉ fallback về template local khi `allow_local_fallback=True`.
    Luồng `main()` giữ mặc định strict vì rubric bắt buộc pull thật từ Hub.

    Gợi ý: client.pull_prompt(name) → ChatPromptTemplate

    Trả về: {name: ChatPromptTemplate}
    """
    prompts = {}

    definitions = (
        (PROMPT_V1_NAME, PROMPT_V1),
        (PROMPT_V2_NAME, PROMPT_V2),
    )
    for name, local_template in definitions:
        try:
            prompts[name] = client.pull_prompt(name)
            print(f"↓ Đã pull '{name}' từ Hub")
        except Exception as exc:
            if not allow_local_fallback:
                raise RuntimeError(
                    f"Không pull được prompt '{name}' từ LangSmith Hub. "
                    "Bước 2 bắt buộc dùng prompt đã pull từ Hub."
                ) from exc
            prompts[name] = local_template
            print(f"ℹ️  Dùng local fallback cho '{name}': {exc}")

    return prompts


# ── 5. A/B Routing tất định ────────────────────────────────────────────────
def get_prompt_version(request_id: str) -> str:
    """
    Xác định prompt version dựa trên MD5 hash của request_id.

    Quy tắc: hash chẵn → PROMPT_V1_NAME | hash lẻ → PROMPT_V2_NAME
    TÍNH CHẤT: cùng request_id LUÔN cho cùng kết quả (deterministic).

    Gợi ý:
        hash_int = int(hashlib.md5(request_id.encode()).hexdigest(), 16)
        return PROMPT_V1_NAME if hash_int % 2 == 0 else PROMPT_V2_NAME
    """
    if not request_id:
        raise ValueError("request_id không được để trống")
    hash_int = int(hashlib.md5(request_id.encode("utf-8")).hexdigest(), 16)
    return PROMPT_V1_NAME if hash_int % 2 == 0 else PROMPT_V2_NAME


# ── 6. Traced A/B Query ────────────────────────────────────────────────────
def _trace_ab_inputs(inputs: dict) -> dict:
    """Không serialize retriever/LLM/prompt; chỉ trace input A/B tối thiểu."""
    return {
        "question": inputs.get("question", ""),
        "version": inputs.get("version", ""),
    }


@traceable(
    name="ab-rag-query",
    tags=["ab-test", "step2"],
    process_inputs=_trace_ab_inputs,
)
def ask_ab(retriever, llm, prompt, question: str, version: str) -> dict:
    """
    Chạy RAG chain với prompt version được chọn bởi router.

    Bước:
      a) Retrieve top-3 docs từ retriever
      b) Ghép page_content thành context string
      c) Chạy (prompt | llm | StrOutputParser()).invoke({"context": ..., "question": ...})
      d) Trả về {"question": ..., "answer": ..., "version": ...}
    """
    docs = retriever.invoke(question)
    contexts = [doc.page_content for doc in docs]
    context = "\n\n".join(contexts)
    answer = (prompt | llm | StrOutputParser()).invoke(
        {"context": context, "question": question}
    )
    return {
        "question": question,
        "answer": answer,
        "version": version,
        "contexts": contexts,
    }


# ── 7. Setup Vectorstore (tái sử dụng logic Bước 1) ───────────────────────
def setup_vectorstore():
    embeddings  = get_embeddings()
    text        = load_knowledge_base()
    chunks      = split_text(text)
    return build_vectorstore(chunks, embeddings)


# ── 8. Main ────────────────────────────────────────────────────────────────
def main():
    print("=" * 60)
    print("  Bước 2: Prompt Hub & A/B Routing")
    print("=" * 60)

    if not config.validate():
        sys.exit(1)

    if PROMPT_V1_NAME == PROMPT_V2_NAME:
        raise ValueError("Tên prompt V1 và V2 phải khác nhau")
    if PROMPT_V1_NAME.startswith("your-name") or PROMPT_V2_NAME.startswith("your-name"):
        raise ValueError(
            "Hãy đổi 'your-name' trong LANGSMITH_PROMPT_V1_NAME/V2_NAME "
            "để tên Prompt Hub là duy nhất."
        )

    client = Client(
        api_key=config.LANGSMITH_API_KEY,
        api_url=config.LANGSMITH_ENDPOINT,
    )

    # Push cả 2 prompt trước, sau đó bắt buộc pull lại từ Hub.
    pushed = push_prompts_to_hub(client)
    failed_pushes = [name for name, url in pushed.items() if not url]
    if failed_pushes:
        raise RuntimeError(
            "Không push được đầy đủ prompt hiện tại lên Hub: "
            + ", ".join(failed_pushes)
        )

    prompts = pull_prompts_from_hub(client)

    # Tạo vectorstore, retriever và LLM
    vectorstore = setup_vectorstore()
    retriever   = vectorstore.as_retriever(search_kwargs={"k": 3})
    llm         = get_llm()

    # Chạy A/B routing cho tất cả câu hỏi
    v1_count, v2_count = 0, 0
    for i, question in enumerate(SAMPLE_QUESTIONS):
        request_id  = f"req-{i:04d}"

        version_key = get_prompt_version(request_id)
        version_tag = "v1" if version_key == PROMPT_V1_NAME else "v2"
        prompt      = prompts[version_key]

        result = ask_ab(retriever, llm, prompt, question, version_tag)

        if version_tag == "v1":
            v1_count += 1
        else:
            v2_count += 1
        print(f"[{i+1:02d}] [prompt-{version_tag}] {question[:55]}...")
        print(f"     A: {result['answer'][:100]}\n")

    print(f"\n📊 Routing: V1={v1_count} câu | V2={v2_count} câu | Tổng={len(SAMPLE_QUESTIONS)}")
    if not v1_count or not v2_count:
        raise RuntimeError("A/B routing phải đưa câu hỏi đến cả V1 và V2")
    wait_for_all_tracers()
    print("✅ Bước 2 đã chạy xong. Hãy xác nhận Prompt Hub và traces trên LangSmith.")


if __name__ == "__main__":
    main()
