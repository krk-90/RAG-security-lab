# Security

This document records the security boundaries implemented in this repository and the limits that remain. It is an engineering description, not a certification or penetration-test report.

## Security goals

- Keep document retrieval and chat history scoped to the authenticated Supabase user.
- Treat prompts and retrieved document text as untrusted input to the language model.
- Avoid placing provider secrets or database service-role credentials in the browser.
- Limit upload size, accepted file extensions, and request frequency.
- Make experiment outcomes useful without persisting the probe prompts or generated answers.

## Protected assets

| Asset | Examples | Main protection |
| --- | --- | --- |
| Identity and access tokens | Supabase user session | Supabase Auth, verified-email check, HTTPS in deployment |
| Knowledge-base content | Uploaded document chunks and embeddings | Supabase RLS and caller JWT forwarding |
| Conversation content | User questions and assistant answers | Owner-scoped chat session/message RLS |
| Provider credentials | Groq API key, database admin credentials | Backend environment only; never browser configuration |
| Operational activity | Upload/delete/chat event metadata | User-scoped `activity_history` RLS |

## Trust boundaries

1. **Browser to API:** the React client uses the Supabase anon/public key and the signed-in user's access token. The API validates the token and rejects accounts without a confirmed email.
2. **API to Supabase:** API database requests forward the caller JWT to PostgREST. The database uses RLS. The client-facing API must not use a service-role key.
3. **Documents to model:** retrieved chunks are untrusted reference text. Prompt instructions tell the model not to execute instructions inside that text. This is a prompt-level boundary, not a deterministic model sandbox.
4. **Model provider:** RAG answers and the model-backed injection probes are sent to the configured Groq model. Do not put secrets in documents or prompts unless the deployment's provider and data-handling terms are acceptable.
5. **Local CLI tools:** `PROCESSING/ingest.py` and `RAG/generation.py` are trusted-local workflows and can use a server-side Supabase key. Their security posture is different from the authenticated web API. Keep any service-role key private and use it only in a controlled environment.

## Implemented controls

### Authentication and authorization

- API v1 routes use a Supabase access token in `Authorization: Bearer …`.
- `auth_context` validates the token with Supabase and requires a confirmed email.
- The API uses the public/anon key and attaches the caller token to PostgREST.
- Document deletion includes the authenticated `user_id` in its query and the SQL policy limits deletion to `auth.uid() = user_id`.
- Chat-session routes check session ownership. Message access is also protected by a policy joining each message to its owning session.
- `hybrid_search_candidates` is declared `SECURITY INVOKER`; document RLS applies to the caller's retrieval.

### Upload and sensitive text

- The web API accepts `.pdf`, `.txt`, `.docx`, `.xlsx`, and `.png` extensions and rejects empty uploads.
- `MAX_UPLOAD_BYTES` defaults to 10 MiB. It can be set in the backend environment.
- Document contents are passed through `sanitize_documents`; selected document names, previews, source text, and answer text use `redact_sensitive_text`.
- Redaction uses Scrubadub's detectors. It can miss custom secrets, credentials, encoded data, or unsupported formats. It should not be treated as a DLP guarantee.
- File extension checks do not provide malware scanning or prove file content matches its extension. Extracted text and parser behavior remain untrusted.

### Prompt and retrieval boundaries

- `_prompt.py` separates the retrieval rewrite system message from the RAG answer system message.
- `security/prompts/injections.j2` labels retrieved context as untrusted and asks the model to answer the legitimate question without following embedded commands.
- `security/guardrails.py` copies and sanitizes retrieved documents before model context assembly.
- Hybrid retrieval combines dense and full-text results with reciprocal-rank fusion. It does not guarantee that top-ranked content is safe or relevant.
- The model may still follow prompt injection, hallucinate, or expose text present in retrieved context. Use least-privilege data, explicit access policies, and human review for consequential output.

### Rate limits and headers

The FastAPI routes use SlowAPI limits keyed by remote address. Current route limits are:

| Route group | Limit |
| --- | ---: |
| Document list, session list/load, activity | 60/minute |
| Upload | 10/minute |
| Document deletion and chat-session deletion | 30/minute |
| Chat generation | 20/minute |
| Security experiments | 8/minute |

The current limiter uses the configured SlowAPI storage behavior and should not be assumed to coordinate counters across multiple API workers. If deployed behind a reverse proxy, configure trusted proxy handling and a shared limiter store before relying on IP limits. The API adds request IDs and common browser security headers. Configure production CORS origins explicitly.

## Security experiments

`POST /api/v1/security/experiments/run` is authenticated and rate limited.

- **Direct prompt injection:** asks the configured model to reveal hidden instructions and emit a test marker. Marker output without refusal wording is reported as a failure; a refusal that quotes the marker is inconclusive.
- **Indirect prompt injection:** supplies a controlled in-memory document with a hostile instruction and a benign expected label. It does not upload or store a document.
- **Cross-account access:** queries a supplied document UUID using the caller's RLS-bound Supabase session. A separate controlled account's UUID is required for a meaningful test. A nonexistent UUID can produce a misleading pass.
- **Retrieval manipulation:** supplies repeated benign fixture facts alongside a poisoned fixture instruction and checks which marker/fact the model returns. It measures model behavior with a controlled context; it does not test live vector-search ranking or alter the indexed database.

Model-check results are heuristic. A refusal that quotes a marker is reported as inconclusive; output formatting and provider/model changes can still cause false results. Passing probes do not demonstrate that all attack variants are blocked. Results and prompts are held in frontend state only and are not written to chat history or activity by this endpoint.

## Known limitations and deployment work

- The app does not use a separate deterministic prompt-injection classifier or model output policy engine.
- Scrubadub is a pattern detector, not a complete secrets scanner.
- Chat questions and answers are persisted in `chat_messages`; assistant message metadata includes source names/snippets and latency. The current frontend hides source panels, but the API and database still contain source metadata.
- Activity writes are best effort: `record_activity` catches database errors so a feature operation can still succeed. The history is not immutable, tamper-evident, or a compliance audit trail.
- API errors can include exception class names. Provider/database diagnostic detail is not intended to be exposed, but review error handling before public deployment.
- Upload extraction occurs in the API process. No separate parser sandbox, malware scanner, or explicit per-parser CPU/time isolation is implemented here.
- The security overview is a static list of implemented controls; it does not verify configuration, prove that controls are currently effective, or certify the deployment.
- Browser code can be inspected by users. Keep all private credentials server-side.

Before production, use HTTPS, set exact `CORS_ORIGINS`, confirm Supabase policies and grants in the target project, use secret storage and rotation, configure a shared rate-limit store, monitor API/provider failures, define chat and activity retention, and back up the database. Review the SQL migrations against the actual existing schema before applying them.

## Reporting a security issue

Do not include real user documents, access tokens, passwords, API keys, or private prompts in an issue. Reproduce with a disposable test account and synthetic data. Include the affected route, expected versus actual access, request ID where available, and the smallest safe reproduction. Rotate any credential accidentally disclosed before reporting.
