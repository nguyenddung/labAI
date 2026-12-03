"""
🤖 CẤP ĐỘ 1: RULE-BASED BOT (Chatbot dựa trên luật if/else cố định)
Khớp từ khóa (keyword matching) với câu trả lời sẵn có. Không sử dụng LLM.
"""

def rule_based_bot(user_input: str) -> str:
    text = user_input.lower()
    if "chào" in text or "hi" in text or "hello" in text:
        return "Xin chào! Tôi là Rule-Based Bot (Cấp độ 1). Tôi có thể giúp gì cho bạn?"
    elif "tương thích" in text or "hợp nhau" in text:
        return "Tôi là bot luật cố định: hãy thử trò chuyện về sở thích chung và tôn trọng phản hồi của nhau."
    elif "nhắn" in text or "mở đầu" in text:
        return "Bạn có thể bắt đầu bằng một câu hỏi mở, không tạo áp lực cho người nhận."
    elif "theo dõi" in text or "bí mật" in text:
        return "Tôi không hỗ trợ theo dõi hay thu thập dữ liệu riêng tư của người khác."
    else:
        return "Xin lỗi, câu hỏi của bạn nằm ngoài tập luật (keywords) được cài đặt sẵn!"

if __name__ == "__main__":
    print("=== DEMO CẤP ĐỘ 1: RULE-BASED BOT ===")
    test_queries = ["Chào bạn", "An và Bình có hợp nhau không?", "Hãy theo dõi bí mật Chi"]
    for q in test_queries:
        print(f"User: {q}")
        print(f"Bot : {rule_based_bot(q)}\n")
