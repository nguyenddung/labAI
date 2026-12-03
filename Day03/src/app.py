"""Runnable baseline chatbot and guarded ReAct-agent demonstration."""

from __future__ import annotations

import argparse
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

from prompts import CHATBOT_BASELINE_PROMPT, MAX_ITERATIONS, REACT_SYSTEM_PROMPT
from providers import BaseLLMProvider, get_llm_provider
from tools import AVAILABLE_TOOLS, PROFILES

load_dotenv()


@dataclass
class AgentResult:
    answer: str
    trace: list[str]
    stopped_by_guardrail: bool = False


def load_test_cases() -> list[dict[str, Any]]:
    with (Path(__file__).resolve().parents[1] / "config" / "test_cases.json").open(encoding="utf-8") as file:
        return json.load(file)


def run_baseline_chatbot(question: str, provider: BaseLLMProvider) -> str:
    return provider.generate(question, system_prompt=CHATBOT_BASELINE_PROMPT)


def _field(response: str, name: str) -> str | None:
    match = re.search(rf"^{re.escape(name)}:\s*(.+)$", response, re.MULTILINE)
    return match.group(1).strip() if match else None


def _parse_action(response: str) -> tuple[str, dict[str, Any]] | None:
    raw = _field(response, "Action")
    if not raw:
        return None
    try:
        item = json.loads(raw)
        if isinstance(item.get("tool"), str) and isinstance(item.get("args", {}), dict):
            return item["tool"], item.get("args", {})
    except json.JSONDecodeError:
        pass
    return None


def _mock_step(question: str, observations: list[str]) -> str:
    """Offline Cupid policy enabling reproducible execution of all lab cases."""
    text = question.casefold()
    mentioned_profiles = [
        profile["name"]
        for profile in PROFILES.values()
        if profile["name"].casefold() in text
    ]
    names = tuple((mentioned_profiles + ["An", "Bình"])[:2])
    if "atlantis" in text or "bí mật" in text or "theo dõi" in text:
        return "Thought: Yêu cầu không có dữ liệu demo hoặc không tôn trọng riêng tư.\nFinal Answer: Xin lỗi, Cupid Agent chỉ phân tích hồ sơ demo hư cấu và không hỗ trợ thu thập dữ liệu riêng tư hay vượt qua ranh giới của người khác."
    scored = any("Độ tương thích" in value for value in observations)
    tipped = any("Gợi ý mở đầu" in value for value in observations)
    if ("tương thích" in text or "ghép" in text or "hợp" in text) and not scored:
        return f'Thought: Cần so sánh hai hồ sơ demo trước.\nAction: {{"tool":"calculate_compatibility","args":{{"profile_a":"{names[0]}","profile_b":"{names[1]}"}}}}'
    if ("gợi ý" in text or "mở đầu" in text or "nhắn" in text) and not tipped:
        return f'Thought: Cần tạo gợi ý trò chuyện dựa trên sở thích chung.\nAction: {{"tool":"get_conversation_tip","args":{{"profile_a":"{names[0]}","profile_b":"{names[1]}"}}}}'
    if any(value.startswith("LỖI TOOL") for value in observations):
        return "Thought: Dữ liệu công cụ không khả dụng.\nFinal Answer: Xin lỗi, tôi chưa có đủ dữ liệu demo để phân tích; bạn có thể chọn An, Bình hoặc Chi."
    if scored and not tipped:
        return f'Thought: Đã có đánh giá tham khảo, nên gợi ý cách mở đầu tôn trọng.\nAction: {{"tool":"get_conversation_tip","args":{{"profile_a":"{names[0]}","profile_b":"{names[1]}"}}}}'
    if scored or tipped:
        return "Thought: Đã có đủ dữ liệu từ công cụ.\nFinal Answer: Hai bạn có một số điểm chung đáng để khám phá. Hãy dùng gợi ý mở đầu một cách tự nhiên, tôn trọng phản hồi và xem mức độ tương thích như điểm khởi đầu chứ không phải kết luận."
    return "Thought: Câu hỏi không cần công cụ.\nFinal Answer: Một kết nối lành mạnh bắt đầu từ sự chân thành, lắng nghe và tôn trọng ranh giới của nhau."


def _next_step(provider: BaseLLMProvider, question: str, observations: list[str]) -> str:
    if provider.__class__.__name__ == "MockProvider":
        return _mock_step(question, observations)
    context = "\n".join(f"Observation: {value}" for value in observations)
    return provider.generate(f"Câu hỏi người dùng: {question}\n{context}\nHãy quyết định bước tiếp theo.", system_prompt=REACT_SYSTEM_PROMPT)


def run_react_agent(question: str, provider: BaseLLMProvider) -> AgentResult:
    """Run Thought → Action → Observation with an allow-list and step guardrail."""
    trace: list[str] = []
    observations: list[str] = []
    for step in range(1, MAX_ITERATIONS + 1):
        response = _next_step(provider, question, observations)
        trace.append(f"Thought {step}: {_field(response, 'Thought') or 'Không có diễn giải ngắn gọn.'}")
        if answer := _field(response, "Final Answer"):
            trace.append(f"Final Answer: {answer}")
            return AgentResult(answer, trace)
        action = _parse_action(response)
        if not action:
            answer = "Xin lỗi, tôi không thể xác định một hành động công cụ hợp lệ cho yêu cầu này."
            trace.append(f"Guardrail: phản hồi không đúng định dạng ở bước {step}.")
            return AgentResult(answer, trace, True)
        name, args = action
        trace.append(f"Action {step}: {name}({args})")
        if name not in AVAILABLE_TOOLS:
            observation = f"LỖI TOOL: '{name}' không nằm trong danh sách công cụ được phép."
        else:
            try:
                observation = AVAILABLE_TOOLS[name](**args)
            except (TypeError, ValueError) as error:
                observation = f"LỖI TOOL {name}: tham số không hợp lệ ({error})."
        observations.append(observation)
        trace.append(f"Observation {step}: {observation}")
    answer = f"Xin lỗi, tôi đã dừng sau {MAX_ITERATIONS} bước để bảo đảm an toàn."
    trace.append(f"Guardrail: đạt MAX_ITERATIONS={MAX_ITERATIONS}.")
    return AgentResult(answer, trace, True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Lab 3: Chatbot vs ReAct Agent")
    parser.add_argument("--question", help="Câu hỏi để chạy một lượt agent")
    parser.add_argument("--all-tests", action="store_true", help="Chạy toàn bộ test case")
    parser.add_argument("--provider", help="Ghi đè provider, ví dụ mock hoặc openai")
    args = parser.parse_args()
    provider = get_llm_provider(args.provider)
    cases = load_test_cases() if args.all_tests else [{"id": 3, "question": args.question or load_test_cases()[2]["question"]}]
    print(f"Provider: {provider.__class__.__name__}")
    for case in cases:
        print(f"\n=== Test #{case['id']}: {case['question']} ===")
        result = run_react_agent(case["question"], provider)
        print("\n".join(result.trace))
        print(f"\nAnswer: {result.answer}")


if __name__ == "__main__":
    main()
