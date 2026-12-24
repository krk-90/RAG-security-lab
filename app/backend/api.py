from __future__ import annotations
import os, sys, tempfile, time, uuid
from pathlib import Path
from typing import Annotated, Any
ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path: sys.path.insert(0, str(ROOT))
from dotenv import load_dotenv
load_dotenv(ROOT / ".env")
from fastapi import Depends, FastAPI, File, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address
from supabase import Client, create_client
from security.auth.outh import require_verified_email
from langchain_classic.chains import create_retrieval_chain
from langchain_classic.chains.combine_documents import create_stuff_documents_chain
from LLM_GATEWAY.gateway import IMPORTANCE_LEVELS, get_chat_model
from LLM_GATEWAY.hf_model import get_hf_embeddings
from PROCESSING.ingest import load_docs, chunk_documents, Ingestrace
from _prompt import RAG_PROMPT, CONTEXT_TOKEN_BUDGET
from RAG.retrival import reciprocal_rank_fusion, fit_context_to_token_budget
from langchain_core.documents import Document
from langchain_core.retrievers import BaseRetriever
from langchain_core.callbacks import CallbackManagerForRetrieverRun

MAX_UPLOAD_BYTES = int(os.getenv("MAX_UPLOAD_BYTES", str(10 * 1024 * 1024)))
ALLOWED_EXTENSIONS = {".pdf", ".txt", ".docx", ".xlsx", ".png"}
limiter = Limiter(key_func=get_remote_address)
app = FastAPI(title="RAG Security Lab API", version="0.1.0")
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
origins = [x.strip() for x in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",") if x.strip()]
app.add_middleware(CORSMiddleware, allow_origins=origins, allow_credentials=True, allow_methods=["GET","POST","OPTIONS"], allow_headers=["Authorization","Content-Type","X-Request-ID"])

class ChatRequest(BaseModel):
    query: str = Field(min_length=3, max_length=4000)
    importance: str = "standard"
    k: int = Field(default=4, ge=1, le=10)

def auth_context(request: Request) -> tuple[dict, Client]:
    header = request.headers.get("Authorization", "")
    if not header.startswith("Bearer "): raise HTTPException(401, "Bearer token required.")
    token = header[7:].strip()
    url = os.getenv("SUPABASE_URL")
    # Accept the documented server setting and the explicit anon-key alias.
    key = os.getenv("SUPABASE_ANON_KEY") or os.getenv("SUPABASE_KEY")
    if not url or not key: raise HTTPException(503, "Supabase URL and anon key are required.")
    try:
        client = create_client(url, key)
        user = client.auth.get_user(token).user
        if not user or not user.id: raise ValueError("No user")
        # Enforce verification centrally so every endpoint using current_user
        # or user_db applies the same gate.
        require_verified_email(user)
        client.postgrest.auth(token)
        return {"id": str(user.id), "email": getattr(user, "email", None), "email_verified": True}, client
    except HTTPException:
        raise
    except Exception: raise HTTPException(401, "Invalid or expired Supabase access token.")

def current_user(ctx: Annotated[tuple[dict, Client], Depends(auth_context)]) -> dict: return ctx[0]
def user_db(ctx: Annotated[tuple[dict, Client], Depends(auth_context)]) -> Client: return ctx[1]

class UserRetriever(BaseRetriever):
    db: Any
    k: int = 4
    def _get_relevant_documents(self, query: str, *, run_manager: CallbackManagerForRetrieverRun) -> list[Document]:
        from RAG.retrival import rewrite_retrieval_query
        rewritten = rewrite_retrieval_query(query, callbacks=run_manager.get_child())
        embedding = get_hf_embeddings().embed_query(rewritten)
        rows = self.db.rpc("hybrid_search_candidates", {
            "query_text": rewritten, "query_embedding": embedding,
            "candidate_count": max(self.k * 4, 20)
        }).execute().data or []
        fused = reciprocal_rank_fusion(rows, top_k=self.k)
        docs = [Document(page_content=r["content"], metadata={**r["metadata"], "supabase_id":r["id"], "hybrid_score":r["hybrid_score"]}) for r in fused]
        return fit_context_to_token_budget(docs, CONTEXT_TOKEN_BUDGET)

@app.middleware("http")
async def request_context(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
    request.state.request_id = request_id
    started = time.perf_counter()
    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Response-Time-Ms"] = str(round((time.perf_counter()-started)*1000, 2))
    return response

@app.get("/api/health")
def health(): return {"status":"ok","service":"rag-security-lab-api","version":app.version}

@app.get("/api/v1/me")
def me(user: Annotated[dict, Depends(current_user)]): return user

@app.get("/api/v1/documents")
@limiter.limit("60/minute")
def list_documents(request: Request, user: Annotated[dict, Depends(current_user)], db: Annotated[Client, Depends(user_db)]):
    try:
        rows = db.table("documents").select("id,content,metadata").order("id", desc=True).limit(100).execute().data or []
        return {"items":[{"id":r["id"],"name":(r.get("metadata") or {}).get("source","Untitled document"),"preview":(r.get("content") or "")[:180]} for r in rows],"count":len(rows)}
    except Exception as exc: raise HTTPException(500, f"Could not load documents: {type(exc).__name__}")

@app.post("/api/v1/documents/upload")
@limiter.limit("10/minute")
async def upload_document(request: Request, file: UploadFile = File(...), user: dict = Depends(current_user), db: Client = Depends(user_db)):
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS: raise HTTPException(415, "Unsupported file type.")
    data = await file.read(MAX_UPLOAD_BYTES + 1)
    if not data: raise HTTPException(400, "Uploaded file is empty.")
    if len(data) > MAX_UPLOAD_BYTES: raise HTTPException(413, "File exceeds upload size limit.")
    filename = Path(file.filename or "upload").name[:180]
    with tempfile.TemporaryDirectory(prefix="rag-upload-") as tmp:
        path = Path(tmp) / (uuid.uuid4().hex + suffix)
        path.write_bytes(data)
        trace = Ingestrace(filename, 800, 150)
        try:
            docs = load_docs(str(path), trace)
            if not docs: raise HTTPException(422, "No readable text extracted.")
            for doc in docs: doc.metadata = {**(doc.metadata or {}), "source":filename, "owner_id":user["id"]}
            chunks = chunk_documents(docs, trace, 800, 150)
            vectors = get_hf_embeddings().embed_documents([c.page_content for c in chunks])
            rows = [{"content":c.page_content,"metadata":c.metadata,"embedding":v,"user_id":user["id"]} for c,v in zip(chunks,vectors)]
            for offset in range(0,len(rows),50): db.table("documents").insert(rows[offset:offset+50]).execute()
            return {"status":"ingested","filename":filename,"chunks_created":len(chunks)}
        except HTTPException: raise
        except Exception as exc: raise HTTPException(500, f"Ingestion failed: {type(exc).__name__}")

@app.post("/api/v1/chat")
@limiter.limit("20/minute")
def chat(payload: ChatRequest, request: Request, user: Annotated[dict, Depends(current_user)], db: Annotated[Client, Depends(user_db)]):
    if payload.importance not in IMPORTANCE_LEVELS: raise HTTPException(422, "Invalid importance tier.")
    try:
        retriever = UserRetriever(db=db, k=payload.k)
        llm = get_chat_model(payload.importance)
        chain = create_retrieval_chain(retriever, create_stuff_documents_chain(llm, RAG_PROMPT))
        started = time.perf_counter()
        result = chain.invoke({"input":payload.query})
        docs = result.get("context", [])
        return {"answer":result.get("answer",""),"sources":[{"source":d.metadata.get("source","unknown"),"page":d.metadata.get("page"),"snippet":d.page_content[:240]} for d in docs],"diagnostics":{"retrieved_chunks":len(docs),"latency_ms":round((time.perf_counter()-started)*1000,2),"importance":payload.importance,"request_id":request.state.request_id}}
    except Exception as exc: raise HTTPException(502, f"RAG request failed: {type(exc).__name__}")

@app.get("/api/v1/security/overview")
def security_overview(user: Annotated[dict, Depends(current_user)], db: Annotated[Client, Depends(user_db)]):
    try: count = db.table("documents").select("id",count="exact").execute().count
    except Exception: count = None
    controls = ["Supabase JWT authentication","User-scoped PostgREST / RLS","Request rate limiting","Upload validation","Untrusted retrieved-context boundary","Request IDs and security headers"]
    return {"controls":[{"name":n,"status":"active"} for n in controls],"document_chunks_visible_to_user":count}

@app.exception_handler(HTTPException)
async def http_error_handler(request: Request, exc: HTTPException):
    return JSONResponse(status_code=exc.status_code, content={"detail":exc.detail,"request_id":getattr(request.state,"request_id",None)}, headers=exc.headers)
