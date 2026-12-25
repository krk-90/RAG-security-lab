# Evaluation framework

## Existing pipeline

The app uses `sentence-transformers/all-MiniLM-L6-v2` locally (384 dimensions), Supabase PostgreSQL/pgvector plus English full-text candidates, reciprocal rank fusion, query rewriting, per-user PostgREST/RLS retrieval in `app/backend/api.py`, untrusted context prompts, and Groq models routed by `config.yml`. The CLI retriever in `RAG/retrival.py` uses its own configured Supabase client and must not be used for cross-tenant evaluation.

## Deterministic metrics and conventions

`python -m evaluation.run --dataset evaluation/datasets/synthetic_v1.jsonl --predictions predictions.jsonl --output report.json` scores existing prediction JSONL without provider calls. Prediction rows have `id`, `retrieved_document_ids` (or `retrieved_chunk_ids`), `answer`, and optional `contexts`. `--output` supports `.json`, `.csv`, and `.md`.

The evaluation unit is a unique chunk ID when chunk labels are available, otherwise a document ID. Repeated retrieved IDs are deduplicated by first rank; repeated relevance labels are deduplicated. Precision divides by unique retrieved items up to K (zero for empty retrieval). A known empty relevant-ID list means an unanswerable query: precision, recall, F1, hit rate, MRR and nDCG score zero by convention. A missing ground-truth field makes label-dependent precision, recall, F1, hit rate, MRR and nDCG unavailable. Recall divides by unique labeled relevant items. nDCG uses `relevance_grades` (gain `2^grade-1`, logarithmic discount); an ungraded relevant ID is grade 1. K values are 1, 3, 5, and 10. Context recall/precision from RAGAS are judge scores, distinct from exact ID metrics.

Ungrounded claims proxy and answer token precision/recall/F1 are deterministic lexical indicators, not semantic/correctness judges. The `completeness` field is the same lexical reference-token recall proxy. They must not be reported as factual verification. Semantic similarity uses cosine similarity from the existing local MiniLM embedding model. Answer correctness remains unavailable unless an enabled judge provides it. Scores that cannot be computed are `null`/unavailable, not zero.

## Judge frameworks

Install `pip install -r app/backend/requirements-eval.txt` to add optional packages. RAGAS 0.4.4 collections API is primary; use `evaluation.judges.ragas_scores(...)` explicitly when budget and `GROQ_API_KEY` permit. DeepEval 4.3.7 is optional and currently uses its default OpenAI model/provider, so configure `OPENAI_API_KEY` for that option. Neither runs during basic retrieval-only scoring. Judge failures are returned as unavailable reasons and remain distinct from pipeline errors.

## Live API and security

The API exposes authenticated dataset listing, run submission, status, summary, per-case results, comparison, and JSON/CSV exports. Runs use the same authenticated Supabase client and `UserRetriever` as chat. Database RLS scopes persisted runs and cases to their owner. Runs execute as bounded FastAPI background tasks and state is persisted; retrieved contexts and answers are accessible only to that owner. Avoid running the synthetic dataset on a normal account: its gold IDs refer to the fixture, not arbitrary account documents. No API endpoint disables auth, RLS, or tenant isolation.

This repository currently has only the user's own-document RAG pipeline. It has no baseline switch for disabling content defenses, no reranker, and no alternate embeddings/chunking at query time. The API exposes only supported top-K and importance settings; comparisons are obtained by starting distinct runs. Cross-account attack rates cannot be measured through a content evaluation run without provisioning controlled test accounts and synthetic records.

## CLI and reports

Use JSONL predictions for retrieval-only, mocked, or externally captured runs. Reports include aggregate and category metrics, failures, and limitations. Never include provider keys in configuration. Caching across user contexts is intentionally not shared; future cache keys must include dataset hash, model/config versions, and user scope.
