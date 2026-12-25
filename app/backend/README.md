# RAG Security Lab API

FastAPI service for the RAG Security Lab. The full endpoint reference is in [`../../API.md`](../../API.md); security assumptions and gaps are in [`../../SECURITY.md`](../../SECURITY.md).
For the combined Docker image and Render Blueprint, see [`../../DEPLOYMENT.md`](../../DEPLOYMENT.md).

## Install and configure

From the repository root:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r app/backend/requirements.txt
```

Create a private root `.env`:

```dotenv
SUPABASE_URL=https://YOUR_PROJECT_REF.supabase.co
SUPABASE_ANON_KEY=YOUR_SUPABASE_ANON_KEY
GROQ_API_KEY=YOUR_GROQ_API_KEY
CORS_ORIGINS=http://localhost:5173
HF_HOME=.cache/huggingface
HF_HUB_CACHE=.cache/huggingface/hub
```

Do not use a Supabase service-role key in this client-facing API. The API validates a user's Supabase access token and forwards that token to PostgREST so RLS applies. Provider credentials stay server-side.

Populate the local Hugging Face cache with `sentence-transformers/all-MiniLM-L6-v2` before running ingestion or RAG. The app's embedding loader uses local files only and returns an error when its cache is unavailable.

## Database setup

Apply these files in order from the repository root:

1. `DATABASE/supabase`
2. `supabase/migrations/202612240001_document_chat_history.sql`
3. `supabase/migrations/202612250001_chat_history_rls.sql`

Review existing schema and back up the target database first. The base documents table expects 384-dimensional vectors. The API uses the chat and activity tables created by migration 240; migration 250 adds their RLS setup and owner-only deletion policy.

## Run

```powershell
uvicorn app.backend.main:app --reload --port 8000
```

- Health: `http://localhost:8000/api/health`
- OpenAPI docs: `http://localhost:8000/docs`
- Local frontend proxy: `http://127.0.0.1:8000` (Vite targets this by default)

Set exact `CORS_ORIGINS` values for deployment. The local default is only for development. Review proxy handling and configure shared rate-limit storage before running multiple API workers.

## Route groups

- Authenticated identity: `/api/v1/me`
- Documents: list, upload, delete
- Chat: answer, list/load/delete sessions
- Activity: list user events
- Security: overview and `/api/v1/security/experiments/run`

Prompt injection and poisoned-context probes use in-memory fixtures and do not persist chat history or documents. Cross-account checks require a document UUID from a separate controlled account. The result is a heuristic, not a certification.

## Errors and logs

Responses include request IDs and common security headers. Chat errors log the request ID and exception trace; avoid adding raw prompts, document contents, tokens, or provider secrets to logs. Application activity rows are best-effort and are not an immutable audit trail.
