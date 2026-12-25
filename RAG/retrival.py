import os
import sys
from typing import Any

from langchain_core.callbacks import CallbackManagerForRetrieverRun
from langchain_core.documents import Document
from langchain_core.output_parsers import StrOutputParser
from langchain_core.retrievers import BaseRetriever

if __package__ in (None, ""):
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from DATABASE.client_opt import get_supabase_client
from LLM_GATEWAY.gateway import get_chat_model
from LLM_GATEWAY.hf_model import get_hf_embeddings
from security.guardrails import redact_sensitive_text, sanitize_documents
from _prompt import (
    CONTEXT_TOKEN_BUDGET,
    RETRIEVAL_PROMPT,
    RETRIEVAL_QUERY_TOKEN_BUDGET,
)

HYBRID_CANDIDATES_RPC = "hybrid_search_candidates"
RETRIEVAL_IMPORTANCE = "low"
RRF_K = 60


def rewrite_retrieval_query(query: str, *, callbacks: Any = None) -> str:
    if not query.strip():
        raise ValueError("Search query must not be empty.")

    rewrite_chain = (
        RETRIEVAL_PROMPT
        | get_chat_model(
            RETRIEVAL_IMPORTANCE,
            max_tokens=RETRIEVAL_QUERY_TOKEN_BUDGET,
            temperature=0.0,
        )
        | StrOutputParser()
    )
    config = {"callbacks": callbacks} if callbacks is not None else None
    safe_query = redact_sensitive_text(query)
    rewritten_query = rewrite_chain.invoke({"query": safe_query}, config=config).strip()
    if not rewritten_query:
        raise ValueError("The retrieval query rewrite returned an empty query.")
    return rewritten_query


def reciprocal_rank_fusion(
    candidate_rows: list[dict[str, Any]],
    *,
    top_k: int,
    rrf_k: int = RRF_K,
) -> list[dict[str, Any]]:
    if top_k < 1:
        raise ValueError("top_k must be at least 1.")
    if rrf_k < 0:
        raise ValueError("rrf_k must not be negative.")

    fused: dict[int, dict[str, Any]] = {}
    seen_modalities: dict[int, set[str]] = {}

    for row in candidate_rows:
        if not isinstance(row, dict):
            raise ValueError("Hybrid search returned an invalid candidate row.")

        document_id = row.get("id")
        if not isinstance(document_id, int) or isinstance(document_id, bool):
            raise ValueError("Hybrid search returned an invalid document id.")

        modality = row.get("search_type")
        if modality not in {"vector", "text"}:
            raise ValueError("Hybrid search returned an invalid search type.")

        rank = row.get("result_rank")
        if not isinstance(rank, int) or isinstance(rank, bool) or rank < 1:
            raise ValueError("Hybrid search returned an invalid result rank.")

        content = row.get("content")
        if not isinstance(content, str):
            raise ValueError("Hybrid search returned invalid content.")

        metadata = row.get("metadata")
        if metadata is None:
            metadata = {}
        if not isinstance(metadata, dict):
            raise ValueError("Hybrid search returned invalid metadata.")

        modalities = seen_modalities.setdefault(document_id, set())
        if modality in modalities:
            raise ValueError(
                "Hybrid search returned a document more than once for one search type."
            )
        modalities.add(modality)

        result = fused.get(document_id)
        if result is None:
            result = {
                "id": document_id,
                "content": content,
                "metadata": dict(metadata),
                "similarity": None,
                "hybrid_score": 0.0,
            }
            fused[document_id] = result

        similarity = row.get("similarity")
        if similarity is not None:
            result["similarity"] = similarity
        result["hybrid_score"] += 1.0 / (rrf_k + rank)

    return sorted(
        fused.values(),
        key=lambda result: (-result["hybrid_score"], result["id"]),
    )[:top_k]


def search_hybrid_rows(
    query: str,
    match_count: int = 5,
    *,
    callbacks: Any = None,
) -> list[dict[str, Any]]:
    if not query.strip():
        raise ValueError("Search query must not be empty.")
    if match_count < 1:
        raise ValueError("match_count must be at least 1.")

    rewritten_query = rewrite_retrieval_query(query, callbacks=callbacks)
    candidate_count = max(match_count * 4, 20)
    embedding = get_hf_embeddings().embed_query(rewritten_query)
    response = (
        get_supabase_client()
        .rpc(
            HYBRID_CANDIDATES_RPC,
            {
                "query_text": rewritten_query,
                "query_embedding": embedding,
                "candidate_count": candidate_count,
            },
        )
        .execute()
    )
    return reciprocal_rank_fusion(response.data, top_k=match_count)


def hybrid_search(
    query: str,
    match_count: int = 5,
    *,
    callbacks: Any = None,
) -> list[Document]:
    rows = search_hybrid_rows(query, match_count, callbacks=callbacks)
    documents = []

    for row in rows:
        metadata = dict(row["metadata"])
        metadata.setdefault("source", "unknown")
        metadata["supabase_id"] = row["id"]
        if row["similarity"] is not None:
            metadata["similarity"] = row["similarity"]
        metadata["hybrid_score"] = row["hybrid_score"]
        documents.append(Document(page_content=row["content"], metadata=metadata))

    return documents


def _context_tokenizer():
    embedding_model = get_hf_embeddings().model
    return embedding_model[0].tokenizer


def count_context_tokens(
    documents: list[Document],
    *,
    tokenizer: Any = None,
) -> int:
    if not documents:
        return 0
    tokenizer = tokenizer or _context_tokenizer()
    return sum(
        len(tokenizer.encode(document.page_content, add_special_tokens=False))
        for document in documents
    )


def fit_context_to_token_budget(
    documents: list[Document],
    token_budget: int = CONTEXT_TOKEN_BUDGET,
    *,
    tokenizer: Any = None,
) -> list[Document]:
    if token_budget < 0:
        raise ValueError("token_budget must not be negative.")
    if not documents or token_budget == 0:
        return []

    tokenizer = tokenizer or _context_tokenizer()
    remaining_tokens = token_budget
    fitted_documents = []

    for document in documents:
        token_ids = tokenizer.encode(
            document.page_content,
            add_special_tokens=False,
        )
        if len(token_ids) <= remaining_tokens:
            fitted_documents.append(document)
            remaining_tokens -= len(token_ids)
            continue

        if remaining_tokens:
            truncated_content = tokenizer.decode(
                token_ids[:remaining_tokens],
                skip_special_tokens=True,
            )
            while (
                truncated_content
                and len(
                    tokenizer.encode(
                        truncated_content,
                        add_special_tokens=False,
                    )
                )
                > remaining_tokens
            ):
                token_ids = token_ids[: max(remaining_tokens - 1, 0)]
                truncated_content = tokenizer.decode(
                    token_ids,
                    skip_special_tokens=True,
                )
            if truncated_content:
                metadata = dict(document.metadata)
                metadata["context_truncated"] = True
                fitted_documents.append(
                    Document(page_content=truncated_content, metadata=metadata)
                )
        break

    return fitted_documents


class SupabaseRetriever(BaseRetriever):
    k: int = 4

    def _get_relevant_documents(
        self,
        query: str,
        *,
        run_manager: CallbackManagerForRetrieverRun,
    ) -> list[Document]:
        documents = hybrid_search(
            query,
            match_count=self.k,
            callbacks=run_manager.get_child(),
        )
        fitted = fit_context_to_token_budget(documents)
        return sanitize_documents(fitted)


__all__ = [
    "HYBRID_CANDIDATES_RPC",
    "RRF_K",
    "RETRIEVAL_IMPORTANCE",
    "SupabaseRetriever",
    "count_context_tokens",
    "fit_context_to_token_budget",
    "hybrid_search",
    "reciprocal_rank_fusion",
    "rewrite_retrieval_query",
    "search_hybrid_rows",
]
