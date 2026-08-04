"""
RAG Chatbot — E-commerce Support (Starter Template)
Streamlit app kết nối RAG Retrieval (Task 9) và Generation (Task 10).

Chạy:
    streamlit run app.py
"""

import os
import sys
from pathlib import Path

import streamlit as st

# Thêm project root vào sys.path để import các task từ src/
PROJECT_ROOT = Path(__file__).parent
sys.path.insert(0, str(PROJECT_ROOT))

# src.config loads .env from the project root, independent of the launch cwd.
from src import config as _config  # noqa: E402,F401

# =============================================================================
# PAGE CONFIG
# =============================================================================

st.set_page_config(
    page_title="E-commerce Support RAG Chatbot",
    page_icon="🛒",
    layout="wide",
    initial_sidebar_state="expanded",
)

# =============================================================================
# SIDEBAR — INFO & SETTINGS
# =============================================================================

with st.sidebar:
    st.title("🛒 E-commerce Support RAG")
    st.caption("Trợ lý hỏi đáp về chính sách thương mại điện tử và hỗ trợ khách hàng (đổi trả, thanh toán, bảo mật, người bán)")

    st.divider()

    st.subheader("💡 Câu hỏi gợi ý")
    suggestions = [
        "Thời hạn yêu cầu trả hàng/hoàn tiền là bao lâu?",
        "Shopee hỗ trợ những phương thức thanh toán nào?",
        "Làm sao để đổi phương thức thanh toán đơn hàng?",
        "Quy định về đăng bán sản phẩm cho người bán?",
        "Cách mua hàng trên Shopee của quốc gia khác?",
        "Đơn hàng Quốc tế thường giao trong bao lâu?",
    ]
    for s in suggestions:
        if st.button(s, use_container_width=True, key=f"sug_{s[:20]}"):
            st.session_state["pending_query"] = s

    st.divider()
    st.subheader("⚙️ Thiết lập")
    top_k = st.slider("Số chunks retrieval (top_k)", 3, 10, 5)
    if st.button("🗑️ Xóa hội thoại", use_container_width=True):
        st.session_state["messages"] = []
        st.session_state["pending_query"] = None
        st.rerun()

    llm_ready = bool(os.getenv("OPENROUTER_API_KEY") or os.getenv("OPENAI_API_KEY"))
    st.caption(
        "LLM API: đã cấu hình" if llm_ready else "LLM API: chưa cấu hình (dùng trả lời trích xuất)"
    )

    st.divider()
    st.caption("**Kiến trúc hệ thống:**")
    st.caption("Semantic + BM25 → Intent routing → RRF + Qwen rerank → Evidence gate/PageIndex → Cited answer")

# =============================================================================
# SESSION STATE
# =============================================================================

if "messages" not in st.session_state:
    st.session_state.messages = []
if "pending_query" not in st.session_state:
    st.session_state.pending_query = None

# =============================================================================
# MAIN CHAT AREA
# =============================================================================

st.title("🛒 E-commerce Support RAG Chatbot")
st.caption("Hệ thống hỏi đáp chính sách e-commerce và trợ giúp khách hàng")

# Hiển thị lịch sử chat
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if msg["role"] == "assistant" and "sources" in msg and msg["sources"]:
            with st.expander(f"📚 Nguồn tham khảo ({len(msg['sources'])} chunks)"):
                for i, src in enumerate(msg["sources"], 1):
                    meta = src.get("metadata", {})
                    source_name = meta.get("source", "Unknown")
                    doc_type = meta.get("type", "unknown")
                    score = src.get("score", 0)
                    evidence = float(meta.get("evidence_score", 0) or 0)
                    st.markdown(
                        f"**[{i}] {source_name}** `{doc_type}` | "
                        f"score: `{score:.4f}` | evidence: `{evidence:.3f}`"
                    )
                    st.caption(
                        f"Topic: {meta.get('topic', 'N/A')} · "
                        f"Route: {meta.get('retrieval_route', src.get('source', 'N/A'))} · "
                        f"Reranker: {meta.get('reranker', 'N/A')}"
                    )
                    if meta.get("reranker_fallback_reason"):
                        st.caption(f"Reranker fallback: {meta['reranker_fallback_reason']}")
                    if meta.get("source_url"):
                        st.markdown(f"[Mở nguồn gốc]({meta['source_url']})")
                    st.text(src.get("content", "")[:300] + "...")
                    st.divider()

# =============================================================================
# QUERY HANDLING
# =============================================================================

user_input = st.chat_input("Nhập câu hỏi của bạn về chính sách/hỗ trợ e-commerce...")
query = user_input or st.session_state.pending_query

if query:
    st.session_state.pending_query = None

    # Hiển thị câu hỏi của user
    st.session_state.messages.append({"role": "user", "content": query})
    with st.chat_message("user"):
        st.markdown(query)

    # Sinh câu trả lời từ RAG Pipeline
    with st.chat_message("assistant"):
        with st.spinner("Đang tìm kiếm tài liệu và tổng hợp câu trả lời..."):
            try:
                from src.task10_generation import generate_with_citation
                # Không đưa lại câu hỏi vừa append; history chỉ gồm các lượt trước.
                history = st.session_state.messages[:-1]
                response = generate_with_citation(
                    query,
                    top_k=top_k,
                    chat_history=history,
                )
                answer = response.get("answer", "Chưa thể trả lời.")
                sources = response.get("sources", [])
                generation_mode = response.get("generation_mode", "unknown")
                retrieval_source = response.get("retrieval_source", "none")

            except Exception as e:
                answer = f"❌ **Lỗi khi chạy RAG Pipeline:** {e}"
                sources = []

            st.markdown(answer)
            if sources:
                st.caption(f"Retrieval: {retrieval_source} · Generation: {generation_mode}")

            if sources:
                with st.expander(f"📚 Nguồn tham khảo ({len(sources)} chunks)"):
                    for i, src in enumerate(sources, 1):
                        meta = src.get("metadata", {})
                        source_name = meta.get("source", "Unknown")
                        doc_type = meta.get("type", "unknown")
                        score = src.get("score", 0)
                        evidence = float(meta.get("evidence_score", 0) or 0)
                        st.markdown(
                            f"**[{i}] {source_name}** `{doc_type}` | "
                            f"score: `{score:.4f}` | evidence: `{evidence:.3f}`"
                        )
                        st.caption(
                            f"Topic: {meta.get('topic', 'N/A')} · "
                            f"Route: {meta.get('retrieval_route', src.get('source', 'N/A'))} · "
                            f"Reranker: {meta.get('reranker', 'N/A')}"
                        )
                        if meta.get("reranker_fallback_reason"):
                            st.caption(f"Reranker fallback: {meta['reranker_fallback_reason']}")
                        if meta.get("source_url"):
                            st.markdown(f"[Mở nguồn gốc]({meta['source_url']})")
                        st.text(src.get("content", "")[:300] + "...")
                        st.divider()

    st.session_state.messages.append({
        "role": "assistant",
        "content": answer,
        "sources": sources,
    })
