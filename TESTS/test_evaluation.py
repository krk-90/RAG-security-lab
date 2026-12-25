import json
import unittest
from pathlib import Path
from unittest.mock import patch

from evaluation.metrics import groundedness, retrieval_metrics
from evaluation.run import main
from evaluation.runner import evaluate, load_dataset, load_predictions


class MetricTests(unittest.TestCase):
    def test_retrieval_metrics_deduplicate_ids(self):
        scores = retrieval_metrics(["a", "a", "wrong"], ["a", "a", "b"])
        self.assertEqual(scores["precision_at_k"], 0.5)
        self.assertEqual(scores["recall_at_k"], 0.5)
        self.assertEqual(scores["f1_at_k"], 0.5)
        self.assertEqual(scores["retrieved_count"], 2)

    def test_empty_retrieval_and_empty_gold_score_zero(self):
        self.assertEqual(retrieval_metrics([], ["gold"])["precision_at_k"], 0.0)
        self.assertEqual(retrieval_metrics([], ["gold"])["recall_at_k"], 0.0)
        self.assertEqual(retrieval_metrics(["hit"], [])["recall_at_k"], 0.0)

    def test_invalid_ids_and_evidence_raise(self):
        with self.assertRaisesRegex(ValueError, "non-empty string IDs"):
            retrieval_metrics([""], [])
        with self.assertRaisesRegex(ValueError, "non-empty passage strings"):
            groundedness("a claim.", [""])

    def test_groundedness_never_treats_empty_answer_as_fully_grounded(self):
        self.assertEqual(
            groundedness("", ["Useful evidence here."])["groundedness"], 0.0
        )
        score = groundedness(
            "Pantry index stores ingredient names. A dragon controls weather.",
            ["The pantry index stores ingredient names."],
        )
        self.assertEqual(score["supported_claims"], 1)
        self.assertEqual(score["total_claims"], 2)
        self.assertEqual(score["groundedness"], 0.5)


class RunnerTests(unittest.TestCase):
    def test_aggregation_and_per_example_report(self):
        dataset = [
            {
                "schema_version": 1,
                "id": "x",
                "question": "Q?",
                "relevant_document_ids": ["d"],
                "reference_answer": "Fact.",
                "evidence": ["Fact is here."],
            }
        ]
        report = evaluate(
            dataset,
            {
                "x": {
                    "id": "x",
                    "retrieved_document_ids": ["d"],
                    "answer": "Fact is here.",
                }
            },
        )
        self.assertEqual(report["evaluation_mode"], "offline")
        self.assertEqual(report["sample_count"], 1)
        self.assertEqual(report["aggregate"]["f1_at_k"], 1.0)
        self.assertEqual(report["per_example"][0]["groundedness"], 1.0)

    def test_malformed_dataset_and_predictions_are_rejected(self):
        path = Path(__file__).with_name("_evaluation_bad.jsonl")
        try:
            path.write_text('{"id":"bad"}\n', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "missing required fields"):
                load_dataset(path)
            path.write_text(
                '{"id":"p","retrieved_document_ids":[],"answer":null}\n',
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "answer must be a string"):
                load_predictions(path)
        finally:
            path.unlink(missing_ok=True)

    def test_offline_cli_writes_report_without_live_pipeline(self):
        root = Path(__file__).parent
        dataset = root / "_evaluation_dataset.jsonl"
        predictions = root / "_evaluation_predictions.jsonl"
        report = root / "_evaluation_report.json"
        try:
            dataset.write_text(
                json.dumps(
                    {
                        "schema_version": 1,
                        "id": "x",
                        "question": "Q?",
                        "relevant_document_ids": ["d"],
                        "reference_answer": "Fact.",
                        "evidence": ["Fact here."],
                    }
                )
                + "\n",
                encoding="utf-8",
            )
            predictions.write_text(
                json.dumps(
                    {"id": "x", "retrieved_document_ids": ["d"], "answer": "Fact here."}
                )
                + "\n",
                encoding="utf-8",
            )
            with patch(
                "evaluation.run._live_predictions",
                side_effect=AssertionError("must stay offline"),
            ):
                self.assertEqual(
                    main(
                        [
                            "--dataset",
                            str(dataset),
                            "--predictions",
                            str(predictions),
                            "--output",
                            str(report),
                        ]
                    ),
                    0,
                )
            self.assertEqual(
                json.loads(report.read_text(encoding="utf-8"))["sample_count"], 1
            )
        finally:
            for path in (dataset, predictions, report):
                path.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
