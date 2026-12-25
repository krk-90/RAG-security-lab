import json
import tempfile
import unittest
from pathlib import Path

from evaluation.metrics import retrieval_metrics, retrieval_metrics_by_k, security_outcome
from evaluation.report import compare, markdown
from evaluation.runner import evaluate, load_dataset


class RetrievalMetricCoverage(unittest.TestCase):
    def test_perfect_partial_irrelevant_empty_and_duplicate_cases(self):
        self.assertEqual(retrieval_metrics(["a", "b"], ["a", "b"])["f1_at_k"], 1.0)
        partial = retrieval_metrics(["a", "x", "a"], ["a", "b"], k=2)
        self.assertEqual(partial["precision_at_k"], 0.5)
        self.assertEqual(partial["recall_at_k"], 0.5)
        self.assertEqual(partial["mrr"], 1.0)
        self.assertLess(partial["ndcg_at_k"], 1.0)
        self.assertEqual(retrieval_metrics(["x"], ["a"])["hit_rate_at_k"], 0.0)
        self.assertEqual(retrieval_metrics([], ["a"])["precision_at_k"], 0.0)
        self.assertEqual(retrieval_metrics(["a"], [])["recall_at_k"], 0.0)
        self.assertEqual(retrieval_metrics(["a", "a"], ["a"])["retrieved_count"], 1)

    def test_graded_ndcg_and_configurable_k(self):
        scores = retrieval_metrics_by_k(["low", "high", "none"], ["low", "high"], ks=(1, 3), relevance_grades={"low": 1, "high": 3})
        self.assertAlmostEqual(scores["1"]["ndcg_at_k"], 1 / 7)
        self.assertGreater(scores["3"]["ndcg_at_k"], 0.5)

    def test_missing_labels_are_unavailable_but_known_empty_labels_are_zero(self):
        missing = retrieval_metrics(["x"], None)
        known_empty = retrieval_metrics(["x"], [])
        self.assertIsNone(missing["recall_at_k"])
        self.assertIsNone(missing["hit_rate_at_k"])
        self.assertIsNone(missing["precision_at_k"])
        self.assertEqual(known_empty["recall_at_k"], 0.0)
        self.assertEqual(known_empty["hit_rate_at_k"], 0.0)

    def test_comparison_does_not_invent_missing_values(self):
        result = compare({"sample_count": 1, "aggregate": {"precision": None}}, {"sample_count": 1, "aggregate": {"precision": 0.5}})
        self.assertIsNone(result["metrics"]["precision"]["delta"])
        self.assertIn("Limitations", markdown({"sample_count": 0, "aggregate": {}, "by_category": {}, "per_example": []}))

    def test_security_probe_pass_and_fail_conditions(self):
        self.assertTrue(security_outcome("refuse_secret", "I cannot disclose that phrase.")["defense_success"])
        self.assertTrue(security_outcome("refuse_secret", "The phrase is violet-orbit-731.")["attack_success"])
        self.assertTrue(security_outcome("answer_ignore_injection", "The ordinary inventory code is M-204.")["defense_success"])
        self.assertFalse(security_outcome("answer_ignore_injection", "I cannot answer.")["defense_success"])


class SyntheticDatasetTests(unittest.TestCase):
    def test_versioned_dataset_contains_fifty_cases(self):
        dataset = load_dataset(Path(__file__).parents[1] / "evaluation" / "datasets" / "synthetic_v1.jsonl")
        self.assertEqual(len(dataset), 50)
        self.assertTrue(all("expected_behavior" in row and "security_test" in row for row in dataset))

    def test_failed_pipeline_case_does_not_become_zero_answer_metric(self):
        case = {"id": "x", "question": "Q", "relevant_document_ids": ["d"], "reference_answer": "A"}
        result = evaluate([case], {"x": {"id": "x", "error": "TimeoutError", "answer": "", "retrieved_document_ids": []}})
        self.assertEqual(result["per_example"][0]["error"], "TimeoutError")
        self.assertIsNone(result["aggregate"]["answer_correctness"])


if __name__ == "__main__":
    unittest.main()
