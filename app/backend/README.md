# RAG Security Lab API

Install the API dependencies from the repository root: `pip install -r app/backend/requirements.txt`. Configure the root `.env` with `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `GROQ_API_KEY`, and the Hugging Face cache settings. Never use a service-role key in this user-facing API.

Start: `uvicorn app.backend.api:app --reload --port 8000`. Open http://localhost:8000/docs.

Routes:
- `GET /api/health`
- `GET /api/v1/me`
- `GET /api/v1/documents`
- `DELETE /api/v1/documents?document_key=...`
- `POST /api/v1/documents/upload`
- `POST /api/v1/chat`
- `GET /api/v1/chat/sessions`
- `GET /api/v1/chat/sessions/{session_id}`
- `DELETE /api/v1/chat/sessions/{session_id}`
- `GET /api/v1/activity`
- `GET /api/v1/security/overview`
- `POST /api/v1/security/experiments/run`

Security experiment probes are authenticated and rate limited. Prompt injection
and retrieval manipulation checks use isolated in-memory fixtures and do not add
chat history or modify indexed documents. The cross-account check accepts a
document UUID from a separate controlled account and checks visibility using the
caller JWT and existing RLS policies. Model probe results are heuristic signals,
not a complete security certification.

Apply `supabase/migrations/202612250001_chat_history_rls.sql` in the Supabase SQL
Editor before using saved chat history. It creates per-user chat and activity
tables and RLS policies, and grants owner-only document deletion. Document chunks
stay in the existing `public.documents` table.

All v1 routes require a Supabase access token in the Authorization Bearer header. Database queries use the caller JWT so RLS is applied. Configure exact production CORS origins and HTTPS before deployment. The security overview lists implemented controls; it is not a penetration-test certification.
