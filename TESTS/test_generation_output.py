import unittest
from contextlib import redirect_stdout
from io import StringIO

from langchain_core.documents import Document
from langchain_core.outputs import LLMResult

from RAG.generation import StageTimingCallback, print_trace, score_groundedness


class GenerationOutputTests(unittest.TestCase):
    def test_print_trace_shows_importance_tier_and_routed_model(self):
        trace = {
            "query": "what is sql",
            "importance": "standard",
            "retrieval_model": "allam-2-7b",
            "model": "openai/gpt-oss-20b",
            "answer": "SQL means Structured Query Language.",
            "num_chunks_retrieved": 0,
            "retrieved_chunks": [],
            "groundedness": 0.6,
            "timings_ms": {},
            "context_tokens_local_tokenizer": 0,
            "token_budgets": {
                "context_tokens": 8000,
                "answer_tokens": 6080,
                "answer_token_target": 5900,
                "retrieval_query_tokens": 128,
            },
            "token_usage": None,
        }
        output = StringIO()

        with redirect_stdout(output):
            print_trace(trace)

        self.assertIn("importance tier: standard", output.getvalue())
        self.assertIn("retrieval model: allam-2-7b", output.getvalue())
        self.assertIn("routed model: openai/gpt-oss-20b", output.getvalue())
        self.assertIn("Answer: SQL means Structured Query Language.", output.getvalue())
        self.assertIn(
            "Diagnostics (not part of the answer)", output.getvalue()
        )

    def test_callback_reports_provider_token_usage_by_model(self):
        callback = StageTimingCallback()
        callback.on_llm_end(
            LLMResult(
                generations=[],
                llm_output={
                    "model_name": "allam-2-7b",
                    "token_usage": {
                        "prompt_tokens": 14,
                        "completion_tokens": 6,
                        "total_tokens": 20,
                    },
                },
            )
        )

        self.assertEqual(
            callback.token_usage_report(),
            {
                "prompt_tokens": 14,
                "completion_tokens": 6,
                "total_tokens": 20,
                "by_model": {
                    "allam-2-7b": {
                        "prompt_tokens": 14,
                        "completion_tokens": 6,
                        "total_tokens": 20,
                    }
                },
            },
        )

    def test_groundedness_scores_only_the_labeled_resource_section(self):
        answer = """**From your resource**
SQL is used to query and manipulate data.

## Additional background (general knowledge)
SQL supports many additional operations and vendor-specific features.
"""

        self.assertEqual(
            score_groundedness(
                answer,
                [Document(page_content="SQL is used to query and manipulate data.")],
            ),
            1.0,
        )


if __name__ == "__main__":
    unittest.main()
