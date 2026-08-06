from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import os

from dotenv import load_dotenv


# config.py nằm tại: <project_root>/src/core/config.py
PROJECT_ROOT = Path(__file__).resolve().parents[2]
ENV_FILE = PROJECT_ROOT / ".env"
DATA_DIR = PROJECT_ROOT / "data"

# Đọc .env khi module được import.
# override=False: biến môi trường PowerShell có độ ưu tiên cao hơn .env.
load_dotenv(ENV_FILE, override=False)


def _env(name: str, default: str = "") -> str:
    """
    Đọc và làm sạch biến môi trường.

    Loại bỏ:
    - khoảng trắng đầu/cuối
    - dấu nháy bao quanh
    """
    value = os.getenv(name, default)

    return (
        str(value)
        .strip()
        .strip('"')
        .strip("'")
    )


def _env_int(name: str, default: int) -> int:
    """Đọc biến môi trường dạng số nguyên."""
    raw_value = _env(name, str(default))

    try:
        return int(raw_value)
    except ValueError as exc:
        raise RuntimeError(
            f"{name} must be an integer, "
            f"received {raw_value!r}."
        ) from exc


@dataclass(frozen=True)
class DataPaths:
    raw_api_response: Path = (
        DATA_DIR / "raw" / "crossref_response.json"
    )

    raw_records_json: Path = (
        DATA_DIR / "raw" / "raw_records.json"
    )

    clean_csv: Path = (
        DATA_DIR / "clean" / "papers_clean.csv"
    )

    clean_json: Path = (
        DATA_DIR / "clean" / "papers_clean.json"
    )

    clean_dataframe: Path = (
        DATA_DIR / "clean" / "papers_clean.parquet"
    )

    embeddings_json: Path = (
        DATA_DIR
        / "embeddings"
        / "baseline_embeddings.json"
    )

    chroma_dir: Path = (
        DATA_DIR / "embeddings" / "chroma"
    )

    test_set_json: Path = (
        DATA_DIR / "eval" / "test_set.json"
    )

    baseline_metrics_json: Path = (
        DATA_DIR
        / "results"
        / "baseline_metrics.json"
    )

    baseline_answers_json: Path = (
        DATA_DIR
        / "results"
        / "baseline_answers.json"
    )

    baseline_quality_json: Path = (
        DATA_DIR
        / "quality"
        / "baseline_quality.json"
    )

    baseline_freshness_json: Path = (
        DATA_DIR
        / "quality"
        / "baseline_freshness.json"
    )

    phase1_report_md: Path = (
        DATA_DIR
        / "reports"
        / "phase1_report.md"
    )

    corrupted_dataframe: Path = (
        DATA_DIR
        / "corrupted"
        / "papers_corrupted.parquet"
    )

    corrupted_embeddings_json: Path = (
        DATA_DIR
        / "embeddings"
        / "corrupted_embeddings.json"
    )

    corrupted_metrics_json: Path = (
        DATA_DIR
        / "results"
        / "corrupted_metrics.json"
    )

    corrupted_answers_json: Path = (
        DATA_DIR
        / "results"
        / "corrupted_answers.json"
    )

    corrupted_quality_json: Path = (
        DATA_DIR
        / "quality"
        / "corrupted_quality.json"
    )

    corrupted_freshness_json: Path = (
        DATA_DIR
        / "quality"
        / "corrupted_freshness.json"
    )

    corruption_log: Path = (
        DATA_DIR
        / "results"
        / "corruption_log.json"
    )

    repaired_dataframe: Path = (
        DATA_DIR
        / "repaired"
        / "papers_repaired.parquet"
    )

    repaired_embeddings_json: Path = (
        DATA_DIR
        / "embeddings"
        / "repaired_embeddings.json"
    )

    repaired_metrics_json: Path = (
        DATA_DIR
        / "results"
        / "repaired_metrics.json"
    )

    repaired_answers_json: Path = (
        DATA_DIR
        / "results"
        / "repaired_answers.json"
    )

    repaired_quality_json: Path = (
        DATA_DIR
        / "quality"
        / "repaired_quality.json"
    )

    repaired_freshness_json: Path = (
        DATA_DIR
        / "quality"
        / "repaired_freshness.json"
    )

    corruption_report_md: Path = (
        DATA_DIR
        / "reports"
        / "corruption_report.md"
    )


@dataclass
class Settings:
    paths: DataPaths = field(
        default_factory=DataPaths
    )

    # Crossref
    source_query: str = field(
        default_factory=lambda: _env(
            "SOURCE_QUERY",
            "retrieval augmented generation",
        )
    )

    source_filter: str = field(
        default_factory=lambda: _env(
            "SOURCE_FILTER",
            "",
        )
    )

    source_url: str = field(
        default_factory=lambda: _env(
            "SOURCE_URL",
            "https://api.crossref.org/works",
        ).rstrip("/")
    )

    crossref_mailto: str = field(
        default_factory=lambda: _env(
            "CROSSREF_MAILTO",
            "example@example.com",
        )
    )

    max_results: int = field(
        default_factory=lambda: _env_int(
            "MAX_RESULTS",
            100,
        )
    )

    # Embedding và retrieval
    embedding_model: str = field(
        default_factory=lambda: _env(
            "EMBEDDING_MODEL",
            "sentence-transformers/"
            "all-MiniLM-L6-v2",
        )
    )

    top_k: int = field(
        default_factory=lambda: _env_int(
            "TOP_K",
            4,
        )
    )

    baseline_collection_name: str = (
        "papers_baseline"
    )

    corrupted_collection_name: str = (
        "papers_corrupted"
    )

    repaired_collection_name: str = (
        "papers_repaired"
    )

    # LLM
    llm_provider: str = field(
        default_factory=lambda: _env(
            "LLM_PROVIDER",
            "openai",
        )
    )

    model_name: str = field(
        default_factory=lambda: _env(
            "LLM_MODEL",
            "gpt-3.5-turbo",
        )
    )

    google_api_key: str = field(
        default_factory=lambda: _env(
            "GOOGLE_API_KEY",
            "",
        )
    )

    openai_api_key: str = field(
        default_factory=lambda: _env(
            "OPENAI_API_KEY",
            "",
        )
    )

    anthropic_api_key: str = field(
        default_factory=lambda: _env(
            "ANTHROPIC_API_KEY",
            "",
        )
    )

    openrouter_api_key: str = field(
        default_factory=lambda: _env(
            "OPENROUTER_API_KEY",
            "",
        )
    )

    openrouter_base_url: str = field(
        default_factory=lambda: _env(
            "OPENROUTER_BASE_URL",
            "https://openrouter.ai/api/v1",
        ).rstrip("/")
    )

    ollama_base_url: str = field(
        default_factory=lambda: _env(
            "OLLAMA_BASE_URL",
            "http://localhost:11434",
        ).rstrip("/")
    )

    custom_llm_base_url: str = field(
        default_factory=lambda: _env(
            "CUSTOM_LLM_BASE_URL",
            "",
        ).rstrip("/")
    )

    custom_llm_api_key: str = field(
        default_factory=lambda: _env(
            "CUSTOM_LLM_API_KEY",
            "",
        )
    )

    def prepare(self) -> None:
        """Tạo tất cả thư mục artifact cần thiết."""
        file_paths = [
            self.paths.raw_api_response,
            self.paths.raw_records_json,
            self.paths.clean_csv,
            self.paths.clean_json,
            self.paths.clean_dataframe,
            self.paths.embeddings_json,
            self.paths.test_set_json,
            self.paths.baseline_metrics_json,
            self.paths.baseline_answers_json,
            self.paths.baseline_quality_json,
            self.paths.baseline_freshness_json,
            self.paths.phase1_report_md,
            self.paths.corrupted_dataframe,
            self.paths.corrupted_embeddings_json,
            self.paths.corrupted_metrics_json,
            self.paths.corrupted_answers_json,
            self.paths.corrupted_quality_json,
            self.paths.corrupted_freshness_json,
            self.paths.corruption_log,
            self.paths.repaired_dataframe,
            self.paths.repaired_embeddings_json,
            self.paths.repaired_metrics_json,
            self.paths.repaired_answers_json,
            self.paths.repaired_quality_json,
            self.paths.repaired_freshness_json,
            self.paths.corruption_report_md,
        ]

        for path in file_paths:
            path.parent.mkdir(
                parents=True,
                exist_ok=True,
            )

        self.paths.chroma_dir.mkdir(
            parents=True,
            exist_ok=True,
        )


def normalized_provider(
    settings: Settings,
) -> str:
    """Chuẩn hóa tên LLM provider."""
    provider = str(
        getattr(settings, "llm_provider", "")
    ).strip().lower()

    aliases = {
        "google": "gemini",
        "google-genai": "gemini",
        "google_genai": "gemini",
        "open-ai": "openai",
        "open_ai": "openai",
        "open-router": "openrouter",
        "open_router": "openrouter",
        "local": "ollama",
    }

    provider = aliases.get(
        provider,
        provider,
    )

    supported = {
        "gemini",
        "openai",
        "anthropic",
        "openrouter",
        "ollama",
        "custom",
        "openai_gemini",
    }

    if provider not in supported:
        raise RuntimeError(
            f"Unsupported LLM provider: "
            f"{provider!r}. "
            f"Supported providers: "
            f"{sorted(supported)}"
        )

    return provider


def require_llm_credentials(
    settings: Settings,
) -> None:
    """Kiểm tra model và credential của provider."""
    provider = normalized_provider(settings)

    model_name = str(
        getattr(settings, "model_name", "")
    ).strip()

    if not model_name:
        raise RuntimeError(
            "LLM_MODEL is required."
        )

    if provider == "gemini":
        api_key = str(
            settings.google_api_key
        ).strip()

        if not api_key:
            raise RuntimeError(
                "GOOGLE_API_KEY is required when "
                "LLM_PROVIDER=gemini."
            )

    elif provider == "openai":
        api_key = str(
            settings.openai_api_key
        ).strip()

        if not api_key:
            raise RuntimeError(
                "OPENAI_API_KEY is required when "
                "LLM_PROVIDER=openai."
            )

    elif provider == "anthropic":
        api_key = str(
            settings.anthropic_api_key
        ).strip()

        if not api_key:
            raise RuntimeError(
                "ANTHROPIC_API_KEY is required when "
                "LLM_PROVIDER=anthropic."
            )

    elif provider == "openrouter":
        api_key = str(
            settings.openrouter_api_key
        ).strip()

        base_url = str(
            settings.openrouter_base_url
        ).strip()

        if not api_key:
            raise RuntimeError(
                "OPENROUTER_API_KEY is required when "
                "LLM_PROVIDER=openrouter."
            )

        if not base_url:
            raise RuntimeError(
                "OPENROUTER_BASE_URL is required when "
                "LLM_PROVIDER=openrouter."
            )

    elif provider == "ollama":
        base_url = str(
            settings.ollama_base_url
        ).strip()

        if not base_url:
            raise RuntimeError(
                "OLLAMA_BASE_URL is required when "
                "LLM_PROVIDER=ollama."
            )

    elif provider == "custom":
        base_url = str(
            settings.custom_llm_base_url
        ).strip()

        if not base_url:
            raise RuntimeError(
                "CUSTOM_LLM_BASE_URL is required when "
                "LLM_PROVIDER=custom."
            )

    elif provider == "openai_gemini":
        openai_key = str(getattr(settings, "openai_api_key", "")).strip()
        google_key = str(getattr(settings, "google_api_key", "")).strip()

        if not openai_key or not google_key:
            raise RuntimeError(
                "Both OPENAI_API_KEY and GOOGLE_API_KEY are required when "
                "LLM_PROVIDER=openai_gemini."
            )