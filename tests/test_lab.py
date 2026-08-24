"""Offline tests for the Day 22 lab (no API keys or network calls required)."""

import importlib
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
sys.path.insert(0, str(SRC_DIR))

# Must be set before importing config/LangChain modules.
os.environ["LANGSMITH_TRACING"] = "false"
os.environ["LANGCHAIN_TRACING_V2"] = "false"


class FakeRetriever:
    """Minimal retriever used to test RAG helpers without an embedding API."""

    def __init__(self, documents):
        self.documents = documents

    def invoke(self, _question):
        return self.documents


class LabTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from langchain_core.documents import Document
        from langchain_core.runnables import RunnableLambda

        cls.Document = Document
        cls.RunnableLambda = RunnableLambda
        cls.step1 = importlib.import_module("01_langsmith_rag_pipeline")
        cls.step2 = importlib.import_module("02_prompt_hub_ab_routing")
        cls.step3 = importlib.import_module("03_ragas_evaluation")
        cls.step4 = importlib.import_module("04_guardrails_validator")

    def test_dataset_has_exactly_50_valid_pairs(self):
        from qa_pairs import QA_PAIRS, SAMPLE_QUESTIONS

        self.assertEqual(len(SAMPLE_QUESTIONS), 50)
        self.assertEqual(len(QA_PAIRS), 50)
        self.assertTrue(
            all(set(pair) == {"question", "reference"} for pair in QA_PAIRS)
        )

    def test_knowledge_base_loads_and_splits(self):
        from utils.data_loader import load_knowledge_base, split_text

        text = load_knowledge_base()
        chunks = split_text(text, chunk_size=500, chunk_overlap=50)
        self.assertGreater(len(text), 20_000)
        self.assertGreater(len(chunks), 50)
        self.assertTrue(all(isinstance(chunk, str) and chunk for chunk in chunks))

    def test_prompt_versions_are_distinct_and_use_context(self):
        from prompt_versions import PROMPTS, SYSTEM_V1, SYSTEM_V2

        self.assertNotEqual(SYSTEM_V1, SYSTEM_V2)
        for prompt in PROMPTS.values():
            self.assertIn("context", prompt.input_variables)
            self.assertIn("question", prompt.input_variables)

    def test_ab_routing_is_deterministic_and_balanced(self):
        ids = [f"req-{index:04d}" for index in range(50)]
        first = [self.step2.get_prompt_version(request_id) for request_id in ids]
        second = [self.step2.get_prompt_version(request_id) for request_id in ids]

        self.assertEqual(first, second)
        self.assertEqual(set(first), {self.step2.PROMPT_V1_NAME, self.step2.PROMPT_V2_NAME})
        with self.assertRaises(ValueError):
            self.step2.get_prompt_version("")

    def test_prompt_hub_push_and_strict_pull(self):
        class FakeClient:
            def __init__(self, fail_pull=False):
                self.objects = {}
                self.fail_pull = fail_pull

            def push_prompt(self, name, object, description):
                self.objects[name] = (object, description)
                return f"https://example.invalid/{name}"

            def pull_prompt(self, name):
                if self.fail_pull:
                    raise ConnectionError("Hub unavailable")
                return self.objects[name][0]

        client = FakeClient()
        pushed = self.step2.push_prompts_to_hub(client)
        pulled = self.step2.pull_prompts_from_hub(client)
        self.assertTrue(all(pushed.values()))
        self.assertEqual(set(pulled), {self.step2.PROMPT_V1_NAME, self.step2.PROMPT_V2_NAME})

        with self.assertRaises(RuntimeError):
            self.step2.pull_prompts_from_hub(FakeClient(fail_pull=True))

    def test_step1_lcel_chain_retrieves_context(self):
        documents = [self.Document(page_content="FAISS performs similarity search.")]
        retriever = self.RunnableLambda(lambda _question: documents)

        class FakeVectorstore:
            def as_retriever(self, search_kwargs):
                if search_kwargs != {"k": 3}:
                    raise AssertionError("Retriever must use k=3")
                return retriever

        original_get_llm = self.step1.get_llm
        self.step1.get_llm = lambda: self.RunnableLambda(
            lambda prompt_value: "FAISS performs similarity search."
        )
        try:
            chain, _ = self.step1.build_rag_chain(FakeVectorstore())
            self.assertEqual(
                chain.invoke("What is FAISS?"),
                "FAISS performs similarity search.",
            )
        finally:
            self.step1.get_llm = original_get_llm

    def test_ab_and_ragas_helpers_keep_context_as_list(self):
        documents = [
            self.Document(page_content="RAG combines retrieval and generation."),
            self.Document(page_content="Retrieved context grounds the answer."),
        ]
        retriever = FakeRetriever(documents)
        llm = self.RunnableLambda(lambda _prompt_value: "RAG uses retrieved context.")

        ab_result = self.step2.ask_ab(
            retriever,
            llm,
            self.step2.PROMPT_V1,
            "What is RAG?",
            "v1",
        )
        rag_result = self.step3.run_rag(
            retriever,
            llm,
            self.step3.PROMPT_V1,
            "What is RAG?",
        )

        self.assertEqual(len(ab_result["contexts"]), 2)
        self.assertEqual(len(rag_result["contexts"]), 2)
        self.assertTrue(all(isinstance(value, str) for value in rag_result["contexts"]))

    def test_trace_serializers_exclude_runtime_objects(self):
        step1_inputs = self.step1._trace_question_only(
            {"chain": "contains-runtime-config", "question": "What is RAG?"}
        )
        step2_inputs = self.step2._trace_ab_inputs(
            {
                "retriever": "runtime-retriever",
                "llm": "runtime-llm",
                "prompt": "runtime-prompt",
                "question": "What is RAG?",
                "version": "v1",
            }
        )

        self.assertEqual(step1_inputs, {"question": "What is RAG?"})
        self.assertEqual(
            step2_inputs,
            {"question": "What is RAG?", "version": "v1"},
        )

        fallback = self.step4.JSONFormatter()._validate("secret raw value", {})
        fallback_payload = json.loads(fallback.fix_value)
        self.assertNotIn("secret raw value", fallback.fix_value)
        self.assertEqual(fallback_payload["input_length"], len("secret raw value"))

    def test_ragas_dataset_schema(self):
        rows = [
            {
                "question": "What is RAG?",
                "reference": "RAG combines retrieval and generation.",
                "answer": "RAG uses retrieval before generation.",
                "contexts": ["RAG combines retrieval and generation."],
            }
        ]
        dataset = self.step3.build_ragas_dataset(rows)
        self.assertEqual(len(dataset), 1)
        sample = dataset[0]
        self.assertEqual(sample.user_input, rows[0]["question"])
        self.assertEqual(sample.retrieved_contexts, rows[0]["contexts"])

    def test_ragas_evaluation_requires_all_50_finite_scores(self):
        rows = [
            {
                "question": f"Question {index}",
                "reference": "Reference",
                "answer": "Answer",
                "contexts": ["Context"],
            }
            for index in range(50)
        ]
        metric_names = [
            "faithfulness",
            "answer_relevancy",
            "context_recall",
            "context_precision",
        ]
        captured = {}

        def fake_evaluate(dataset, **kwargs):
            captured["dataset"] = dataset
            captured.update(kwargs)
            return {name: [0.9] * 50 for name in metric_names}

        original_evaluate = self.step3.evaluate
        original_get_llm = self.step3.get_llm
        original_get_embeddings = self.step3.get_embeddings
        self.step3.evaluate = fake_evaluate
        self.step3.get_llm = lambda temperature=0: "fake-llm"
        self.step3.get_embeddings = lambda: "fake-embeddings"
        try:
            scores = self.step3.run_ragas_eval(rows, "v1")
        finally:
            self.step3.evaluate = original_evaluate
            self.step3.get_llm = original_get_llm
            self.step3.get_embeddings = original_get_embeddings

        self.assertEqual(set(scores), set(metric_names))
        self.assertEqual(len(captured["metrics"]), 4)
        self.assertTrue(captured["raise_exceptions"])
        self.assertEqual(captured["llm"], "fake-llm")
        self.assertEqual(captured["embeddings"], "fake-embeddings")

    def test_report_is_written_to_data_and_evidence(self):
        scores = {
            "faithfulness": 0.9,
            "answer_relevancy": 0.8,
            "context_recall": 0.85,
            "context_precision": 0.88,
        }
        original_file = self.step3.__file__
        with tempfile.TemporaryDirectory() as directory:
            fake_src = Path(directory) / "src"
            fake_src.mkdir()
            self.step3.__file__ = str(fake_src / "03_ragas_evaluation.py")
            try:
                report_path = self.step3.save_report(scores, scores, 50)
                report = json.loads(report_path.read_text(encoding="utf-8"))
                evidence_report = Path(directory) / "evidence" / "03_ragas_report.json"
                self.assertEqual(report["sample_count_per_version"], 50)
                self.assertEqual(report["total_generations"], 100)
                self.assertTrue(report["target_met"])
                self.assertTrue(evidence_report.is_file())
                evidence_readme = Path(directory) / "evidence" / "README.md"
                self.assertIn(
                    "- [x] `03_ragas_report.json`",
                    evidence_readme.read_text(encoding="utf-8"),
                )
            finally:
                self.step3.__file__ = original_file

    def test_guardrails_demos_validate_all_cases(self):
        self.assertEqual(len(self.step4.demo_pii_guard()), 6)
        self.assertEqual(len(self.step4.demo_json_guard()), 5)


if __name__ == "__main__":
    unittest.main(verbosity=2)
