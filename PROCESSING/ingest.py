import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone

from dotenv import load_dotenv
from langchain_community.document_loaders import (
    DirectoryLoader,
    PyPDFLoader,
    TextLoader,
    UnstructuredExcelLoader,
    UnstructuredImageLoader,
    UnstructuredWordDocumentLoader,
)
from langchain_text_splitters import RecursiveCharacterTextSplitter

if __package__ in (None, ""):
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from DATABASE.client_opt import get_supabase_client
from LLM_GATEWAY.hf_model import get_hf_embeddings

load_dotenv()

INGEST_LOG_PATH = os.environ.get("INGEST_LOG_PATH", "ingest_traces.jsonl")
SUPABASE_TABLE = "documents"
MATCH_RPC = "match_documents"

class Ingestrace:
    def __init__(self,path:str,chunk_size:int,overlap:int):
        self.run_id = f"ingest_{int(time.time())}"
        self.path = path
        self.chunk_size = chunk_size
        self.overlap = overlap
        self.started_at = datetime.now(timezone.utc).isoformat()
        self.stages = {}
        self.counts = {}
        self.errors = []
        self.chunk_stats = {}

    def record_stage(self,name:str,latency_ms: float):
        self.stages[name] = round(latency_ms, 2)

    def record_error(self, stage: str, source: str, error: Exception):
        self.errors.append({"stage": stage, "source": source, "error": str(error)})
        print(f"  [WARN] {stage} failed for {source}: {error}")
 
    def finish_and_log(self, log_path: str = INGEST_LOG_PATH):
        self.total_latency_ms = round(sum(self.stages.values()), 2)
        record = {
            "run_id": self.run_id,
            "path": self.path,
            "chunk_size": self.chunk_size,
            "chunk_overlap": self.overlap,
            "started_at": self.started_at,
            "stages_ms": self.stages,
            "total_latency_ms": self.total_latency_ms,
            "counts": self.counts,
            "chunk_stats": self.chunk_stats,
            "errors": self.errors,
            "success": len(self.errors) == 0,
        }
        with open(log_path, "a") as f:
            f.write(json.dumps(record) + "\n")
        return record


class timed_stage: 
    def __init__(self, trace: Ingestrace, name: str):
        self.trace = trace
        self.name = name
 
    def __enter__(self):
        self._start = time.perf_counter()
        return self
 
    def __exit__(self, *exc):
        self.trace.record_stage(self.name, (time.perf_counter() - self._start) * 1000)

def load_docs(path: str, trace: Ingestrace):
    documents = []
    if os.path.isdir(path):
        for label, glob, loader_cls in [
            ("pdf", "**/*.pdf", PyPDFLoader),
            ("txt", "**/*.txt", TextLoader),
            ("docx", "**/*.docx", UnstructuredWordDocumentLoader),
            ("excel", "**/*.xlsx", UnstructuredExcelLoader),
            ("image", "**/*.png", UnstructuredImageLoader),
        ]:
            try:
                loaded = DirectoryLoader(path, glob=glob, loader_cls=loader_cls).load()
                documents.extend(loaded)
                trace.counts[f"{label}_files_loaded"] = len(loaded)
            except Exception as e:
                trace.record_error("load_docs", f"{path} ({label})", e)
 
    elif not os.path.exists(path):
        raise FileNotFoundError(f"Input path does not exist: {path}")

    elif path.lower().endswith(".pdf"):
        try:
            documents = PyPDFLoader(path).load()
            trace.counts["pdf_files_loaded"] = len(documents)
        except Exception as e:
            trace.record_error("load_docs", path, e)
 
    elif path.lower().endswith(".txt"):
        try:
            documents = TextLoader(path).load()
            trace.counts["txt_files_loaded"] = len(documents)
        except Exception as e:
            trace.record_error("load_docs", path, e)

    elif path.lower().endswith(".docx"):
        try:
            documents = UnstructuredWordDocumentLoader(path).load()
            trace.counts["docx_files_loaded"] = len(documents)
        except Exception as e:
            trace.record_error("load_docs", path, e)
            raise

    elif path.lower().endswith(".xlsx"):
        try:
            documents = UnstructuredExcelLoader(path).load()
            trace.counts["excel_files_loaded"] = len(documents)
        except Exception as e:
            trace.record_error("load_docs", path, e)

    elif path.lower().endswith(".png"):
        try:
            documents = UnstructuredImageLoader(path).load()
            trace.counts["image_files_loaded"] = len(documents)
        except Exception as e:
            trace.record_error("load_docs", path, e)

    else:
        raise ValueError(f"unsupported file type: {path}.")
 
    trace.counts["documents_loaded"] = len(documents)
    print(f"loaded {len(documents)} documents from {path}")
    return documents

def chunk_documents(documents, trace: Ingestrace, chunk_size=800, over_lap=150):
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=over_lap,
    )
    chunks = splitter.split_documents(documents)
 
    lengths = [len(c.page_content) for c in chunks]
    trace.counts["chunks_created"] = len(chunks)
    trace.chunk_stats = {
        "count": len(chunks),
        "avg_len": round(sum(lengths) / len(lengths), 1) if lengths else 0,
        "min_len": min(lengths) if lengths else 0,
        "max_len": max(lengths) if lengths else 0,
    }
    print(f"split into {len(chunks)} chunks. avg_len={trace.chunk_stats['avg_len']}")
    return chunks


def store_chunks(chunks, trace: Ingestrace):
    if not chunks:
        print("  [WARN] no chunks to store, skipping embed/store step")
        return 0

    try:
        client = get_supabase_client()
        embeddings = get_hf_embeddings().embed_documents(
            [chunk.page_content for chunk in chunks]
        )
        user_id = os.environ.get("SUPABASE_USER_ID")
        rows = []
        for chunk, embedding in zip(chunks, embeddings):
            row = {
                "content": chunk.page_content,
                "metadata": chunk.metadata,
                "embedding": embedding,
            }
            if user_id:
                row["user_id"] = user_id
            rows.append(row)

        stored_count = 0
        for offset in range(0, len(rows), 100):
            batch = rows[offset:offset + 100]
            client.table(SUPABASE_TABLE).insert(batch).execute()
            stored_count += len(batch)
    except Exception as e:
        trace.record_error("store_chunks", SUPABASE_TABLE, e)
        raise

    trace.counts["chunks_stored"] = stored_count
    print(f"Stored {stored_count} chunks in Supabase table '{SUPABASE_TABLE}'")
    return stored_count


def search_documents(query: str, match_count: int = 5):
    if not query.strip():
        raise ValueError("Search query must not be empty.")
    if match_count < 1:
        raise ValueError("match_count must be at least 1.")

    embedding = get_hf_embeddings().embed_query(query)
    response = get_supabase_client().rpc(
        MATCH_RPC,
        {"query_embedding": embedding, "match_count": match_count},
    ).execute()
    return response.data


def main():
    parser = argparse.ArgumentParser()
    operation = parser.add_mutually_exclusive_group(required=True)
    operation.add_argument("--path", help="File or folder to ingest")
    operation.add_argument("--query", help="Search stored documents in Supabase")
    parser.add_argument("--chunk-size", type=int, default=800)
    parser.add_argument("--overlap", type=int, default=150)
    parser.add_argument("--top-k", type=int, default=5, help="Number of search matches")
    parser.add_argument("--log-path", default=INGEST_LOG_PATH, help="Where to write ingest trace JSONL")
    args = parser.parse_args()

    if args.query is not None:
        results = search_documents(args.query, args.top_k)
        print(json.dumps(results, indent=2, default=str))
        return

    trace = Ingestrace(args.path, args.chunk_size, args.overlap)

    with timed_stage(trace, "load_docs"):
        documents = load_docs(args.path, trace)

    with timed_stage(trace, "chunk_documents"):
        chunks = chunk_documents(documents, trace, args.chunk_size, args.overlap)

    with timed_stage(trace, "store_chunks"):
        store_chunks(chunks, trace)

    record = trace.finish_and_log(args.log_path)

    print("\n--- ingestion trace ---")
    print(json.dumps(record, indent=2))
    print(f"\ningestion completed in {record['total_latency_ms']} ms "
          f"({'with errors' if record['errors'] else 'no errors'}).")


if __name__ == "__main__":
    main()