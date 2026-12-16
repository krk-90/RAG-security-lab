import unittest
from unittest.mock import Mock, patch

from RAG.generation import SupabaseRetriever


class SupabaseRetrieverTests(unittest.TestCase):
    @patch("RAG.generation.get_hf_embeddings")
    @patch("RAG.generation.get_supabase_client")
    def test_returns_supabase_rows_as_documents(
        self, get_supabase_client, get_hf_embeddings
    ):
        embeddings = Mock()
        embeddings.embed_query.return_value = [0.25] * 384
        get_hf_embeddings.return_value = embeddings

        response = Mock()
        response.data = [
            {
                "id": 42,
                "content": "Relevant text",
                "metadata": {"source": "notes.txt"},
                "similarity": 0.9,
            }
        ]
        client = Mock()
        client.rpc.return_value.execute.return_value = response
        get_supabase_client.return_value = client

        documents = SupabaseRetriever(k=3).invoke("question")

        self.assertEqual(len(documents), 1)
        self.assertEqual(documents[0].page_content, "Relevant text")
        self.assertEqual(
            documents[0].metadata,
            {"source": "notes.txt", "supabase_id": 42, "similarity": 0.9},
        )
        client.rpc.assert_called_once_with(
            "match_documents",
            {"query_embedding": [0.25] * 384, "match_count": 3},
        )


if __name__ == "__main__":
    unittest.main()
