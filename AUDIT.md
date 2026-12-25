# Audit and activity data

The application has user-visible activity history and saved chat history. These are operational records, not an immutable audit system.

## Activity events

The API writes rows to `public.activity_history` through the best-effort `record_activity` helper.

| Action | When recorded | Details stored |
| --- | --- | --- |
| `document_uploaded` | Upload and ingestion succeed | Redacted filename and chunk count; `document_key` is the upload key |
| `document_deleted` | Owned document chunks are deleted | Number of deleted chunks; document key |
| `chat_message` | Chat answer and message persistence succeed | Session ID and model importance tier; no prompt or answer body in this activity row |
| `chat_deleted` | Owned chat session is deleted | Session ID |

The activity endpoint returns up to the latest 100 events for the authenticated user. The table has a per-user RLS policy. The current migration permits authenticated users to manage their own activity rows, so the records are not append-only or tamper-evident.

`record_activity` intentionally swallows insert errors. An upload, deletion, or chat operation can succeed even if its activity insert fails. Activity history therefore must not be used as the sole record for billing, legal retention, incident response, or compliance evidence.

## Saved chat data

Chat questions and assistant answers are stored in `public.chat_messages`, associated with `public.chat_sessions`. Assistant metadata includes retrieval source information and latency. The frontend currently omits source panels from the conversation display, but the API returns `sources` and saved assistant metadata retains them. Hiding a field in the UI is not deletion from storage or an authorization control.

Chat messages are sensitive user content. The current code does not define automatic expiry or a retention schedule. Deleting a chat session cascades to its messages according to the schema. Account deletion cascades sessions/activity via their `auth.users` foreign keys; validate this behavior in the target Supabase project before relying on it.

## Security experiment records

The experiment endpoint does not create chat sessions, insert chat messages, or add activity rows. It returns only an experiment key, a coarse status, and a summary. Model answers and test prompts are not returned by this endpoint. The cross-account probe returns whether the supplied UUID is visible to the caller's session; it does not return document content or owner details.

## Access and retention

- `/api/v1/activity` filters by the authenticated user ID and is covered by RLS.
- Chat session list/load/delete routes include owner checks and are covered by session/message RLS.
- No automatic retention, archival, export, or tamper-evidence mechanism is implemented.
- Database backups, access logs, provider logs, and hosting logs have separate retention policies outside this application; configure them with the relevant providers.

## Recommended operational review

1. Confirm RLS is enabled and policies are active in the deployed Supabase project.
2. Decide how long to retain chat messages, source metadata, and activity events.
3. Restrict database-console and backup access.
4. Review provider and hosting retention settings for prompts, outputs, and request logs.
5. If immutable auditing is required, write events to a separately controlled append-only system with appropriate integrity and retention controls; do not assume the current table provides that property.
