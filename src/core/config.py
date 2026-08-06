from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import os


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "data"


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
        DATA_DIR / "embeddings" / "baseline_embeddings.json"
    )

    chroma_dir: Path = (
        DATA_DIR / "embeddings" / "chroma"
    )

    test_set_json: Path = (
        DATA_DIR / "eval" / "test_set.json"
    )

    baseline_metrics_json: Path = (
        DATA_DIR / "results" / "baseline_metrics.json"
    )

    baseline_answers_json: Path = (
        DATA_DIR / "results" / "baseline_answers.json"
    )

    baseline_quality_json: Path = (
        DATA_DIR / "quality" / "baseline_quality.json"
    )

    baseline_freshness_json: Path = (
        DATA_DIR / "quality" / "baseline_freshness.json"
    )

    phase1_report_md: Path = (
        DATA_DIR / "reports" / "phase1_report.md"
    )

    corrupted_dataframe: Path = (
        DATA_DIR / "corrupted" / "papers_corrupted.parquet"
    )

    corrupted_embeddings_json: Path = (
        DATA_DIR / "embeddings" / "corrupted_embeddings.json"
    )

    corrupted_metrics_json: Path = (
        DATA_DIR / "results" / "corrupted_metrics.json"
    )

    corrupted_answers_json: Path = (
        DATA_DIR / "results" / "corrupted_answers.json"
    )

    corrupted_quality_json: Path = (
        DATA_DIR / "quality" / "corrupted_quality.json"
    )

    corrupted_freshness_json: Path = (
        DATA_DIR / "quality" / "corrupted_freshness.json"
    )

    corruption_log: Path = (
        DATA_DIR / "results" / "corruption_log.json"
    )

    repaired_dataframe: Path = (
        DATA_DIR / "repaired" / "papers_repaired.parquet"
    )

    repaired_embeddings_json: Path = (
        DATA_DIR / "embeddings" / "repaired_embeddings.json"
    )

    repaired_metrics_json: Path = (
        DATA_DIR / "results" / "repaired_metrics.json"
    )

    repaired_answers_json: Path = (
        DATA_DIR / "results" / "repaired_answers.json"
    )

    repaired_quality_json: Path = (
        DATA_DIR / "quality" / "repaired_quality.json"
    )

    repaired_freshness_json: Path = (
        DATA_DIR / "quality" / "repaired_freshness.json"
    )

    corruption_report_md: Path = (
        DATA_DIR / "reports" / "corruption_report.md"
    )


@dataclass
class Settings:
    paths: DataPaths = field(default_factory=DataPaths)

    source_query: str = os.getenv(
        "SOURCE_QUERY",
        "retrieval augmented generation",
    )

    source_filter: str = os.getenv(
        "SOURCE_FILTER",
        "",
    )

    max_results: int = int(
        os.getenv("MAX_RESULTS", "100")
    )

    embedding_model: str = os.getenv(
        "EMBEDDING_MODEL",
        "sentence-transformers/all-MiniLM-L6-v2",
    )

    top_k: int = int(os.getenv("TOP_K", "4"))

    baseline_collection_name: str = "papers_baseline"
    corrupted_collection_name: str = "papers_corrupted"
    repaired_collection_name: str = "papers_repaired"

    llm_provider: str = os.getenv("LLM_PROVIDER", "gemini")
    model_name: str = os.getenv(
        "LLM_MODEL",
        "gemini-2.5-flash",
    )

    google_api_key: str = os.getenv("GOOGLE_API_KEY", "")
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
    anthropic_api_key: str = os.getenv(
        "ANTHROPIC_API_KEY",
        "",
    )

    openrouter_api_key: str = os.getenv(
        "OPENROUTER_API_KEY",
        "",
    )

    openrouter_base_url: str = os.getenv(
        "OPENROUTER_BASE_URL",
        "https://openrouter.ai/api/v1",
    )

    ollama_base_url: str = os.getenv(
        "OLLAMA_BASE_URL",
        "http://localhost:11434",
    )

    custom_llm_base_url: str = os.getenv(
        "CUSTOM_LLM_BASE_URL",
        "",
    )

    custom_llm_api_key: str = os.getenv(
        "CUSTOM_LLM_API_KEY",
        "",
    )

    def prepare(self) -> None:
        paths = [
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

        for path in paths:
            path.parent.mkdir(parents=True, exist_ok=True)

        self.paths.chroma_dir.mkdir(
            parents=True,
            exist_ok=True,
        )
def normalized_provider(settings: Settings) -> str:
    """Chuẩn hóa tên LLM provider."""
    provider = str(
        getattr(settings, "llm_provider", "")
    ).strip().lower()

    aliases = {
        "google": "gemini",
        "google-genai": "gemini",
        "google_genai": "gemini",
        "open-router": "openrouter",
        "open_router": "openrouter",
        "local": "ollama",
    }

    provider = aliases.get(provider, provider)

    supported = {
        "gemini",
        "openai",
        "anthropic",
        "openrouter",
        "ollama",
        "custom",
    }

    if provider not in supported:
        raise RuntimeError(
            f"Unsupported LLM provider: {provider!r}. "
            f"Supported providers: {sorted(supported)}"
        )

    return provider


def require_llm_credentials(settings: Settings) -> None:
    """
    Kiểm tra credential cần thiết cho provider đang chọn.

    Ollama không cần API key.
    Custom endpoint chỉ bắt buộc base URL.
    """
    provider = normalized_provider(settings)

    if provider == "gemini":
        api_key = str(
            getattr(settings, "google_api_key", "")
        ).strip()

        if not api_key:
            raise RuntimeError(
                "GOOGLE_API_KEY is required when "
                "LLM_PROVIDER=gemini."
            )

    elif provider == "openai":
        api_key = str(
            getattr(settings, "openai_api_key", "")
        ).strip()

        if not api_key:
            raise RuntimeError(
                "OPENAI_API_KEY is required when "
                "LLM_PROVIDER=openai."
            )

    elif provider == "anthropic":
        api_key = str(
            getattr(settings, "anthropic_api_key", "")
        ).strip()

        if not api_key:
            raise RuntimeError(
                "ANTHROPIC_API_KEY is required when "
                "LLM_PROVIDER=anthropic."
            )

    elif provider == "openrouter":
        api_key = str(
            getattr(settings, "openrouter_api_key", "")
        ).strip()

        if not api_key:
            raise RuntimeError(
                "OPENROUTER_API_KEY is required when "
                "LLM_PROVIDER=openrouter."
            )

        base_url = str(
            getattr(settings, "openrouter_base_url", "")
        ).strip()

        if not base_url:
            raise RuntimeError(
                "OPENROUTER_BASE_URL is required when "
                "LLM_PROVIDER=openrouter."
            )

    elif provider == "ollama":
        base_url = str(
            getattr(settings, "ollama_base_url", "")
        ).strip()

        if not base_url:
            raise RuntimeError(
                "OLLAMA_BASE_URL is required when "
                "LLM_PROVIDER=ollama."
            )

    elif provider == "custom":
        base_url = str(
            getattr(settings, "custom_llm_base_url", "")
        ).strip()

        if not base_url:
            raise RuntimeError(
                "CUSTOM_LLM_BASE_URL is required when "
                "LLM_PROVIDER=custom."
            )