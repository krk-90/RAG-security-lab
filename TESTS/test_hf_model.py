import sys
import unittest
from types import ModuleType
from unittest.mock import Mock, patch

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
            with patch.object(
                hf_model, "_load_model", return_value=FakeModel()
            ) as load_model:
                document_embeddings = hf_model.get_hf_embeddings()
                query_embeddings = hf_model.get_hf_embeddings()

                self.assertIs(document_embeddings, query_embeddings)
                load_model.assert_called_once_with()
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

    def test_cached_model_is_always_loaded_from_local_files(self):
        hf_model._load_model.cache_clear()
        sentence_transformers = ModuleType("sentence_transformers")
        load_model = Mock()
        sentence_transformers.SentenceTransformer = load_model
        try:
            with (
                patch.object(hf_model, "_model_is_cached", return_value=True),
                patch.dict(
                    sys.modules,
                    {"sentence_transformers": sentence_transformers},
                ),
            ):
                hf_model._load_model()
            load_model.assert_called_once_with(
                hf_model.MODEL_NAME,
                cache_folder=str(hf_model.HF_HUB_CACHE),
                local_files_only=True,
            )
        finally:
            hf_model._load_model.cache_clear()

    def test_missing_model_fails_without_calling_loader(self):
        hf_model._load_model.cache_clear()
        sentence_transformers = ModuleType("sentence_transformers")
        load_model = Mock()
        sentence_transformers.SentenceTransformer = load_model
        try:
            with (
                patch.object(hf_model, "_model_is_cached", return_value=False),
                patch.dict(
                    sys.modules,
                    {"sentence_transformers": sentence_transformers},
                ),
                self.assertRaisesRegex(
                    FileNotFoundError, "Populate the cache before running"
                ),
            ):
                hf_model._load_model()
            load_model.assert_not_called()
        finally:
            hf_model._load_model.cache_clear()


if __name__ == "__main__":
    unittest.main()
