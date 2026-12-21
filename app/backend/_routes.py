import asyncio
import os
import shutil
import tempfile
from contextlib import asynccontextmanager
from pathlib import Path
from typing import List, Optional

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, File, HTTPException, Request, UploadFile, logger
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from langsmith import traceable
from pydantic import Field
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

load_dotenv(dotenv_path=Path(__file__).resolve().parents[2] / ".env", override=True)
FRONTEND_DIR = Path(__file__).resolve().parents[1] / "frontend"
os.environ.setdefault("LANGCHAIN_TRACING_V2", "true")
os.environ.setdefault("LANGCHAIN_PROJECT", "rag-tracing")

if not os.environ.get("LANGCHAIN_API_KEY") and not os.environ.get("LANGSMITH_API_KEY"):
    print("[WARN] LANGCHAIN_API_KEY / LANGSMITH_API_KEY not set — @traceable calls will not report to LangSmith.")

from LLM_GATEWAY.gateway import get_chat_model
from LLM_GATEWAY.hf_model import get_hf_embeddings
from PROCESSING.ingest import load_docs,chunk_documents,store_chunks,search_documents,search_hybrid_rows
from DATABASE.client_opt import get_supabase_client
from