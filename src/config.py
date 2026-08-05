"""Auditable runtime configuration required by the assignment."""

from pathlib import Path


POLICY_VERSION = "EC_POLICY_V2"

# The model name is deliberately declared in source (not .env), as required by
# README.md. OpenAI does not publish GPT-4o mini's parameter count, so the lab's
# <=10B constraint cannot be independently verified for this API model.
MODEL_NAME = "gpt-4o-mini"
MODEL_PARAMETER_SIZE = "not_publicly_disclosed"
MODEL_PARAMETER_LIMIT_STATUS = "unverified"
FRAMEWORK_NAME = "custom-python-multi-agent + OpenAI Responses API"
OPENAI_TIMEOUT_SECONDS = 45.0
OPENAI_MAX_RETRIES = 2

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data"
INPUT_DIR = PROJECT_ROOT / "input"
OUTPUT_DIR = PROJECT_ROOT / "output"
LOGGING_DIR = PROJECT_ROOT / "logging"
TRACE_PATH = LOGGING_DIR / "trace.jsonl"
METADATA_PATH = LOGGING_DIR / "metadata.json"

MAX_ENTITY_IDS = 5
MAX_EVIDENCE_IDS = 10
MAX_ROOT_CAUSES = 3
MAX_RESPONSIBLE_PARTIES = 3
MAX_ACTIONS = 5
PAYMENT_TOLERANCE_BRL = "0.10"
