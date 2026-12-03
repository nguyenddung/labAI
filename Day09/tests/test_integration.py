import json
from collections import Counter

from src.config import DATA_DIR, INPUT_DIR
from src.coordinator import Coordinator
from src.data_repository import DataRepository
from src.schemas import InputCase
from src.tracing import TraceLogger


def test_all_50_official_cases_resolve_and_verify(tmp_path):
    repository = DataRepository(DATA_DIR)
    coordinator = Coordinator(
        repository,
        TraceLogger(tmp_path / "trace.jsonl", reset=True),
        llm=None,
    )
    outputs = []
    for path in sorted(INPUT_DIR.glob("EC_*.json")):
        with path.open("r", encoding="utf-8") as handle:
            case = InputCase.from_dict(json.load(handle))
        outputs.append(coordinator.process(case))

    assert len(outputs) == 50
    counts = Counter(output["assessment"]["primary_issue"] for output in outputs)
    assert counts == {
        "canceled_order_paid": 8,
        "unavailable_order_paid": 8,
        "late_delivery_seller": 8,
        "late_delivery_logistics": 8,
        "valid_split_payment": 9,
        "unsupported_late_claim": 9,
    }


def test_repository_rejects_false_positive_evidence():
    repository = DataRepository(DATA_DIR)
    from src.agents.verifier_agent import VerifierAgent

    verifier = VerifierAgent(repository)
    assert verifier._evidence_error("order:not-a-real-order") is not None
    assert verifier._evidence_error("tracking:invented") is not None

