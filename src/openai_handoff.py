"""OpenAI-backed semantic review of deterministic agent handoffs.

The language model may summarize and audit supplied facts, but it never creates
financial values, evidence, or policy decisions. Those remain reproducible code
and are checked by the verifier before an output is written.
"""

from __future__ import annotations

import json
import os
from dataclasses import asdict, is_dataclass
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from openai import OpenAI
from pydantic import BaseModel, Field

from .config import (
    MODEL_NAME,
    OPENAI_MAX_RETRIES,
    OPENAI_TIMEOUT_SECONDS,
    PROJECT_ROOT,
)


class MissingAPIKeyError(RuntimeError):
    """Raised when an official model-backed run has no API key."""


class HandoffReview(BaseModel):
    accepted: bool
    summary: str = Field(min_length=1, max_length=500)
    cited_evidence_ids: list[str] = Field(default_factory=list, max_length=10)
    warnings: list[str] = Field(default_factory=list, max_length=5)


class OpenAIHandoffClient:
    """Small, structured Responses API client shared by all agents."""

    def __init__(self, *, required: bool = True, env_path: Path | None = None) -> None:
        load_dotenv(env_path or (PROJECT_ROOT / ".env"), override=False)
        api_key = os.getenv("OPENAI_API_KEY", "").strip()
        if not api_key:
            if required:
                raise MissingAPIKeyError(
                    "OPENAI_API_KEY is missing. Put a newly-created key in .env; "
                    "do not reuse the key exposed in chat."
                )
            self.client = None
            return
        self.client = OpenAI(
            api_key=api_key,
            timeout=OPENAI_TIMEOUT_SECONDS,
            max_retries=OPENAI_MAX_RETRIES,
        )

    @property
    def enabled(self) -> bool:
        return self.client is not None

    def review(
        self,
        *,
        agent_name: str,
        case_id: str,
        facts: Any,
        allowed_evidence_ids: list[str],
    ) -> tuple[str, HandoffReview]:
        if self.client is None:
            raise MissingAPIKeyError("OpenAI handoff review is not enabled")

        facts_payload = asdict(facts) if is_dataclass(facts) else facts
        payload = {
            "case_id": case_id,
            "agent": agent_name,
            "facts": facts_payload,
            "allowed_evidence_ids": allowed_evidence_ids,
        }
        response = self.client.responses.parse(
            model=MODEL_NAME,
            instructions=(
                "You audit one handoff in an e-commerce dispute workflow. "
                "Use only the supplied facts. Do not invent dates, IDs, amounts, "
                "transactions, or tracking events. Mark accepted=true when the "
                "handoff is internally coherent. Cite only IDs from the supplied "
                "allowed_evidence_ids list. Keep the summary to at most two short "
                "sentences. A PaymentFacts handoff may legitimately have "
                "is_reconciled=false: canceled or unavailable orders can have no "
                "item rows, an expected total of zero, and a positive captured "
                "payment. Accept that handoff when its totals, difference, and "
                "boolean flags are arithmetically consistent; do not require every "
                "payment to reconcile. This review is advisory; deterministic code "
                "owns all calculations and EC_POLICY_V1 decisions."
            ),
            input=json.dumps(payload, ensure_ascii=False, default=str),
            text_format=HandoffReview,
            temperature=0,
            max_output_tokens=250,
            store=False,
        )
        review = response.output_parsed
        if review is None:
            raise RuntimeError(f"{agent_name} returned no structured handoff review")
        invalid = sorted(set(review.cited_evidence_ids) - set(allowed_evidence_ids))
        if invalid:
            raise RuntimeError(
                f"{agent_name} cited evidence outside the verified allowlist: {invalid}"
            )
        return response.id, review
