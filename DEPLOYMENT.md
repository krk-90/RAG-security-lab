# Render deployment

The repository includes a root `Dockerfile` and `render.yaml` Blueprint for one Docker web service. The container builds the Vite frontend, installs the FastAPI runtime, includes the local MiniLM model cache, and serves both the frontend and API from the same origin.

## Render service resources

The Blueprint sets plan `1c-2g` (1 CPU and 2 GB RAM). The API uses CPU PyTorch and loads MiniLM for embeddings; Render's 512 MB Free and Starter plans are not a suitable starting point for this process. The model and PyTorch make the image/build larger than a typical static frontend. Check current compute options in [Render's compute plan docs](https://render.com/docs/compute-plans).

## Deploy with a Blueprint

1. Push this repository to a Git provider supported by Render.
2. In Render, create a new **Blueprint** and select the repository. Render reads the root `render.yaml` and `Dockerfile`.
3. Provide these values when Render prompts for unsynced environment variables:
   - `SUPABASE_URL`: Supabase project URL.
   - `SUPABASE_ANON_KEY`: public/anon key used by both the backend and browser build.
   - `GROQ_API_KEY`: server-side model credential.
4. Review the service plan and deploy.
5. Apply the SQL files in the order in the root README to Supabase before using chat, document upload, or activity history.
6. Check the Render service health at `/api/health`, then open the service URL and test sign-in with a disposable verified account.

Render's Docker service variables are available to the build as Docker build arguments and at runtime. The Dockerfile uses only `SUPABASE_URL` and `SUPABASE_ANON_KEY` as build arguments because they are public browser configuration. It does not declare or copy `GROQ_API_KEY` into the frontend build. See [Render's Docker environment-variable guidance](https://render.com/docs/docker#environment-variable-translation).

`CORS_ORIGINS` is empty in the Blueprint because this image serves the browser app and API from one origin. If the frontend is moved to a separate domain, set `CORS_ORIGINS` to that exact HTTPS origin and set the frontend's `VITE_API_URL` to the API origin, then rebuild the frontend.

## Container behavior

- Render's `PORT` environment variable controls Uvicorn's listen port; the process binds to `0.0.0.0`.
- Render health checks use `/api/health`.
- The frontend's `VITE_API_URL` is built as empty, so browser requests use same-origin `/api/...` paths.
- `SUPABASE_URL` and `SUPABASE_ANON_KEY` are baked into the static Vite assets as public client configuration and also provided to the backend at runtime. Changing them requires a new image build.
- The Groq key remains a runtime environment variable and is only read by the backend.
- The embedding model is downloaded during Docker image build into `/opt/huggingface/hub`; inference does not need to download it at runtime.
- No Render disk is required for the model cache because it is included in the image. User documents and chat data live in Supabase.
- The API uses one Uvicorn worker by default, which keeps the local model in one process. SlowAPI's default in-memory counters are process-local; this deployment file does not configure a shared limiter store.

## Local Docker check

Docker must be installed. From the repository root, provide the two public Supabase values as build args and server values at runtime:

```powershell
docker build `
  --build-arg SUPABASE_URL="https://YOUR_PROJECT_REF.supabase.co" `
  --build-arg SUPABASE_ANON_KEY="YOUR_SUPABASE_ANON_KEY" `
  -t rag-security-lab .

docker run --rm -p 10000:10000 `
  -e PORT=10000 `
  -e SUPABASE_URL="https://YOUR_PROJECT_REF.supabase.co" `
  -e SUPABASE_ANON_KEY="YOUR_SUPABASE_ANON_KEY" `
  -e GROQ_API_KEY="YOUR_GROQ_API_KEY" `
  -e CORS_ORIGINS="" `
  rag-security-lab
```

Open `http://localhost:10000`. Do not put real credentials in shell history, a committed `.env`, Docker build args other than the public Supabase values above, or frontend variables.

## Troubleshooting

- **Container exits during startup:** check Render logs for missing runtime `SUPABASE_URL`, `SUPABASE_ANON_KEY`, or `GROQ_API_KEY`.
- **Health check fails:** confirm the service listens on `0.0.0.0:$PORT` and `/api/health` is reachable.
- **Sign-in does not load:** verify Supabase URL and anon key were present during the image build; changing Render env vars triggers a rebuild when saved through the Blueprint/deploy flow.
- **RAG requests fail:** verify the `GROQ_API_KEY`, model availability, Supabase schema, migrations, caller RLS, and Render memory usage.
- **Upload parser errors:** inspect logs and confirm the file format is supported. This container installs `libmagic`, Poppler utilities, and Tesseract, but does not sandbox document parsers.
- **Out of memory or slow cold starts:** the 2 GB plan is a starting point, not a guarantee for all concurrency and parser workloads. Check actual memory and request behavior before increasing worker count.
