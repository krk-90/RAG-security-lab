import unittest
from unittest.mock import patch

from langchain_core.documents import Document
from langchain_core.runnables import RunnableLambda

from RAG.retrival import (
    count_context_tokens,
    fit_context_to_token_budget,
    rewrite_retrieval_query,
)


class WordTokenizer:
    def encode(self, text, add_special_tokens=False):
        return text.split()

    def decode(self, token_ids, skip_special_tokens=True):
        return " ".join(token_ids)


class RetrievalPromptTests(unittest.TestCase):
    def test_query_rewrite_uses_low_cost_bounded_model(self):
        rewrite_model = RunnableLambda(lambda _: "sql language")
        with patch(
            "RAG.retrival.get_chat_model",
            return_value=rewrite_model,
        ) as get_chat_model:
            rewritten = rewrite_retrieval_query("What does SQL mean?")

        self.assertEqual(rewritten, "sql language")
        get_chat_model.assert_called_once_with(
            "low",
            max_tokens=128,
            temperature=0.0,
        )

    def test_context_is_trimmed_to_token_budget(self):
        documents = [
            Document(page_content="one two three", metadata={"source": "a"}),
            Document(page_content="four five", metadata={"source": "b"}),
        ]
        tokenizer = WordTokenizer()

        fitted = fit_context_to_token_budget(
            documents,
            token_budget=4,
            tokenizer=tokenizer,
        )

        self.assertEqual(
            [document.page_content for document in fitted],
            [
                "one two three",
                "four",
            ],
        )
        self.assertTrue(fitted[1].metadata["context_truncated"])
        self.assertEqual(
            count_context_tokens(fitted, tokenizer=tokenizer),
            4,
        )


if __name__ == "__main__":
    unittest.main()
