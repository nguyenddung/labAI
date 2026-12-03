from pathlib import Path
import json

from src.data_repository import DataRepository
from src.tracing import TraceLogger
from src.coordinator import Coordinator
from src.schemas import InputCase
from src.config import OUTPUT_DIR


def main() -> None:
    repo = DataRepository(Path("data"))
    trace = TraceLogger(Path("logging/trace.jsonl"), reset=False)
    coordinator = Coordinator(repo, trace, llm=None)

    inputs = sorted(Path("input").glob("EC_*.json"))
    outputs: list[dict] = []
    for path in inputs:
        with path.open("r", encoding="utf-8") as fh:
            case = InputCase.from_dict(json.load(fh))
        output = coordinator.process(case)
        outputs.append(output)
        # write per-case file to the OUTPUT_DIR
        out_path = Path(OUTPUT_DIR) / path.name
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with out_path.open("w", encoding="utf-8", newline="\n") as fh:
            json.dump(output, fh, ensure_ascii=False, indent=2)
            fh.write("\n")

    # write a convenience file for inspection, but keep primary data in-memory
    out_path = Path("logging/in_memory_outputs.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8", newline="\n") as fh:
        json.dump(outputs, fh, ensure_ascii=False, indent=2)
        fh.write("\n")

    print(json.dumps(outputs, ensure_ascii=False))


if __name__ == "__main__":
    main()
