import os
from functools import lru_cache
from pathlib import Path

from langchain_core.embeddings import Embeddings
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")


def _resolve_cache_dir(variable: str, default: Path) -> Path:
    configured = os.environ.get(variable, "").strip()
    path = Path(configured).expanduser() if configured else default
    if not path.is_absolute():
        path = PROJECT_ROOT / path
    return path.resolve()


HF_HOME = _resolve_cache_dir(
    "HF_HOME",
    Path.home() / ".cache" / "huggingface",
)
HF_HUB_CACHE = _resolve_cache_dir("HF_HUB_CACHE", HF_HOME / "hub")
os.environ["HF_HOME"] = str(HF_HOME)
os.environ["HF_HUB_CACHE"] = str(HF_HUB_CACHE)

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
EMBEDDING_DIMENSION = 384


def _model_is_cached() -> bool:
    from huggingface_hub import try_to_load_from_cache

    cached_modules = try_to_load_from_cache(
        MODEL_NAME,
        "modules.json",
        cache_dir=str(HF_HUB_CACHE),
    )
    return isinstance(cached_modules, str) and Path(cached_modules).is_file()


@lru_cache(maxsize=1)
def _load_model():
    if not _model_is_cached():
        raise FileNotFoundError(
            f"{MODEL_NAME} is not present in the Hugging Face cache at "
            f"{HF_HUB_CACHE}. Populate the cache before running this application."
        )

    from sentence_transformers import SentenceTransformer

    print(
        f"Loading Hugging Face embedding model {MODEL_NAME} from local cache...",
        flush=True,
    )
    return SentenceTransformer(
        MODEL_NAME,
        cache_folder=str(HF_HUB_CACHE),
        local_files_only=True,
    )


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
