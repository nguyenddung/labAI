"""Safe demo tools exposed to the ReAct travel assistant."""

from typing import Callable


def get_weather(location: str) -> str:
    """Return demo weather data without raising on unsupported locations."""
    if not isinstance(location, str) or not location.strip():
        return "LỖI TOOL get_weather: location phải là chuỗi không rỗng."
    data = {
        "hà nội": "Thời tiết Hà Nội: 28°C, nắng nhẹ, độ ẩm 65%.",
        "ha noi": "Thời tiết Hà Nội: 28°C, nắng nhẹ, độ ẩm 65%.",
        "tp.hcm": "Thời tiết TP.HCM: 33°C, nắng nóng, có mây.",
        "hồ chí minh": "Thời tiết TP.HCM: 33°C, nắng nóng, có mây.",
        "hcm": "Thời tiết TP.HCM: 33°C, nắng nóng, có mây.",
        "đà nẵng": "Thời tiết Đà Nẵng: 30°C, gió nhẹ, mát mẻ.",
        "da nang": "Thời tiết Đà Nẵng: 30°C, gió nhẹ, mát mẻ.",
    }
    return data.get(location.casefold().strip(), f"LỖI TOOL get_weather: chưa có dữ liệu thời tiết cho '{location}'.")


def search_flights(origin: str, destination: str) -> str:
    """Return demo flight options while validating required arguments."""
    if not all(isinstance(x, str) and x.strip() for x in (origin, destination)):
        return "LỖI TOOL search_flights: origin và destination phải là chuỗi không rỗng."
    if origin.casefold().strip() == destination.casefold().strip():
        return "LỖI TOOL search_flights: điểm đi và điểm đến phải khác nhau."
    return (f"Chuyến bay từ {origin.strip()} -> {destination.strip()} ngày mai:\n"
            "1. VN123 (08:00) - 1.500.000 VNĐ (còn vé)\n"
            "2. VJ456 (14:30) - 1.200.000 VNĐ (còn vé)")


AVAILABLE_TOOLS: dict[str, Callable[..., str]] = {
    "get_weather": get_weather,
    "search_flights": search_flights,
}
