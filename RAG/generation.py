import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone
from typing import Any

from dotenv import load_dotenv
from langchain_classic.chains import create_retrieval_chain
from langchain_classic.chains.combine_documents import create_stuff_documents_chain
from langchain_core.callbacks import (
    BaseCallbackHandler,
)
from langchain_core.prompts import PromptTemplate

if __package__ in (None, ""):
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from _prompt import (
    ANSWER_TOKEN_BUDGET,
    ANSWER_TOKEN_TARGET,
    CONTEXT_TOKEN_BUDGET,
    RAG_PROMPT,
    RETRIEVAL_QUERY_TOKEN_BUDGET,
)
from DATABASE.client_opt import get_supabase_client
from LLM_GATEWAY.gateway import (
    IMPORTANCE_LEVELS,
    Importance,
    get_chat_model,
    get_model_for_importance,
)
from RAG.retrival import RETRIEVAL_IMPORTANCE, SupabaseRetriever, count_context_tokens
from security.guardrails import redact_sensitive_text

__all__ = ["get_supabase_client"]

load_dotenv()

QUERY_LOG_PATH = os.environ.get("QUERY_LOG_PATH", "query_traces.jsonl")


class StageTimingCallback(BaseCallbackHandler):
    def __init__(self):
        self.timings = {}
        self._retriever_start = None
        self._llm_start = None
        self.token_usage = {
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "total_tokens": 0,
        }
        self.token_usage_by_model: dict[str, dict[str, int]] = {}
        self._has_token_usage = False

    def on_retriever_start(self, serialized, query, **kwargs):
        self._retriever_start = time.perf_counter()

    def on_retriever_end(self, documents, **kwargs):
        if self._retriever_start is not None:
            self.timings["retrieval_ms"] = round(
                (time.perf_counter() - self._retriever_start) * 1000, 2
            )

    # Chat models emit on_chat_model_start rather than on_llm_start
    def on_chat_model_start(self, serialized, messages, **kwargs):
        self._llm_start = time.perf_counter()

    def on_llm_start(self, serialized, prompts, **kwargs):
        self._llm_start = time.perf_counter()

    def on_llm_end(self, response, **kwargs):
        if self._llm_start is not None:
            self.timings["generation_ms"] = round(
                (time.perf_counter() - self._llm_start) * 1000, 2
            )

        llm_output = response.llm_output
        if not isinstance(llm_output, dict):
            return
        usage = llm_output.get("token_usage")
        if not isinstance(usage, dict):
            return

        counts = {
            "prompt_tokens": usage.get("prompt_tokens"),
            "completion_tokens": usage.get("completion_tokens"),
            "total_tokens": usage.get("total_tokens"),
        }
        if any(
            not isinstance(value, int) or isinstance(value, bool)
            for value in counts.values()
        ):
            return

        model_name = llm_output.get("model_name")
        if not isinstance(model_name, str) or not model_name:
            model_name = "unknown"
        model_counts = self.token_usage_by_model.setdefault(
            model_name,
            {
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "total_tokens": 0,
            },
        )
        for key, value in counts.items():
            self.token_usage[key] += value
            model_counts[key] += value
        self._has_token_usage = True

    def token_usage_report(self) -> dict[str, Any] | None:
        if not self._has_token_usage:
            return None
        return {
            **self.token_usage,
            "by_model": self.token_usage_by_model,
        }


def score_groundedness(answer: str, context_docs: list) -> float:
    lowered_answer = answer.casefold()
    background_marker = "additional background (general knowledge)"
    background_start = lowered_answer.find(background_marker)
    if background_start >= 0:
        answer = answer[:background_start]
        lowered_answer = answer.casefold()

    source_marker = "from your resource"
    source_start = lowered_answer.find(source_marker)
    if source_start >= 0:
        answer = answer[source_start + len(source_marker) :].strip("*# \t\r\n:")

    context_words = set()
    for d in context_docs:
        context_words.update(d.page_content.lower().split())
    answer_words = set(answer.lower().split())
    if not answer_words:
        return 0.0
    return round(len(answer_words & context_words) / len(answer_words), 3)


def get_rag_chain(
    k: int = 4,
    *,
    importance: Importance,
):
    llm_model = get_chat_model(
        importance,
        max_tokens=ANSWER_TOKEN_BUDGET,
    )
    retriever = SupabaseRetriever(k=k)

    document_prompt = PromptTemplate.from_template(
        "Document ID: {supabase_id}\nSource: {source}\nContent:\n{page_content}"
    )
    combine_docs_chain = create_stuff_documents_chain(
        llm_model,
        RAG_PROMPT,
        document_prompt=document_prompt,
    )
    rag_chain = create_retrieval_chain(retriever, combine_docs_chain)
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

    safe_query = redact_sensitive_text(query)
    result = rag_chain.invoke({"input": safe_query}, config={"callbacks": [callback]})

    total_ms = round((time.perf_counter() - total_start) * 1000, 2)
    answer = redact_sensitive_text(result["answer"])
    context_docs = result.get("context", [])

    retrieved = [
        {
            "source": redact_sensitive_text(doc.metadata.get("source", "unknown")),
            "page": doc.metadata.get("page"),
            "snippet": redact_sensitive_text(doc.page_content[:200]),
        }
        for doc in context_docs
    ]

    trace = {
        "query": safe_query,
        "answer": answer,
        "importance": importance,
        "retrieval_model": get_model_for_importance(RETRIEVAL_IMPORTANCE),
        "model": get_model_for_importance(importance),
        "started_at": started_at,
        "retrieved_chunks": retrieved,
        "num_chunks_retrieved": len(context_docs),
        "context_tokens_local_tokenizer": count_context_tokens(context_docs),
        "token_budgets": {
            "context_tokens": CONTEXT_TOKEN_BUDGET,
            "answer_tokens": ANSWER_TOKEN_BUDGET,
            "answer_token_target": ANSWER_TOKEN_TARGET,
            "retrieval_query_tokens": RETRIEVAL_QUERY_TOKEN_BUDGET,
        },
        "token_usage": callback.token_usage_report(),
        "groundedness": score_groundedness(answer, context_docs),
        "timings_ms": {
            **callback.timings,
            "total_ms": total_ms,
            "unaccounted_ms": round(total_ms - sum(callback.timings.values()), 2)
            if callback.timings
            else total_ms,
        },
    }

    with open(log_path, "a") as f:
        f.write(json.dumps(trace) + "\n")

    return trace


def print_trace(trace: dict):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="backslashreplace")
    print(f"\nQ: {trace['query']}")
    print(f"importance tier: {trace['importance']}")
    print(f"retrieval model: {trace['retrieval_model']}")
    print(f"routed model: {trace['model']}")
    print(f"Answer: {trace['answer']}")
    print("\n--- Diagnostics (not part of the answer) ---")
    print(
        "context tokens (local embedding tokenizer): "
        f"{trace['context_tokens_local_tokenizer']}/"
        f"{trace['token_budgets']['context_tokens']}"
    )
    print(f"token budgets: {trace['token_budgets']}")
    print(f"provider token usage: {trace['token_usage']}")
    print(f"\nretrieved {trace['num_chunks_retrieved']} chunks:")
    for c in trace["retrieved_chunks"]:
        page_info = f" (page {c['page']})" if c["page"] is not None else ""
        print(f"  - {c['source']}{page_info}: {c['snippet']!r}...")
    print(f"\ngroundedness: {trace['groundedness']}")
    print(f"timings: {trace['timings_ms']}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--query", help="Single question to ask. Omit for interactive mode."
    )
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
                print(
                    f"Invalid importance. Choose one of: {', '.join(IMPORTANCE_LEVELS)}.\n"
                )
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
            print(
                f"   (groundedness={trace['groundedness']}, "
                f"importance={trace['importance']}, model={trace['model']}, "
                f"retrieval={trace['timings_ms'].get('retrieval_ms')}ms, "
                f"generation={trace['timings_ms'].get('generation_ms')}ms)\n"
            )
            print(
                f"   context tokens="
                f"{trace['context_tokens_local_tokenizer']}/"
                f"{trace['token_budgets']['context_tokens']} "
                f"(local tokenizer), provider usage={trace['token_usage']}\n"
            )
        except KeyboardInterrupt:
            print("\nexiting.")
            break


if __name__ == "__main__":
    main()
