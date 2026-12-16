import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone

from dotenv import load_dotenv
from langchain_classic.chains import create_retrieval_chain
from langchain_classic.chains.combine_documents import create_stuff_documents_chain
from langchain_core.callbacks import (
    BaseCallbackHandler,
    CallbackManagerForRetrieverRun,
)
from langchain_core.documents import Document
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.retrievers import BaseRetriever

if __package__ in (None, ""):
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from DATABASE.client_opt import get_supabase_client
from LLM_GATEWAY.gateway import (
    IMPORTANCE_LEVELS,
    Importance,
    get_chat_model,
    get_model_for_importance,
)
from LLM_GATEWAY.hf_model import get_hf_embeddings

__all__ = ["get_supabase_client"]

load_dotenv()

QUERY_LOG_PATH = os.environ.get("QUERY_LOG_PATH", "query_traces.jsonl")
MATCH_RPC = "match_documents"

PROMPT_TEMPLATE = """You are a helpful assistant answering questions based on the
provided context. If the answer isn't in the context, say you don't know —
do not make up information.
 
Context:
{context}
 
Question: {input}
 
Answer:
"""
class StageTimingCallback(BaseCallbackHandler):
    def __init__(self):
        self.timings = {}
        self._retriever_start = None
        self._llm_start = None
 
    def on_retriever_start(self, serialized, query, **kwargs):
        self._retriever_start = time.perf_counter()
 
    def on_retriever_end(self, documents, **kwargs):
        if self._retriever_start is not None:
            self.timings["retrieval_ms"] = round((time.perf_counter() - self._retriever_start) * 1000, 2)
 
    # Chat models emit on_chat_model_start rather than on_llm_start
    def on_chat_model_start(self, serialized, messages, **kwargs):
        self._llm_start = time.perf_counter()
 
    def on_llm_start(self, serialized, prompts, **kwargs):
        self._llm_start = time.perf_counter()
 
    def on_llm_end(self, response, **kwargs):
        if self._llm_start is not None:
            self.timings["generation_ms"] = round((time.perf_counter() - self._llm_start) * 1000, 2)
 
def score_groundedness(answer: str, context_docs: list) -> float:
    context_words = set()
    for d in context_docs:
        context_words.update(d.page_content.lower().split())
    answer_words = set(answer.lower().split())
    if not answer_words:
        return 0.0
    return round(len(answer_words & context_words) / len(answer_words), 3)
 

class SupabaseRetriever(BaseRetriever):
    k: int = 4

    def _get_relevant_documents(
        self,
        query: str,
        *,
        run_manager: CallbackManagerForRetrieverRun,
    ) -> list[Document]:
        if not query.strip():
            raise ValueError("Search query must not be empty.")
        if self.k < 1:
            raise ValueError("k must be at least 1.")

        embedding = get_hf_embeddings().embed_query(query)
        response = get_supabase_client().rpc(
            MATCH_RPC,
            {"query_embedding": embedding, "match_count": self.k},
        ).execute()

        documents = []
        for row in response.data:
            content = row.get("content")
            if not isinstance(content, str):
                raise ValueError("Supabase match_documents returned invalid content.")

            metadata = row.get("metadata")
            if metadata is None:
                metadata = {}
            if not isinstance(metadata, dict):
                raise ValueError("Supabase match_documents returned invalid metadata.")
            metadata = dict(metadata)
            if row.get("id") is not None:
                metadata["supabase_id"] = row["id"]
            if row.get("similarity") is not None:
                metadata["similarity"] = row["similarity"]
            documents.append(Document(page_content=content, metadata=metadata))

        return documents

def get_rag_chain(
    k: int = 4,
    *,
    importance: Importance,
):
    llm_model = get_chat_model(importance)
    retriever = SupabaseRetriever(k=k)

    prompt = ChatPromptTemplate.from_template(PROMPT_TEMPLATE)
    combine_docs_chain = create_stuff_documents_chain(llm_model,prompt)
    rag_chain = create_retrieval_chain(retriever,combine_docs_chain)
    return rag_chain

def ask(
    rag_chain,
    query: str,
    log_path: str = QUERY_LOG_PATH,
    *,
    importance: Importance,
) -> dict:
    callback = StageTimingCallback()
    started_at = datetime.now(timezone.utc).isoformat()
    total_start = time.perf_counter()
 
    result = rag_chain.invoke({"input": query}, config={"callbacks": [callback]})
 
    total_ms = round((time.perf_counter() - total_start) * 1000, 2)
    answer = result["answer"]
    context_docs = result.get("context", [])
 
    retrieved = [
        {
            "source": doc.metadata.get("source", "unknown"),
            "page": doc.metadata.get("page"),
            "snippet": doc.page_content[:200],
        }
        for doc in context_docs
    ]
 
    trace = {
        "query": query,
        "answer": answer,
        "importance": importance,
        "model": get_model_for_importance(importance),
        "started_at": started_at,
        "retrieved_chunks": retrieved,
        "num_chunks_retrieved": len(context_docs),
        "groundedness": score_groundedness(answer, context_docs),
        "timings_ms": {
            **callback.timings,
            "total_ms": total_ms,
            "unaccounted_ms": round(
                total_ms - sum(callback.timings.values()), 2
            ) if callback.timings else total_ms,
        },
    }
 
    with open(log_path, "a") as f:
        f.write(json.dumps(trace) + "\n")
 
    return trace
 
 
def print_trace(trace: dict):
    print(f"\nQ: {trace['query']}")
    print(f"A: {trace['answer']}")
    print(f"\nretrieved {trace['num_chunks_retrieved']} chunks:")
    for c in trace["retrieved_chunks"]:
        page_info = f" (page {c['page']})" if c["page"] is not None else ""
        print(f"  - {c['source']}{page_info}: {c['snippet']!r}...")
    print(f"\ngroundedness: {trace['groundedness']}")
    print(f"timings: {trace['timings_ms']}")
 
 
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--query", help="Single question to ask. Omit for interactive mode.")
    parser.add_argument("--k", type=int, default=4, help="number of chunks to retrieve")
    parser.add_argument("--log-path", default=QUERY_LOG_PATH)
    parser.add_argument(
        "--importance",
        choices=IMPORTANCE_LEVELS,
        help="importance tier for --query; interactive mode asks for each query",
    )
    args = parser.parse_args()
 
    if args.query:
        if args.importance is None:
            parser.error("--importance is required when using --query.")
        rag_chain = get_rag_chain(k=args.k, importance=args.importance)
        trace = ask(
            rag_chain,
            args.query,
            args.log_path,
            importance=args.importance,
        )
        print_trace(trace)
        return
 
    if args.importance is not None:
        parser.error("--importance is only accepted with --query.")

    print("Interactive mode. Searching Supabase documents. Ctrl+C to exit.\n")
    while True:
        try:
            query = input("Q: ").strip()
            if not query:
                continue
            importance = input("Importance [low/standard/high]: ").strip().lower()
            if importance not in IMPORTANCE_LEVELS:
                print(f"Invalid importance. Choose one of: {', '.join(IMPORTANCE_LEVELS)}.\n")
                continue
            rag_chain = get_rag_chain(
                k=args.k,
                importance=importance,
            )
            trace = ask(
                rag_chain,
                query,
                args.log_path,
                importance=importance,
            )
            print(f"A: {trace['answer']}")
            print(f"   (groundedness={trace['groundedness']}, "
                  f"importance={trace['importance']}, model={trace['model']}, "
                  f"retrieval={trace['timings_ms'].get('retrieval_ms')}ms, "
                  f"generation={trace['timings_ms'].get('generation_ms')}ms)\n")
        except KeyboardInterrupt:
            print("\nexiting.")
            break
 
 
if __name__ == "__main__":
    main()