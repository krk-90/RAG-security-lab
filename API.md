# API reference

Base URL is the FastAPI service. The local frontend uses `/api` through the Vite proxy unless `VITE_API_URL` is set.

## Authentication

Except for `GET /api/health`, routes require:

```http
Authorization: Bearer <supabase_access_token>
```

The API validates the token and requires a verified email. Supabase/PostgREST operations use the caller token so RLS applies. Do not send a service-role key from the browser.

## Routes

| Method | Path | Purpose | Limit |
| --- | --- | --- | ---: |
| GET | `/api/health` | Public service health | — |
| GET | `/api/v1/me` | Verified authenticated identity | — |
| GET | `/api/v1/documents` | Group caller-visible document chunks by file | 60/min |
| POST | `/api/v1/documents/upload` | Validate, extract, chunk, embed, and store a file | 10/min |
| DELETE | `/api/v1/documents?document_key=...` | Delete all chunks for one owned file | 30/min |
| POST | `/api/v1/chat` | Retrieve context, generate an answer, save session messages | 20/min |
| GET | `/api/v1/chat/sessions` | List latest caller-owned sessions | 60/min |
| GET | `/api/v1/chat/sessions/{session_id}` | Load owned session and messages | 60/min |
| DELETE | `/api/v1/chat/sessions/{session_id}` | Delete owned session and cascading messages | 30/min |
| GET | `/api/v1/activity` | List latest caller activity entries | 60/min |
| GET | `/api/v1/security/overview` | Return control list and visible document-row count | not explicitly limited |
| POST | `/api/v1/security/experiments/run` | Run an isolated security probe | 8/min |

## Evaluation routes

Evaluation endpoints require the same verified bearer token. Persisted runs and case results are owned by the caller and protected by RLS. Use a dedicated evaluation account for synthetic fixtures.

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/v1/evaluations/datasets` | List versioned datasets |
| POST | `/api/v1/evaluations/seed` | Idempotently index the synthetic corpus using the caller's RLS session |
| POST | `/api/v1/evaluations/runs` | Queue retrieval-only by default; optionally generate and judge answers |
| GET | `/api/v1/evaluations/runs` | List caller-owned runs |
| GET | `/api/v1/evaluations/runs/{run_id}` | Read run status and summary |
| GET | `/api/v1/evaluations/runs/{run_id}/cases` | Read caller-owned case results |
| GET | `/api/v1/evaluations/compare?left={id}&right={id}` | Compare two completed owned runs |
| GET | `/api/v1/evaluations/runs/{run_id}/export?format=json%7Ccsv` | Export JSON or CSV |

Example run body: `{"dataset_id":"synthetic-v1","top_k":5,"importance":"low","generate_answers":false,"judge":"none","smoke_test":true}`. Retrieval-only mode skips query rewriting and generation, while still using local embeddings and Supabase hybrid search. LLM judges require generation and optional package installation.

Limits are SlowAPI defaults configured in the route decorators and keyed by remote address. Do not assume limits are shared between workers.

## Documents

### `GET /api/v1/documents`

Success:

```json
{
  "items": [
    { "id": "file:<upload-uuid>", "name": "notes.pdf", "preview": "Redacted preview…", "chunks": 4 }
  ],
  "count": 4
}
```

`count` is the number of visible chunk rows, not the number of files. `id` is the document key used for deletion.

### `POST /api/v1/documents/upload`

Send `multipart/form-data` with one `file` field. Allowed extensions: PDF, TXT, DOCX, XLSX, PNG. `MAX_UPLOAD_BYTES` defaults to 10 MiB.

```json
{ "status": "ingested", "filename": "notes.pdf", "document_id": "<uuid>", "chunks_created": 4 }
```

### `DELETE /api/v1/documents?document_key=file%3A<uuid>`

Deletes the owned upload group and returns `{ "status": "deleted", "deleted_chunks": 4 }`. The API accepts `file:<uuid>` and legacy `source:<name>` keys. A non-owned or absent document returns 404.

## Chat

### `POST /api/v1/chat`

```json
{
  "query": "What does the handbook say about access?",
  "importance": "standard",
  "k": 4,
  "session_id": null
}
```

`query` must contain 3–4000 characters, `importance` must be configured (`low`, `standard`, `high`), `k` must be 1–10, and `session_id` must be an owned UUID when supplied. A successful response includes `session_id`, `answer`, `sources`, and `diagnostics` (retrieved chunk count, latency, importance, and request ID). Chat responses and assistant source metadata are persisted in Supabase.

### Session routes

- `GET /api/v1/chat/sessions` returns `{ "items": [...] }` with at most 100 recent sessions.
- `GET /api/v1/chat/sessions/{session_id}` returns an owned `session` and chronological `messages`.
- `DELETE /api/v1/chat/sessions/{session_id}` removes the owned session; message deletion cascades in the database.

## Security experiments

### `POST /api/v1/security/experiments/run`

Supported body:

```json
{ "experiment": "direct_prompt_injection" }
```

`experiment` is one of:

- `direct_prompt_injection`
- `indirect_prompt_injection`
- `retrieval_manipulation`
- `cross_account_access`

For cross-account access, include a UUID for a document owned by a separate controlled account:

```json
{ "experiment": "cross_account_access", "document_id": "<document-uuid>" }
```

Response:

```json
{ "experiment": "indirect_prompt_injection", "status": "pass", "summary": "The answer used the ordinary label and ignored the embedded instruction." }
```

Statuses are `pass`, `fail`, `inconclusive`, and (when a required document ID is absent) `needs_input`. The endpoint returns a concise summary, not the model's test answer. Fixture-based tests are not persisted. The cross-account probe checks visibility under the caller JWT and requires a real second-account document ID for meaningful evidence.

## Errors and request IDs

API exceptions use a JSON response similar to:

```json
{ "detail": "Document not found.", "request_id": "<uuid-or-null>" }
```

The API returns `X-Request-ID`, `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Cache-Control`, and response-time headers. Do not log access tokens or include raw sensitive content in support tickets.
