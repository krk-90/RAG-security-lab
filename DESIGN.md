# Design and architecture

## System context

```mermaid
flowchart LR
  Browser[React / Vite client] -->|Supabase session JWT| API[FastAPI API]
  Browser -->|Auth sign-in and session| Auth[Supabase Auth]
  API -->|caller JWT, RLS applies| DB[(Supabase Postgres + pgvector)]
  API -->|RAG and probe prompts| LLM[Groq chat model]
  API -->|local query/document vectors| Embed[MiniLM cache]
  Embed --> API
```

The browser owns presentation state and sends authenticated feature requests. FastAPI validates the user's Supabase token, sends that token with PostgREST operations, and keeps the Groq key and embedding runtime on the server. The CLI ingestion/generation scripts are separate trusted-local entry points.

## Main request flows

### Upload

1. The client posts a multipart file to `/api/v1/documents/upload`.
2. The API checks its extension and byte limit, extracts text, redacts supported sensitive patterns, and adds upload metadata.
3. The API chunks the text, computes normalized 384-dimensional embeddings with the locally cached MiniLM model, and inserts rows with the authenticated user ID.
4. RLS constrains the insert. A best-effort activity event records filename and chunk count.

### RAG chat

1. The client submits a question, importance tier, optional owned session ID, and retrieval count.
2. The API redacts supported patterns and rejects unknown importance tiers.
3. `UserRetriever` rewrites the query, embeds it locally, calls `hybrid_search_candidates`, fuses vector/text ranks with RRF, fits selected context to a local token budget, and sanitizes retrieved documents.
4. The configured Groq model answers using `_prompt.py` and `security/prompts/injections.j2`.
5. The API redacts supported patterns from the answer, creates or updates the user's chat session, stores the user/assistant messages and assistant source metadata, and adds best-effort activity.

### Security experiments

`POST /api/v1/security/experiments/run` uses caller authentication. Direct, indirect, and retrieval-manipulation probes invoke the same RAG answer prompt with fixed in-memory context; they do not call normal chat persistence. The cross-account probe uses the caller JWT to ask whether a supplied document UUID is visible under RLS. See [`SECURITY.md`](SECURITY.md) for test interpretation and limitations.

## Frontend component structure

```text
src/
├── App.tsx                         state, auth subscription, API calls, actions
├── main.tsx                        React entry and style imports
├── GlassScene.tsx                  lazy Three.js glass scene
├── rag-visual.css                  RAG product styles and responsive rules
├── styles.css                      shared base and dashboard styles
└── components/
    ├── AuthGate.tsx                sign-in and sign-up interface
    ├── WorkspaceHeader.tsx         page heading, API status, upload action
    ├── WorkspaceSidebar.tsx        workspace navigation and session identity
    ├── WorkspaceUI.tsx             shared stats, panels, and document list
    └── WorkspaceViews.tsx          overview, documents, chat, security, activity
```

`App.tsx` coordinates data and actions; visual components receive typed props. `WorkspaceViews.tsx` formats assistant markdown and table output into readable blocks, removes source columns/citation numbers from the rendered answer, and does not render the API's source list. This is a display choice: source metadata remains available from the API and is stored with assistant messages.

## Rendering and interaction

- The sign-in scene is dynamically imported, so Three.js is not required to render the initial application shell.
- `GlassScene.tsx` uses a Three.js physically based glass material, a generated room-style environment map, reflection highlights, and small pointer-responsive motion.
- Pixel ratio is capped to limit GPU work. Rendering pauses when the scene is out of view or the tab is hidden. Reduced-motion preference disables its animation loop.
- A CSS sphere treatment is available when WebGL creation fails.
- The authenticated workspace uses a restrained light palette, compact data panels, and responsive navigation. Operational data remains in functional document/chat/security/activity views.

## Data model

- `public.documents`: chunk rows, content, metadata, normalized vector, and owning `user_id`. One uploaded file can create many rows; metadata groups them by `document_id`.
- `public.chat_sessions`: user owner, title, create/update timestamps.
- `public.chat_messages`: session, user/assistant role, content, assistant metadata (including sources and latency), timestamp.
- `public.activity_history`: user, optional document key, action, JSON details, timestamp.

See the SQL in `DATABASE/supabase` and the timestamped migration files before applying to an existing database.

## Configuration choices

- API CORS defaults to `http://localhost:5173`; production must set exact allowed origins.
- Local frontend API calls can use the Vite `/api` proxy. A deployed frontend sets `VITE_API_URL` to its API origin.
- The API uses the public/anon Supabase key plus the request user's token. A service-role key is not part of the client-facing configuration.
- `config.yml` maps `low`, `standard`, and `high` importance to provider model IDs. The UI submits the selected importance with a chat request.
- SlowAPI limits are keyed by remote IP in the current configuration. Horizontal deployment needs trusted proxy configuration and shared limiter storage.

## Design limits

There is no separate frontend router, prompt-classification service, automatic chat retention, upload malware scanner, distributed rate-limit store, or live browser screenshot check in the repository. Treat those as explicit future design work rather than assumed capabilities.
