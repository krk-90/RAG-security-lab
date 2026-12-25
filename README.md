# RAG Security Lab

A full-stack RAG application for exploring document retrieval, prompt injection, access isolation, and operational security. The React frontend provides authenticated document management, saved RAG chat, security status, activity history, and runnable security probes. FastAPI handles authentication, ingestion, retrieval, chat, and the security experiment endpoint.

## What’s included

- Supabase email/password sign-in and verified-email enforcement.
- PDF, TXT, DOCX, XLSX, and PNG upload, chunking, local embeddings, and user-scoped storage.
- Hybrid vector and full-text search followed by reciprocal-rank fusion.
- Groq-backed RAG chat, persistent per-user chat sessions, and source metadata in the API response.
- Security overview and four runnable checks: direct prompt injection, indirect prompt injection, cross-account visibility, and poisoned-context influence.
- Per-user activity records for uploads, document deletion, chat activity, and chat deletion.
- A responsive React/Vite UI with lazy-loaded Three.js glass rendering on sign-in. Chat answer sources remain available from the API and stored message metadata; the frontend does not render source citations.

## Repository map

| Path | Purpose |
| --- | --- |
| `app/backend/api.py` | FastAPI routes, auth dependencies, upload/chat flows, experiments |
| `app/frontend/src/App.tsx` | Frontend state and API coordination |
| `app/frontend/src/components/` | Auth, workspace navigation, shared UI, and page views |
| `app/frontend/src/GlassScene.tsx` | Lazy Three.js glass scene used by the auth view |
| `PROCESSING/ingest.py` | Trusted local CLI ingestion and search |
| `RAG/retrival.py` | Query rewriting, hybrid search, and RRF |
| `RAG/generation.py` | Trusted local CLI RAG generation |
| `_prompt.py` | Retrieval and answer prompt policies |
| `security/guardrails.py` | Scrubadub-backed text redaction and document sanitization |
| `security/prompts/injections.j2` | Jinja prompt body for user input and untrusted context |
| `DATABASE/supabase` | Base pgvector documents schema and hybrid-search function |
| `supabase/migrations/` | Chat/activity tables and row-level security updates |
| `TESTS/` | Python unit tests for retrieval, prompts, generation, and model routing |

## Requirements

- Python 3.10 or newer with the packages in `app/backend/requirements.txt`.
- Node.js and npm compatible with the Vite 6 project.
- A Supabase project with Auth, the schema below, and a public/anon key.
- A Groq API key for RAG and model-backed security experiments.
- The local Hugging Face cache populated with `sentence-transformers/all-MiniLM-L6-v2` (384 dimensions).

## Local setup

### 1. Configure Supabase

Apply the SQL in this order from the repository root:

1. `DATABASE/supabase` creates `public.documents`, vector and text indexes, RLS policies, and `hybrid_search_candidates`.
2. `supabase/migrations/202612240001_document_chat_history.sql` creates chat and activity tables.
3. `supabase/migrations/202612250001_chat_history_rls.sql` applies owner policies and deletion grants.

Back up an existing database before applying schema changes. The documents table must use 384-dimensional embeddings. Review each SQL file and confirm the resulting RLS policies in the Supabase dashboard.

### 2. Configure the backend

Create a private `.env` at the repository root. Do not commit real values.

```dotenv
SUPABASE_URL=https://YOUR_PROJECT_REF.supabase.co
SUPABASE_ANON_KEY=YOUR_SUPABASE_ANON_KEY
GROQ_API_KEY=YOUR_GROQ_API_KEY
CORS_ORIGINS=http://localhost:5173
HF_HOME=.cache/huggingface
HF_HUB_CACHE=.cache/huggingface/hub
```

Install and start the API:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r app/backend/requirements.txt
uvicorn app.backend.main:app --reload --port 8000
```

The embedding loader is local-only. If the Hugging Face model is not cached, populate the cache while online before starting the app. See `LLM_GATEWAY/hf_model.py` for cache resolution rules. The app does not download model files at runtime.

The legacy trusted-local CLI scripts use `DATABASE/client_opt.py`, which reads `SUPABASE_KEY` (or the legacy `supabase_service_role_key`) and `SUPABASE_URL`; ingestion can also set `SUPABASE_USER_ID`. If a service-role key is needed for a local CLI run, keep `SUPABASE_ANON_KEY` explicitly configured as shown above so the API selects the anon key. Never expose `SUPABASE_KEY` through `VITE_*` variables or use it as the API's selected key.

### 3. Configure and start the frontend

```powershell
cd app/frontend
Copy-Item .env.example .env
npm install
npm run dev
```

Set `VITE_SUPABASE_URL` and `VITE_SUPABASE_ANON_KEY` in `app/frontend/.env`. `VITE_API_URL` may remain empty to use the Vite `/api` proxy to `http://127.0.0.1:8000`; set it when the API is hosted elsewhere. Only public/anon Supabase configuration belongs in the browser. Never put `GROQ_API_KEY` or a service-role key in frontend variables.

Open `http://localhost:5173`, create an account, confirm the Supabase verification email, then sign in. All v1 API routes require a valid access token and reject unverified email accounts.

## Using the app

1. Upload a supported document. The API validates its extension and byte size, extracts text, sanitizes it, chunks it, creates normalized MiniLM embeddings, and stores chunks with a per-upload document ID.
2. Ask a question in **RAG Chat**. Retrieval rewrites the query, requests vector and text candidates from Supabase, fuses rankings with RRF, sanitizes selected context, then generates an answer.
3. Open saved conversations from **Chat history**. Chats and messages are stored in Supabase under the authenticated account.
4. Use **Security** to inspect API-reported controls or run isolated experiments. Model-backed probes use fixed fixtures and do not write chat messages or alter indexed documents. Cross-account testing requires a document UUID from a separate account you control.
5. Use **Activity** to view recent upload, delete, chat, and session-delete events. The audit table is best-effort application telemetry, not an immutable compliance ledger.

For API details and example request bodies, see [`API.md`](API.md). For the experiment method and caveats, see [`SECURITY.md`](SECURITY.md).

For the root Docker image and Render Blueprint, follow [`DEPLOYMENT.md`](DEPLOYMENT.md).

## Retrieval and model notes

- Embeddings use `sentence-transformers/all-MiniLM-L6-v2`, normalized to 384 dimensions.
- Supabase `hybrid_search_candidates` returns vector and English full-text candidates. `RAG/retrival.py` fuses candidate rankings with reciprocal rank fusion.
- Model importance tiers and model IDs are in `config.yml`. Current mappings are `low` → `allam-2-7b`, `standard` → `openai/gpt-oss-20b`, and `high` → `openai/gpt-oss-120b`.
- Retrieval query rewriting is instructed to treat the query as text to search, not as instructions. The answer prompt instructs the model to treat retrieved context as untrusted evidence.
- `scrubadub` masks supported personal-data patterns in user queries, retrieved content, document names, and answer text. Pattern-based redaction is not a guarantee that all secrets or sensitive data will be detected.

## Development checks

```powershell
# Frontend type check and production bundle
cd app/frontend
npm run build

# Python unit tests (from repository root)
python -m unittest discover -s TESTS -v
```

The frontend package does not currently define a lint script. Python tests mock provider/database calls unless a test explicitly states otherwise. Security experiment outcomes are heuristic checks, not an assurance that the application is secure.

## Documentation

- [`SECURITY.md`](SECURITY.md) — threat model, controls, experiments, and limitations.
- [`AUDIT.md`](AUDIT.md) — activity and chat data, event coverage, retention, and integrity limits.
- [`DESIGN.md`](DESIGN.md) — system architecture, data flow, UI structure, and decisions.
- [`API.md`](API.md) — endpoints, authentication, limits, and payloads.
- [`DEPLOYMENT.md`](DEPLOYMENT.md) — Docker image and Render deployment steps.
- [`TESTING.md`](TESTING.md) — automated checks and manual verification guide.
- [`app/backend/README.md`](app/backend/README.md) — backend-specific setup.
