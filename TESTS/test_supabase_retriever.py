import unittest
from unittest.mock import ANY, Mock, patch

from RAG.retrival import SupabaseRetriever


class SupabaseRetrieverTests(unittest.TestCase):
    @patch("RAG.retrival.rewrite_retrieval_query", return_value="rewritten question")
    @patch("RAG.retrival.get_hf_embeddings")
    @patch("RAG.retrival.get_supabase_client")
    def test_returns_supabase_rows_as_documents(
        self, get_supabase_client, get_hf_embeddings, rewrite_retrieval_query
    ):
        embeddings = Mock()
        embeddings.embed_query.return_value = [0.25] * 384
        tokenizer = Mock()
        tokenizer.encode.side_effect = lambda text, add_special_tokens=False: (
            text.split()
        )
        tokenizer.decode.side_effect = lambda token_ids, skip_special_tokens=True: (
            " ".join(token_ids)
        )
        embeddings.model = [Mock(tokenizer=tokenizer)]
        get_hf_embeddings.return_value = embeddings

        response = Mock()
        response.data = [
            {
                "id": 42,
                "content": "Relevant text",
                "metadata": {"source": "notes.txt"},
                "similarity": 0.9,
                "search_type": "vector",
                "result_rank": 1,
            },
            {
                "id": 42,
                "content": "Relevant text",
                "metadata": {"source": "notes.txt"},
                "similarity": None,
                "search_type": "text",
                "result_rank": 2,
            },
            {
                "id": 99,
                "content": "Text-only match",
                "metadata": {"source": "glossary.txt"},
                "similarity": None,
                "search_type": "text",
                "result_rank": 1,
            },
        ]
        client = Mock()
        client.rpc.return_value.execute.return_value = response
        get_supabase_client.return_value = client

        documents = SupabaseRetriever(k=3).invoke("question")

        self.assertEqual(len(documents), 2)
        self.assertEqual(documents[0].page_content, "Relevant text")
        self.assertEqual(
            documents[0].metadata,
            {
                "source": "notes.txt",
                "supabase_id": 42,
                "similarity": 0.9,
                "hybrid_score": (1 / 61) + (1 / 62),
            },
        )
        self.assertEqual(documents[1].page_content, "Text-only match")
        self.assertAlmostEqual(
            documents[1].metadata["hybrid_score"],
            1 / 61,
        )
        client.rpc.assert_called_once_with(
            "hybrid_search_candidates",
            {
                "query_text": "rewritten question",
                "query_embedding": [0.25] * 384,
                "candidate_count": 20,
            },
        )
        rewrite_retrieval_query.assert_called_once_with(
            "question",
            callbacks=ANY,
        )


if __name__ == "__main__":
    unittest.main()
