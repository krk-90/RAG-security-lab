# Build the React/Vite client. Render passes service env vars as Docker build args;
# these two values are public Supabase client configuration, not server secrets.
FROM node:20-bookworm-slim AS frontend-build
WORKDIR /frontend
COPY app/frontend/package.json app/frontend/package-lock.json ./
RUN npm ci
COPY app/frontend/ ./
ARG SUPABASE_URL
ARG SUPABASE_ANON_KEY
ENV VITE_SUPABASE_URL=${SUPABASE_URL}
ENV VITE_SUPABASE_ANON_KEY=${SUPABASE_ANON_KEY}
ENV VITE_API_URL=
RUN npm run build

# Runtime: FastAPI, document parsers, local CPU embeddings, and built frontend.
FROM python:3.11-slim AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HF_HOME=/opt/huggingface \
    HF_HUB_CACHE=/opt/huggingface/hub
WORKDIR /srv/rag-security-lab

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates libmagic1 poppler-utils tesseract-ocr \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --shell /usr/sbin/nologin ragapp \
    && mkdir -p /opt/huggingface/hub \
    && chown -R ragapp:ragapp /opt/huggingface

COPY app/backend/requirements.txt /tmp/requirements.txt
# Install the CPU-only PyTorch wheel before sentence-transformers to avoid
# pulling a CUDA build into the web-service image.
RUN pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu torch \
    && pip install --no-cache-dir -r /tmp/requirements.txt \
    && python -c "from huggingface_hub import snapshot_download; snapshot_download(repo_id='sentence-transformers/all-MiniLM-L6-v2', cache_dir='/opt/huggingface/hub')"

COPY --chown=ragapp:ragapp . .
COPY --from=frontend-build --chown=ragapp:ragapp /frontend/dist /srv/rag-security-lab/app/frontend/dist

USER ragapp
EXPOSE 10000
CMD ["sh", "-c", "uvicorn app.backend.main:app --host 0.0.0.0 --port ${PORT:-10000}"]
