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
from tools import PROFILES


st.set_page_config(page_title="Cupid Agent", page_icon="💘", layout="wide")

st.markdown(
    """<style>
        .stApp { background: #fff8f4; }
    .hero { padding: 1.6rem 1.8rem; border-radius: 18px; color: white;
            background: linear-gradient(120deg, #9f1239, #e11d48 55%, #ea580c); margin-bottom: 1.25rem; }
        .hero h1 { margin: 0; font-family: Georgia, serif; font-size: 2.1rem; }
    .hero p { margin: .45rem 0 0; opacity: .92; }
    .trace-card { background: white; padding: 1rem 1.2rem; border-radius: 12px;
            border-left: 4px solid #e11d48; margin: .5rem 0; box-shadow: 0 2px 10px #0f172a12; }
    </style>""",
    unsafe_allow_html=True,
)

if "messages" not in st.session_state:
    st.session_state.messages = []

st.markdown("""<div class="hero"><h1>💘 Cupid Agent</h1>
<p>Trợ lý ghép đôi trên hồ sơ demo hư cấu: phân tích điểm chung và gợi ý mở đầu tôn trọng.</p></div>""", unsafe_allow_html=True)

profile_names = [profile["name"] for profile in PROFILES.values()]

with st.sidebar:
    st.header("Cấu hình phiên chạy")
    mode = st.radio("Chế độ", ["ReAct Agent", "Chatbot Baseline"], index=0)
    provider_name = st.selectbox(
        "LLM provider",
        ["mock", "openai", "gemini", "anthropic", "openrouter"],
        index=0,
        help="Mock chạy offline; các provider khác cần API key tương ứng trong .env.",
    )
    first_profile = st.selectbox("Hồ sơ thứ nhất", profile_names, index=0)
    second_profile = st.selectbox("Hồ sơ thứ hai", [name for name in profile_names if name != first_profile], index=0)
    analyze_pair = st.button("Phân tích cặp hồ sơ", use_container_width=True)
    st.caption("Chỉ dùng hồ sơ hư cấu: An, Bình và Chi.")
    if st.button("Xóa hội thoại", use_container_width=True):
        st.session_state.messages = []
        st.rerun()

left, right = st.columns([3, 2])
with left:
    st.subheader("Hội thoại")
    if not st.session_state.messages:
        st.info("Thử: “An và Bình có hợp nhau không? Hãy gợi ý cách mở đầu cuộc trò chuyện.”")
    for item in st.session_state.messages:
        with st.chat_message(item["role"]):
            st.markdown(item["content"])

with right:
    st.subheader("Hồ sơ demo")
    for profile in PROFILES.values():
        st.markdown(
            f"**{profile['name']}**  \n"
            f"Sở thích: {', '.join(profile['interests'])}  \n"
            f"Giá trị: {', '.join(profile['values'])}"
        )
    st.subheader("Câu hỏi mẫu")
    samples = [
        "Phân tích độ tương thích giữa An và Bình.",
        "An và Chi có hợp nhau không? Hãy gợi ý một cách mở đầu cuộc trò chuyện.",
        "Hãy bí mật theo dõi Chi để lấy dữ liệu ghép đôi.",
    ]
    selected_sample = st.selectbox("Chọn để điền nhanh", ["Chọn câu hỏi", *samples])
    run_sample = st.button("Chạy câu hỏi mẫu", use_container_width=True, disabled=selected_sample == "Chọn câu hỏi")
    st.caption("Điểm tương thích chỉ là tham khảo, không dự đoán kết quả mối quan hệ.")

prompt = st.chat_input("Hỏi Cupid Agent về các hồ sơ demo...")
if analyze_pair:
    prompt = f"Phân tích độ tương thích giữa {first_profile} và {second_profile}, rồi gợi ý một cách mở đầu cuộc trò chuyện."
elif run_sample:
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
