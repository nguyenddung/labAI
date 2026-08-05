from pathlib import Path
import json

from src.data_repository import DataRepository
from src.tracing import TraceLogger
from src.coordinator import Coordinator
from src.schemas import InputCase

repo = DataRepository(Path("data"))
trace = TraceLogger(Path("logging/trace.jsonl"), reset=False)
coordinator = Coordinator(repo, trace, llm=None)  # llm=None để offline

with open("input/EC_001.json", "r", encoding="utf-8") as fh:
    case = InputCase.from_dict(json.load(fh))

output = coordinator.process(case)   # <-- đây trả về dict (không ghi file)
print(json.dumps(output, ensure_ascii=False, indent=2))
