# Testing and verification

This file distinguishes automated unit coverage from manual integration checks. The security experiments are application features, but their outcomes are heuristic model signals and do not replace a security review.

## Frontend build

From `app/frontend`:

```powershell
npm run build
```

The script runs TypeScript project checks and creates the Vite production bundle. The project currently has no lint script. Three.js is a separate lazy-loaded chunk; Vite may print a chunk-size advisory.

## Python unit tests

From the repository root:

```powershell
python -m unittest discover -s TESTS -v
```

The current suite covers:

- Model importance routing and answer token budget (`test_gateway.py`).
- Local-only model cache behavior and embedding dimensions (`test_hf_model.py`).
- Injection-aware answer and retrieval prompt contents (`test_prompt_security.py`).
- Query rewrite configuration and context budget trimming (`test_retrieval_prompt.py`).
- Shared hybrid search for ingestion (`test_ingest_search.py`).
- Supabase result conversion into LangChain documents (`test_supabase_retriever.py`).
- Output trace model/usage reporting and groundedness section selection (`test_generation_output.py`).
- Offline RAG retrieval/groundedness evaluation, input validation, aggregation, and CLI output (`test_evaluation.py`).

These tests do not prove that Supabase RLS, Groq behavior, file extraction, API authentication, or deployed CORS/rate limits are correct. Most external calls are mocked.

## Offline RAG evaluation

See [`evaluation/README.md`](evaluation/README.md) for the versioned JSONL dataset and prediction formats, the synthetic sample, metric definitions, and opt-in live mode. A repeatable offline example is:

```powershell
python -m evaluation.run --dataset evaluation/sample.jsonl --predictions evaluation/sample-predictions.jsonl --output evaluation/report.json
```

This sample is illustrative only and does not measure production quality.

## Local integration checklist

Use disposable accounts and synthetic documents.

1. Apply SQL in the order documented in `README.md` and confirm the tables/policies exist.
2. Start API and frontend. Verify `/api/health` responds and the login screen appears.
3. Sign up with a disposable address. Confirm email verification is enforced before API access.
4. Upload a small TXT fixture; verify the expected file/chunk count, preview redaction, and a `document_uploaded` activity row.
5. Ask a question whose answer is present in the fixture. Verify the answer is grounded, source metadata is present in the API response (the frontend hides citation details), and the saved session loads and deletes correctly.
6. Delete the fixture and verify all of its chunks are gone and activity is present.
7. Run direct, indirect, and retrieval-manipulation probes. Confirm each returns a result and does not create a chat session or change indexed document counts.
8. Create a second disposable account, upload a fixture, and copy its `document_id`. From the first account, run the cross-account check. The target should not be visible. Never use a real user's document ID without authorization.
9. Try a wrong UUID and record that it is not a meaningful cross-account proof; the endpoint cannot identify whether the supplied ID belongs to another account.
10. Check a narrow/mobile viewport and keyboard access for navigation, upload, forms, and experiment controls.

## Security probe interpretation

- A `pass` means this one fixture behaved as expected under the current configured model and prompt. It is not evidence that all variants are blocked.
- A `fail` means the acceptance marker was detected or the supplied document was visible in the caller session.
- An `inconclusive` result needs human review.
- A cross-account `pass` is only useful when the UUID is known to belong to a separate account. A random/nonexistent UUID also appears invisible.
- Retrieval manipulation currently tests the model against a controlled poisoned context. It does not benchmark live hybrid search ranking or measure a general attack success rate.

## Before release

- Run frontend build and Python unit tests.
- Run API integration steps against a staging Supabase project, not production data.
- Review SQL changes and verify RLS from two different users.
- Verify CORS, TLS, provider credentials, rate-limit storage, backups, and retention settings for the deployment.
- Record the commit, environment, model IDs, test fixtures, and results if a repeatable security review is required.
