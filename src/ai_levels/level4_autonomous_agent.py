"""
🚀 CẤP ĐỘ 4: AUTONOMOUS AGENT (Agent tự chủ với Planning & Memory)
Tự chia nhỏ mục tiêu phức tạp thành nhiều bước, duy trì bộ nhớ (Memory) và tự đánh giá tiến độ.
"""

class AutonomousGoalAgent:
    def __init__(self, goal: str, max_steps: int = 4):
        self.goal = goal
        self.max_steps = max_steps
        self.memory = []  # Bộ nhớ lưu vết các bước đã thực hiện
        
    def execute(self):
        print(f"🚀 === Bắt đầu Autonomous Goal: {self.goal} ===")
        
        for step in range(1, self.max_steps + 1):
            print(f"\n--- Vòng lặp tự chủ Planning & Action (Step {step}/{self.max_steps}) ---")
            
            if step == 1:
                plan = "Bước 1: Kiểm tra hai hồ sơ demo có hợp lệ và khác nhau"
                action = "Call Tool: get_profile('An'), get_profile('Bình')"
                result = "Đã xác nhận hai hồ sơ demo hư cấu."
            elif step == 2:
                plan = "Bước 2: So sánh sở thích và giá trị chung"
                action = "Call Tool: calculate_compatibility('An', 'Bình')"
                result = "Điểm tham khảo 90/100, có sở thích và giá trị chung."
            elif step == 3:
                plan = "Bước 3: Đề xuất cách mở đầu tôn trọng đồng thuận"
                action = "Call Tool: get_conversation_tip('An', 'Bình')"
                result = "Đề xuất một câu hỏi mở về sở thích chung."
            else:
                print("🎯 [Goal Evaluation]: Mục tiêu đã hoàn thành 100%!")
                break
                
            self.memory.append({"step": step, "plan": plan, "result": result})
            print(f"📋 [Planning]: {plan}")
            print(f"🛠️ [Execution]: {action} ➔ {result}")
            print(f"💾 [Memory Saved]: Logged step {step} to memory.")

if __name__ == "__main__":
    agent = AutonomousGoalAgent("Phân tích tương thích tham khảo cho An và Bình")
    agent.execute()
