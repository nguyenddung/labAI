"""Safe, fictional data tools for the Cupid compatibility assistant."""

from __future__ import annotations

from typing import Callable


PROFILES = {
    "an": {"name": "An", "interests": ["đọc sách", "cà phê", "du lịch"], "values": ["chân thành", "tôn trọng"], "style": "trầm tĩnh, thích trò chuyện sâu"},
    "binh": {"name": "Bình", "interests": ["du lịch", "âm nhạc", "cà phê"], "values": ["tôn trọng", "hài hước"], "style": "cởi mở, chủ động"},
    "chi": {"name": "Chi", "interests": ["nấu ăn", "phim ảnh", "chạy bộ"], "values": ["độc lập", "chân thành"], "style": "năng động, thẳng thắn"},
}


def _find_profile(profile_name: str) -> dict[str, object] | None:
    if not isinstance(profile_name, str) or not profile_name.strip():
        return None
    normalized_name = profile_name.casefold().strip()
    return next(
        (
            profile
            for key, profile in PROFILES.items()
            if key == normalized_name or profile["name"].casefold() == normalized_name
        ),
        None,
    )


def get_profile(profile_name: str) -> str:
    """Return non-sensitive fictional profile data for a supported demo name."""
    if not isinstance(profile_name, str) or not profile_name.strip():
        return "LỖI TOOL get_profile: profile_name phải là chuỗi không rỗng."
    profile = _find_profile(profile_name)
    if not profile:
        return f"LỖI TOOL get_profile: không có hồ sơ demo cho '{profile_name}'."
    return (f"Hồ sơ {profile['name']}: sở thích {', '.join(profile['interests'])}; "
            f"giá trị {', '.join(profile['values'])}; phong cách {profile['style']}.")


def calculate_compatibility(profile_a: str, profile_b: str) -> str:
    """Compare fictional profiles using shared interests and values, not a prediction."""
    first, second = _find_profile(profile_a), _find_profile(profile_b)
    if not first or not second:
        return "LỖI TOOL calculate_compatibility: một hoặc cả hai hồ sơ demo không tồn tại."
    if first["name"] == second["name"]:
        return "LỖI TOOL calculate_compatibility: cần chọn hai hồ sơ khác nhau."
    shared_interests = sorted(set(first["interests"]) & set(second["interests"]))
    shared_values = sorted(set(first["values"]) & set(second["values"]))
    score = min(90, 45 + 15 * len(shared_interests) + 20 * len(shared_values))
    return (f"Độ tương thích tham khảo: {score}/100; sở thích chung: "
            f"{', '.join(shared_interests) or 'chưa thấy'}; giá trị chung: {', '.join(shared_values) or 'chưa thấy'}. "
            "Điểm số chỉ dùng để mở đầu cuộc trò chuyện, không dự đoán kết quả mối quan hệ.")


def get_conversation_tip(profile_a: str, profile_b: str) -> str:
    """Suggest one consent-respecting icebreaker based on fictional common interests."""
    first, second = _find_profile(profile_a), _find_profile(profile_b)
    if not first or not second:
        return "LỖI TOOL get_conversation_tip: một hoặc cả hai hồ sơ demo không tồn tại."
    shared = sorted(set(first["interests"]) & set(second["interests"]))
    topic = shared[0] if shared else "một hoạt động cả hai đều muốn thử"
    return f"Gợi ý mở đầu: “Mình thấy cả hai có hứng thú với {topic}. Bạn thích điều gì nhất ở chủ đề này?” Hãy tôn trọng nếu người kia không muốn tiếp tục trò chuyện."


AVAILABLE_TOOLS: dict[str, Callable[..., str]] = {
    "get_profile": get_profile,
    "calculate_compatibility": calculate_compatibility,
    "get_conversation_tip": get_conversation_tip,
}
