"""Streamlit UI for Lab 3: Chatbot vs ReAct Agent."""

from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

SRC_DIR = Path(__file__).resolve().parent / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from app import AgentResult, run_baseline_chatbot, run_react_agent
from providers import get_llm_provider


st.set_page_config(page_title="Chatbot vs ReAct Agent", page_icon="✈️", layout="wide")

st.markdown(
    """<style>
    .stApp { background: #f5f8fc; }
    .hero { padding: 1.6rem 1.8rem; border-radius: 18px; color: white;
      background: linear-gradient(120deg, #082f49, #0369a1 55%, #0ea5a4); margin-bottom: 1.25rem; }
    .hero h1 { margin: 0; font-size: 2.1rem; }
    .hero p { margin: .45rem 0 0; opacity: .92; }
    .trace-card { background: white; padding: 1rem 1.2rem; border-radius: 12px;
      border-left: 4px solid #0ea5a4; margin: .5rem 0; box-shadow: 0 2px 10px #0f172a12; }
    </style>""",
    unsafe_allow_html=True,
)

if "messages" not in st.session_state:
    st.session_state.messages = []

st.markdown("""<div class="hero"><h1>✈️ Travel Assistant Lab</h1>
<p>So sánh Chatbot Baseline với ReAct Agent: Thought → Action → Observation.</p></div>""", unsafe_allow_html=True)

with st.sidebar:
    st.header("Cấu hình phiên chạy")
    mode = st.radio("Chế độ", ["ReAct Agent", "Chatbot Baseline"], index=0)
    provider_name = st.selectbox("LLM provider", ["mock", "openai"], index=0, help="Mock chạy offline; OpenAI dùng OPENAI_API_KEY trong .env.")
    st.caption("Các tool demo: `get_weather`, `search_flights`")
    if st.button("Xóa hội thoại", use_container_width=True):
        st.session_state.messages = []
        st.rerun()

left, right = st.columns([3, 2])
with left:
    st.subheader("Hội thoại")
    if not st.session_state.messages:
        st.info("Thử: “Kiểm tra vé máy bay từ TP.HCM đi Hà Nội ngày mai và dự báo thời tiết ở Hà Nội.”")
    for item in st.session_state.messages:
        with st.chat_message(item["role"]):
            st.markdown(item["content"])

with right:
    st.subheader("Câu hỏi mẫu")
    samples = [
        "Thời tiết ở Hà Nội hôm nay thế nào và tôi nên mặc gì đi chơi?",
        "Kiểm tra vé máy bay từ TP.HCM đi Hà Nội ngày mai và dự báo thời tiết ở Hà Nội.",
        "Tra cứu thời tiết ở thành phố Atlantis ngày 32/13/2026.",
    ]
    selected_sample = st.selectbox("Chọn để điền nhanh", ["— Chọn câu hỏi —", *samples])
    run_sample = st.button("Chạy câu hỏi mẫu", use_container_width=True, disabled=selected_sample == "— Chọn câu hỏi —")
    st.markdown("**Điểm khác biệt**")
    st.write("Chatbot chỉ sinh câu trả lời. ReAct Agent tự chọn và gọi tool, sau đó hiển thị trace kiểm chứng.")

prompt = st.chat_input("Nhập câu hỏi của bạn…")
if run_sample:
    prompt = selected_sample

if prompt:
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    provider = get_llm_provider(provider_name)
    with st.chat_message("assistant"):
        with st.spinner("Đang xử lý..."):
            if mode == "ReAct Agent":
                result: AgentResult = run_react_agent(prompt, provider)
                answer = result.answer
            else:
                result = None
                answer = run_baseline_chatbot(prompt, provider)
        st.markdown(answer)
    st.session_state.messages.append({"role": "assistant", "content": answer})

    if result is not None:
        with right:
            st.subheader("ReAct Trace")
            for entry in result.trace:
                st.markdown(f'<div class="trace-card">{entry}</div>', unsafe_allow_html=True)
            if result.stopped_by_guardrail:
                st.warning("Guardrail đã kích hoạt để dừng phiên chạy an toàn.")
