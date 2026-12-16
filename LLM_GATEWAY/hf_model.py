from functools import lru_cache

from langchain_core.embeddings import Embeddings
from sentence_transformers import SentenceTransformer

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
EMBEDDING_DIMENSION = 384


@lru_cache(maxsize=1)
def _load_model():
    print(f"Loading Hugging Face embedding model {MODEL_NAME}...", flush=True)
    return SentenceTransformer(MODEL_NAME)


class HuggingFaceEmbeddings(Embeddings):
    def __init__(self):
        self.model = _load_model()

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        vectors = self.model.encode(texts, normalize_embeddings=True)
        embeddings = vectors.tolist()
        if any(len(embedding) != EMBEDDING_DIMENSION for embedding in embeddings):
            raise ValueError(
                f"{MODEL_NAME} must produce {EMBEDDING_DIMENSION}-dimensional embeddings."
            )
        return embeddings

    def embed_query(self, text: str) -> list[float]:
        return self.embed_documents([text])[0]


@lru_cache(maxsize=1)
def get_hf_embeddings() -> HuggingFaceEmbeddings:
    return HuggingFaceEmbeddings()