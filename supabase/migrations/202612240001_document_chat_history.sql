-- Per-user activity history. Document chunks remain in the existing
-- public.documents table defined by DATABASE/supabase.
begin;

create table if not exists public.activity_history (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users(id) on delete cascade,
    document_key text,
    action text not null,
    details jsonb not null default '{}'::jsonb,
    created_at timestamptz not null default now()
);

alter table public.activity_history
    add column if not exists document_key text;
create index if not exists activity_user_created_idx
    on public.activity_history(user_id, created_at desc);

alter table public.activity_history enable row level security;
drop policy if exists "Users manage own activity history" on public.activity_history;
create policy "Users manage own activity history"
    on public.activity_history for all
    to authenticated
    using (auth.uid() = user_id)
    with check (auth.uid() = user_id);

grant select, insert, update, delete on public.activity_history to authenticated;

commit;
