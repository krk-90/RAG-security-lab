# RAG Security Lab

A hands-on lab for exploring security and reliability issues in retrieval-augmented generation (RAG), including prompt injection, data poisoning, retrieval manipulation, unauthorized data access, and information leakage.

## How it works

- **Embeddings:** Ingestion and generation share `sentence-transformers/all-MiniLM-L6-v2`, producing normalized 384-dimensional vectors. The model is loaded lazily and cached once per Python process.
- **Storage and retrieval:** Chunks and embeddings are stored in Supabase `public.documents`. Both search and RAG generation call the `match_documents` pgvector RPC.
- **Generation:** `RAG/generation.py` retrieves matching chunks from Supabase and uses Groq for the answer. Queries must be assigned an importance tier.
- **Ingestion/search:** `PROCESSING/ingest.py` loads and chunks files, stores them in Supabase, and can run vector search without generating an answer.

## Setup

### 1. Install dependencies

From the repository root, optionally create and activate a virtual environment:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Install the packages used by ingestion, retrieval, and generation:

```powershell
pip install supabase sentence-transformers python-dotenv langchain-community langchain-text-splitters langchain-core langchain-classic langchain-groq pyyaml pypdf "unstructured[docx]"
```

The first embedding run downloads the Hugging Face model and may take a while.

### 2. Configure Supabase

1. Run the SQL in [`DATABASE/supabase`](DATABASE/supabase) in the Supabase SQL Editor. It creates the `documents` table, 384-dimensional vector column, index, row-level security policies, and `match_documents` RPC.
2. Before applying the SQL to an existing database, back it up and make sure existing embeddings contain 384 values. The schema alters the embedding column to `vector(384)`; incompatible existing vectors will prevent that conversion.
3. Create `.env` from [`.env.example`](.env.example) if you do not already have one. Otherwise, add the required values without overwriting existing secrets:

   ```dotenv
   SUPABASE_URL=https://YOUR_PROJECT_REF.supabase.co
   SUPABASE_KEY=YOUR_SERVER_SIDE_KEY
   GROQ_API_KEY=YOUR_GROQ_API_KEY
   ```

   `SUPABASE_USER_ID` is optional and, when set, is attached to ingested rows. Keep `.env` private. These scripts are intended for trusted local or backend use: a service-role key bypasses RLS, and the RPC does not add a separate user filter. Do not put a service-role key in a client-facing application.

## Ingest and search documents

Supported inputs are PDF, TXT, DOCX, XLSX, and PNG. DOCX loading uses `unstructured[docx]`; some file types may also need their platform-specific tools installed.

Ingest one file:

```powershell
python PROCESSING\ingest.py --path .\sqlpl.docx
```

Or ingest a directory:

```powershell
python PROCESSING\ingest.py --path .\documents
```

Search Supabase and print matching chunks as JSON:

```powershell
python PROCESSING\ingest.py --query "your search question" --top-k 5
```

Use `--chunk-size` and `--overlap` to adjust chunking. Ingestion writes a JSONL run trace to `ingest_traces.jsonl` by default; `--log-path` changes the destination.

## Ask questions with RAG

For a single query, provide an importance tier:

```powershell
python RAG\generation.py --query "What does the document say about X?" --importance standard
```

Available tiers are `low`, `standard`, and `high`. The current mappings are configured in [`config.yml`](config.yml):

| Tier | Model |
| --- | --- |
| low | `allam-2-7b` |
| standard | `openai/gpt-oss-20b` |
| high | `openai/gpt-oss-120b` |

The importance tier is supplied by the caller; the program does not automatically classify queries. In interactive mode, it prompts for a tier for each query:

```powershell
python RAG\generation.py
```

Use `--k` to set the number of retrieved chunks (default `4`) and `--log-path` to choose a trace file. Query traces, including the query, answer, and retrieved snippets, are written to `query_traces.jsonl` by default; treat these logs as potentially sensitive.

## Tests

Run the local unit tests from the repository root:

```powershell
python -m unittest discover -s TESTS -v
```

The tests cover model-tier routing, the shared embedding wrapper, and conversion of Supabase RPC results into retrieved documents. They mock external calls and do not require Supabase or Groq credentials.

## Troubleshooting

- **Supabase RPC/table errors:** Confirm the SQL setup was applied and `SUPABASE_URL` and `SUPABASE_KEY` are set.
- **No search results:** Ingest documents first. Check that the selected Supabase key has access under the configured RLS policies.
- **Embedding dimension errors:** Use the shared 384-dimensional model for all inserted vectors; do not mix it with vectors from another embedding model.
- **Groq model errors:** Confirm the configured model ID is available to your Groq account and that `GROQ_API_KEY` is valid.
