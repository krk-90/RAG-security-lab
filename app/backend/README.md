# RAG Security Lab API

Install the API dependencies from the repository root: `pip install -r app/backend/requirements.txt`. Configure the root `.env` with `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `GROQ_API_KEY`, and the Hugging Face cache settings. Never use a service-role key in this user-facing API.

Start: `uvicorn app.backend.api:app --reload --port 8000`. Open http://localhost:8000/docs.

Routes:
- `GET /api/health`
- `GET /api/v1/me`
- `GET /api/v1/documents`
- `POST /api/v1/documents/upload`
- `POST /api/v1/chat`
- `GET /api/v1/security/overview`

All v1 routes require a Supabase access token in the Authorization Bearer header. Database queries use the caller JWT so RLS is applied. Configure exact production CORS origins and HTTPS before deployment. The security overview lists implemented controls; it is not a penetration-test certification.
