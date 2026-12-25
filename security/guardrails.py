"""PII and credential masking powered by scrubadub's detector engine."""

from functools import lru_cache

import scrubadub
from langchain_core.documents import Document


@lru_cache(maxsize=1)
def _scrubber() -> scrubadub.Scrubber:
    return scrubadub.Scrubber()


def redact_sensitive_text(value: str) -> str:
    """Mask sensitive text using scrubadub's built-in detectors."""
    if not isinstance(value, str):
        raise TypeError("Sensitive text must be a string.")
    return _scrubber().clean(value)


def sanitize_documents(documents: list[Document]) -> list[Document]:
    """Return copies of retrieved documents with sensitive text masked."""
    return [
        Document(
            page_content=redact_sensitive_text(document.page_content),
            metadata={
                key: redact_sensitive_text(value) if isinstance(value, str) else value
                for key, value in document.metadata.items()
            },
            id=document.id,
        )
        for document in documents
    ]


__all__ = ["redact_sensitive_text", "sanitize_documents"]
