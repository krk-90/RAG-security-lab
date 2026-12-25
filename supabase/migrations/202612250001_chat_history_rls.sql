-- Persistent per-user chat history. The existing chunk-based documents table is
-- intentionally left unchanged; uploaded file identity lives in document metadata.
begin;

create table if not exists public.chat_sessions (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users(id) on delete cascade,
    title text not null default 'New chat',
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

create table if not exists public.chat_messages (
    id uuid primary key default gen_random_uuid(),
    session_id uuid not null references public.chat_sessions(id) on delete cascade,
    role text not null check (role in ('user', 'assistant')),
    content text not null,
    metadata jsonb not null default '{}'::jsonb,
    created_at timestamptz not null default now()
);

create table if not exists public.activity_history (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users(id) on delete cascade,
    document_key text,
    action text not null,
    details jsonb not null default '{}'::jsonb,
    created_at timestamptz not null default now()
);
alter table public.activity_history add column if not exists document_key text;

create index if not exists chat_sessions_user_updated_idx
    on public.chat_sessions(user_id, updated_at desc);
create index if not exists chat_messages_session_created_idx
    on public.chat_messages(session_id, created_at);
create index if not exists activity_user_created_idx
    on public.activity_history(user_id, created_at desc);

alter table public.documents enable row level security;
drop policy if exists "Delete own documents" on public.documents;
create policy "Delete own documents"
    on public.documents for delete
    to authenticated
    using (auth.uid() = user_id);
grant delete on public.documents to authenticated;

alter table public.chat_sessions enable row level security;
alter table public.chat_messages enable row level security;
alter table public.activity_history enable row level security;

drop policy if exists "Users manage own chat sessions" on public.chat_sessions;
create policy "Users manage own chat sessions"
    on public.chat_sessions for all
    to authenticated
    using (auth.uid() = user_id)
    with check (auth.uid() = user_id);

drop policy if exists "Users access own chat messages" on public.chat_messages;
create policy "Users access own chat messages"
    on public.chat_messages for all
    to authenticated
    using (
        exists (
            select 1 from public.chat_sessions s
            where s.id = chat_messages.session_id and s.user_id = auth.uid()
        )
    )
    with check (
        exists (
            select 1 from public.chat_sessions s
            where s.id = chat_messages.session_id and s.user_id = auth.uid()
        )
    );

drop policy if exists "Users manage own activity history" on public.activity_history;
create policy "Users manage own activity history"
    on public.activity_history for all
    to authenticated
    using (auth.uid() = user_id)
    with check (auth.uid() = user_id);

grant select, insert, update, delete on public.chat_sessions to authenticated;
grant select, insert, update, delete on public.chat_messages to authenticated;
grant select, insert on public.activity_history to authenticated;

commit;
