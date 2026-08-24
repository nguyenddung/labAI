"""
Tải cấu hình từ file .env và thiết lập biến môi trường LangSmith.

⚠️  Import module này TRƯỚC KHI import bất kỳ thư viện LangChain nào.
    config.py tự động set LANGCHAIN_* vào os.environ khi được import.
"""
import os
import sys
from pathlib import Path
from dotenv import load_dotenv
from utils.console import configure_utf8_output

configure_utf8_output()

# Tải .env từ thư mục gốc của project (Lab/)
_root = Path(__file__).parent.parent
load_dotenv(_root / ".env")


def _first_env(*names: str, default: str = "") -> str:
    """Lấy biến môi trường đầu tiên có giá trị trong danh sách aliases."""
    for name in names:
        value = os.getenv(name)
        if value:
            return value
    return default


# ── LangSmith — PHẢI set trước khi import LangChain ──────────────────────
# LangSmith hiện dùng tiền tố LANGSMITH_ trong tài liệu mới, còn một số bản
# LangChain/lab cũ dùng LANGCHAIN_. Hỗ trợ cả hai để README và SDK nhất quán.
_LANGSMITH_TRACING_RAW = _first_env(
    "LANGSMITH_TRACING", "LANGCHAIN_TRACING_V2", default="true"
)
LANGSMITH_TRACING = (
    "true"
    if _LANGSMITH_TRACING_RAW.strip().lower() in {"1", "true", "yes", "on"}
    else "false"
)
LANGSMITH_API_KEY = _first_env("LANGSMITH_API_KEY", "LANGCHAIN_API_KEY")
LANGSMITH_PROJECT = _first_env(
    "LANGSMITH_PROJECT", "LANGCHAIN_PROJECT", default="day22-lab"
)
LANGSMITH_ENDPOINT = _first_env(
    "LANGSMITH_ENDPOINT",
    "LANGCHAIN_ENDPOINT",
    default="https://api.smith.langchain.com",
)

os.environ["LANGSMITH_TRACING"] = LANGSMITH_TRACING
os.environ["LANGCHAIN_TRACING_V2"] = LANGSMITH_TRACING
os.environ["LANGSMITH_PROJECT"] = LANGSMITH_PROJECT
os.environ["LANGCHAIN_PROJECT"] = LANGSMITH_PROJECT
os.environ["LANGSMITH_ENDPOINT"] = LANGSMITH_ENDPOINT
os.environ["LANGCHAIN_ENDPOINT"] = LANGSMITH_ENDPOINT
if LANGSMITH_API_KEY:
    os.environ["LANGSMITH_API_KEY"] = LANGSMITH_API_KEY
    os.environ["LANGCHAIN_API_KEY"] = LANGSMITH_API_KEY

# RAGAS không cần gửi analytics để chấm lab; giữ dữ liệu đánh giá trong tiến trình.
os.environ.setdefault("RAGAS_DO_NOT_TRACK", "true")

# ── Provider mặc định ─────────────────────────────────────────────────────
# Đổi giá trị PROVIDER trong .env: openai | gemini | anthropic | ollama | openrouter
PROVIDER = os.getenv("PROVIDER", "openai").lower()

# Anthropic không cung cấp embedding và lab không phụ thuộc embedding của
# OpenRouter. Có thể chọn provider embedding riêng trong .env.
EMBEDDING_PROVIDER = os.getenv(
    "EMBEDDING_PROVIDER",
    PROVIDER if PROVIDER in {"openai", "gemini", "ollama"} else "openai",
).lower()

# ── OpenAI ────────────────────────────────────────────────────────────────
OPENAI_API_KEY         = os.getenv("OPENAI_API_KEY", "")
OPENAI_BASE_URL        = os.getenv("OPENAI_BASE_URL", "")   # để trống nếu dùng OpenAI chính thức
OPENAI_MODEL           = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
OPENAI_EMBEDDING_MODEL = os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small")

# ── Google Gemini ─────────────────────────────────────────────────────────
GOOGLE_API_KEY          = os.getenv("GOOGLE_API_KEY", "")
GEMINI_MODEL            = os.getenv("GEMINI_MODEL", "gemini-3.6-flash")
GEMINI_EMBEDDING_MODEL  = os.getenv("GEMINI_EMBEDDING_MODEL", "models/gemini-embedding-001")

# ── Anthropic ─────────────────────────────────────────────────────────────
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
ANTHROPIC_MODEL   = os.getenv("ANTHROPIC_MODEL", "claude-haiku-4-5-20251001")

# ── Ollama (local, không cần API key) ────────────────────────────────────
OLLAMA_BASE_URL         = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
OLLAMA_MODEL            = os.getenv("OLLAMA_MODEL", "llama3.1")
OLLAMA_EMBEDDING_MODEL  = os.getenv("OLLAMA_EMBEDDING_MODEL", "nomic-embed-text")

# ── OpenRouter ────────────────────────────────────────────────────────────
OPENROUTER_API_KEY  = os.getenv("OPENROUTER_API_KEY", "")
OPENROUTER_MODEL    = os.getenv("OPENROUTER_MODEL", "openai/gpt-4o-mini")
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"

SUPPORTED_LLM_PROVIDERS = {"openai", "gemini", "anthropic", "ollama", "openrouter"}
SUPPORTED_EMBEDDING_PROVIDERS = {"openai", "gemini", "ollama"}


def _is_configured(value: str) -> bool:
    """Loại cả giá trị rỗng lẫn placeholder còn sót từ .env.example."""
    normalized = value.strip().lower()
    return bool(normalized) and not normalized.startswith(("your_", "replace_", "<"))


def validate(require_langsmith: bool = True) -> bool:
    """
    Kiểm tra các biến môi trường bắt buộc đã được cấu hình.
    Trả về True nếu hợp lệ, False nếu thiếu.
    """
    missing = []

    if require_langsmith and not _is_configured(LANGSMITH_API_KEY):
        missing.append("LANGSMITH_API_KEY (hoặc LANGCHAIN_API_KEY)")

    if PROVIDER not in SUPPORTED_LLM_PROVIDERS:
        missing.append(
            f"PROVIDER hợp lệ ({', '.join(sorted(SUPPORTED_LLM_PROVIDERS))})"
        )
    elif PROVIDER == "openai" and not _is_configured(OPENAI_API_KEY):
        missing.append("OPENAI_API_KEY")
    elif PROVIDER == "gemini" and not _is_configured(GOOGLE_API_KEY):
        missing.append("GOOGLE_API_KEY")
    elif PROVIDER == "anthropic" and not _is_configured(ANTHROPIC_API_KEY):
        missing.append("ANTHROPIC_API_KEY")
    elif PROVIDER == "openrouter" and not _is_configured(OPENROUTER_API_KEY):
        missing.append("OPENROUTER_API_KEY")
    # Ollama: không cần API key

    if EMBEDDING_PROVIDER not in SUPPORTED_EMBEDDING_PROVIDERS:
        missing.append(
            "EMBEDDING_PROVIDER hợp lệ "
            f"({', '.join(sorted(SUPPORTED_EMBEDDING_PROVIDERS))})"
        )
    elif EMBEDDING_PROVIDER == "openai" and not _is_configured(OPENAI_API_KEY):
        if "OPENAI_API_KEY" not in missing:
            missing.append("OPENAI_API_KEY (cho embeddings)")
    elif EMBEDDING_PROVIDER == "gemini" and not _is_configured(GOOGLE_API_KEY):
        if "GOOGLE_API_KEY" not in missing:
            missing.append("GOOGLE_API_KEY (cho embeddings)")

    if require_langsmith and LANGSMITH_TRACING != "true":
        missing.append("LANGSMITH_TRACING=true (hoặc LANGCHAIN_TRACING_V2=true)")

    if missing:
        print("⚠️  Thiếu biến môi trường:")
        for m in missing:
            print(f"   - {m}")
        print("   Hãy kiểm tra file .env của bạn (xem .env.example để biết thêm).")
        return False

    print(
        f"✅ Config OK  |  LLM: {PROVIDER.upper()}  |  "
        f"Embeddings: {EMBEDDING_PROVIDER.upper()}  |  Project: {LANGSMITH_PROJECT}"
    )
    return True


if __name__ == "__main__":
    sys.exit(0 if validate() else 1)
