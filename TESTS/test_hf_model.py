import unittest
from unittest.mock import patch

from LLM_GATEWAY import hf_model


class FakeVectors:
    def tolist(self):
        return [[0.0] * hf_model.EMBEDDING_DIMENSION]


class FakeModel:
    def encode(self, texts, normalize_embeddings):
        if normalize_embeddings is not True:
            raise AssertionError("Embeddings must be normalized.")
        return FakeVectors()


class HuggingFaceEmbeddingTests(unittest.TestCase):
    def test_embeddings_share_model_and_return_expected_dimension(self):
        hf_model.get_hf_embeddings.cache_clear()
        try:
            with patch.object(hf_model, "_load_model", return_value=FakeModel()):
                document_embeddings = hf_model.get_hf_embeddings()
                query_embeddings = hf_model.get_hf_embeddings()

                self.assertIs(document_embeddings, query_embeddings)
                self.assertEqual(
                    len(document_embeddings.embed_documents(["text"])[0]),
                    hf_model.EMBEDDING_DIMENSION,
                )
                self.assertEqual(
                    len(document_embeddings.embed_query("query")),
                    hf_model.EMBEDDING_DIMENSION,
                )
        finally:
            hf_model.get_hf_embeddings.cache_clear()


if __name__ == "__main__":
    unittest.main()
