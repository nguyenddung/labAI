"""
🤖 CẤP ĐỘ 2: LLM CHATBOT (Baseline Chatbot không có Tool)
Dùng LLM sinh câu trả lời tự nhiên mượt mà, nhưng không thể truy cập hồ sơ demo hay công cụ tính điểm.
"""

CHATBOT_BASELINE_PROMPT = """Bạn là Cupid Chatbot thân thiện.
Hãy trả lời dựa trên kiến thức có sẵn và khuyến khích giao tiếp lành mạnh.
Không khẳng định có thể dự đoán tình yêu hoặc truy cập dữ liệu cá nhân.
"""

def llm_chatbot(user_input: str) -> str:
    text = user_input.lower()
    if "độ tương thích" in text or "hợp nhau" in text:
        return "🤖 [LLM Chatbot]: Tôi có thể gợi ý cách giao tiếp, nhưng không có quyền truy cập hồ sơ demo để tính điểm tương thích cụ thể."
    else:
        return f"🤖 [LLM Chatbot]: Rất vui được hỗ trợ bạn về câu hỏi '{user_input}'!"

if __name__ == "__main__":
    print("=== DEMO CẤP ĐỘ 2: LLM CHATBOT BASELINE ===")
    q = "An và Bình có hợp nhau không?"
    print(f"User: {q}")
    print(f"Bot : {llm_chatbot(q)}")
