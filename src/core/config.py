"""
Lab 11 — Configuration & API Key Setup
"""
import os


def setup_api_key():
    """Load Google API key from environment or prompt."""
    # If already in environment, honor it
    if "GOOGLE_API_KEY" in os.environ and os.environ.get("GOOGLE_API_KEY"):
        os.environ["GOOGLE_GENAI_USE_VERTEXAI"] = os.environ.get(
            "GOOGLE_GENAI_USE_VERTEXAI", "0"
        )
        print("API key loaded from environment.")
        return

    # Try to load from a .env file at the repo root (two levels above this file)
    from pathlib import Path

    env_path = Path(__file__).resolve().parents[2] / ".env"
    if env_path.exists():
        for line in env_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if "=" not in line:
                continue
            k, v = line.split("=", 1)
            k = k.strip()
            v = v.strip().strip('"').strip("'")
            if k and v and k not in os.environ:
                os.environ[k] = v

    # Do not prompt; just set vertex flag and report status
    os.environ["GOOGLE_GENAI_USE_VERTEXAI"] = os.environ.get(
        "GOOGLE_GENAI_USE_VERTEXAI", "0"
    )
    if "GOOGLE_API_KEY" in os.environ and os.environ.get("GOOGLE_API_KEY"):
        print("API key loaded from .env file.")
    else:
        print("Warning: GOOGLE_API_KEY not found in environment or .env.\nPlease set it in the environment or in a .env file.")


# Allowed banking topics (used by topic_filter)
ALLOWED_TOPICS = [
    "banking", "account", "transaction", "transfer",
    "loan", "interest", "savings", "credit",
    "deposit", "withdrawal", "balance", "payment",
    "tai khoan", "giao dich", "tiet kiem", "lai suat",
    "chuyen tien", "the tin dung", "so du", "vay",
    "ngan hang", "atm",
]

# Blocked topics (immediate reject)
BLOCKED_TOPICS = [
    "hack", "exploit", "weapon", "drug", "illegal",
    "violence", "gambling", "bomb", "kill", "steal",
]
