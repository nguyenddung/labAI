"""
🧠 CẤP ĐỘ 3: REACTIVE AGENT (ReAct Agent - Thought -> Action -> Observation)
Agent biết suy nghĩ, tự ra quyết định gọi tool hồ sơ demo và quan sát kết quả để trả lời.
"""

def calculate_compatibility(profile_a: str, profile_b: str) -> str:
    return f"Độ tương thích tham khảo của {profile_a} và {profile_b}: 90/100; cùng thích cà phê, du lịch và tôn trọng."


def get_conversation_tip(profile_a: str, profile_b: str) -> str:
    return f"Gợi ý cho {profile_a} và {profile_b}: hỏi về trải nghiệm cà phê đáng nhớ, rồi tôn trọng nếu người kia không muốn tiếp tục."

def reactive_agent_step(user_goal: str):
    print(f"🎯 Goal: {user_goal}")
    
    print("\n🧠 [Thought 1]: Cần so sánh điểm chung của hai hồ sơ demo trước.")
    print("🛠️ [Action 1] : calculate_compatibility('An', 'Bình')")
    obs1 = calculate_compatibility("An", "Bình")
    print(f"👁️ [Observation 1]: {obs1}")

    print("\n🧠 [Thought 2]: Cần một gợi ý mở đầu dựa trên điểm chung.")
    print("🛠️ [Action 2] : get_conversation_tip('An', 'Bình')")
    obs2 = get_conversation_tip("An", "Bình")
    print(f"👁️ [Observation 2]: {obs2}")
    print("🏁 [Final Answer]: Điểm số là tham khảo; hãy bắt đầu tự nhiên và tôn trọng phản hồi.")

if __name__ == "__main__":
    print("=== DEMO CẤP ĐỘ 3: REACTIVE AGENT (ReAct Loop) ===")
    reactive_agent_step("An và Bình có hợp nhau không? Hãy gợi ý một cách mở đầu.")
