"""CLI for official 50-case processing and offline verification runs."""

from __future__ import annotations

import argparse
import json
import platform
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

from .config import (
    DATA_DIR,
    FRAMEWORK_NAME,
    INPUT_DIR,
    METADATA_PATH,
    MODEL_NAME,
    MODEL_PARAMETER_LIMIT_STATUS,
    MODEL_PARAMETER_SIZE,
    OUTPUT_DIR,
    POLICY_VERSION,
    TRACE_PATH,
)
from .coordinator import Coordinator
from .data_repository import DataRepository
from .openai_handoff import MissingAPIKeyError, OpenAIHandoffClient
from .schemas import InputCase
from .tracing import TraceLogger


def _read_case(path: Path) -> InputCase:
    with path.open("r", encoding="utf-8") as handle:
        return InputCase.from_dict(json.load(handle))


def _official_paths(input_dir: Path) -> list[Path]:
    paths = sorted(input_dir.glob("EC_*.json"))
    expected = [f"EC_{number:03d}.json" for number in range(1, 51)]
    actual = [path.name for path in paths]
    if actual != expected:
        missing = sorted(set(expected) - set(actual))
        extra = sorted(set(actual) - set(expected))
        raise ValueError(
            f"Official run requires EC_001.json..EC_050.json; "
            f"missing={missing}, extra={extra}"
        )
    return paths


def _write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2)
        handle.write("\n")


def _write_metadata(
    path: Path,
    *,
    started_at: str,
    finished_at: str,
    offline: bool,
    outputs: list[dict],
    failures: list[dict],
) -> None:
    issues = Counter(
        output["assessment"]["primary_issue"] for output in outputs
    )
    payload = {
        "project": "K3 Day 09 Multi-Agent E-commerce Dispute Resolution",
        "policy_version": POLICY_VERSION,
        "model": {
            "name": MODEL_NAME,
            "parameter_size": MODEL_PARAMETER_SIZE,
            "parameter_limit_status": MODEL_PARAMETER_LIMIT_STATUS,
            "api": "OpenAI Responses API",
            "used_in_this_run": not offline,
        },
        "framework": FRAMEWORK_NAME,
        "runtime": {
            "language": "Python",
            "python_version": platform.python_version(),
            "executable": sys.executable,
            "operating_system": platform.platform(),
        },
        "run": {
            "started_at": started_at,
            "finished_at": finished_at,
            "input_count": len(outputs) + len(failures),
            "output_count": len(outputs),
            "failure_count": len(failures),
            "issue_counts": dict(sorted(issues.items())),
            "failures": failures,
        },
    }
    _write_json(path, payload)


def run(args: argparse.Namespace) -> int:
    started_at = datetime.now(timezone.utc).isoformat()
    input_dir = Path(args.input_dir)
    output_dir = Path(args.output_dir)
    trace_path = Path(args.trace_path)
    metadata_path = Path(args.metadata_path)
    paths = [Path(args.case)] if args.case else _official_paths(input_dir)

    llm = None if args.offline else OpenAIHandoffClient(required=True)
    repository = DataRepository(Path(args.data_dir))
    trace = TraceLogger(trace_path, reset=True)
    coordinator = Coordinator(repository, trace, llm)
    output_dir.mkdir(parents=True, exist_ok=True)
    stale_outputs = (
        [output_dir / paths[0].name]
        if args.case
        else list(output_dir.glob("EC_*.json"))
    )
    for stale in stale_outputs:
        if not stale.exists():
            continue
        stale.unlink()

    def process_path(path: Path) -> tuple[dict | None, dict | None]:
        case: InputCase | None = None
        try:
            case = _read_case(path)
            if path.stem != case.case_id:
                raise ValueError(
                    f"Filename {path.stem} does not match case_id {case.case_id}"
                )
            output = coordinator.process(case)
            _write_json(output_dir / path.name, output)
            trace.record(
                case.case_id,
                "output_written",
                from_agent=coordinator.name,
                payload_summary={"filename": path.name},
            )
            return output, None
        except Exception as exc:  # batch must record every failed case
            case_id = case.case_id if case else path.stem
            failure = {"case_id": case_id, "error": str(exc)}
            trace.record(
                case_id,
                "case_failed",
                from_agent=coordinator.name,
                status="error",
                payload_summary={"error_type": type(exc).__name__, "error": str(exc)},
            )
            return None, failure

    workers = max(1, min(args.workers, len(paths)))
    if workers == 1:
        results = [process_path(path) for path in paths]
    else:
        with ThreadPoolExecutor(max_workers=workers) as executor:
            results = list(executor.map(process_path, paths))
    outputs = sorted(
        (output for output, _ in results if output is not None),
        key=lambda output: output["case_id"],
    )
    failures = sorted(
        (failure for _, failure in results if failure is not None),
        key=lambda failure: failure["case_id"],
    )

    finished_at = datetime.now(timezone.utc).isoformat()
    _write_metadata(
        metadata_path,
        started_at=started_at,
        finished_at=finished_at,
        offline=args.offline,
        outputs=outputs,
        failures=failures,
    )
    print(
        json.dumps(
            {
                "inputs": len(paths),
                "outputs": len(outputs),
                "failures": len(failures),
                "offline": args.offline,
                "workers": workers,
            },
            ensure_ascii=False,
        )
    )
    if failures:
        for failure in failures:
            print(json.dumps(failure, ensure_ascii=False), file=sys.stderr)
        return 1
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", default=str(DATA_DIR))
    parser.add_argument("--input-dir", default=str(INPUT_DIR))
    parser.add_argument("--output-dir", default=str(OUTPUT_DIR))
    parser.add_argument("--trace-path", default=str(TRACE_PATH))
    parser.add_argument("--metadata-path", default=str(METADATA_PATH))
    parser.add_argument("--case", help="Process one input JSON instead of the official 50")
    parser.add_argument(
        "--offline",
        action="store_true",
        help="Skip OpenAI model reviews; intended only for local tests/debugging",
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=8,
        help="Maximum number of independent cases processed concurrently",
    )
    return parser


def main() -> None:
    try:
        raise SystemExit(run(build_parser().parse_args()))
    except MissingAPIKeyError as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        raise SystemExit(2) from exc


if __name__ == "__main__":
    main()
