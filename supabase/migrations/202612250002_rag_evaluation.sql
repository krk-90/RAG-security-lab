create table if not exists public.evaluation_runs (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users(id) on delete cascade,
    dataset_id text not null,
    dataset_version text not null,
    status text not null check (status in ('queued','running','completed','failed')),
    progress integer not null default 0 check (progress between 0 and 100),
    configuration jsonb not null default '{}'::jsonb,
    summary jsonb,
    error_type text,
    created_at timestamptz not null default now(),
    started_at timestamptz,
    finished_at timestamptz
);
create index if not exists evaluation_runs_owner_created_idx on public.evaluation_runs(user_id, created_at desc);
alter table public.evaluation_runs enable row level security;
drop policy if exists evaluation_runs_owner_all on public.evaluation_runs;
create policy evaluation_runs_owner_all on public.evaluation_runs for all to authenticated using (auth.uid() = user_id) with check (auth.uid() = user_id);
grant select, insert, update, delete on public.evaluation_runs to authenticated;

create table if not exists public.evaluation_case_results (
    id bigint generated always as identity primary key,
    run_id uuid not null references public.evaluation_runs(id) on delete cascade,
    user_id uuid not null references auth.users(id) on delete cascade,
    case_id text not null,
    category text not null,
    result jsonb not null,
    created_at timestamptz not null default now(),
    unique (run_id, case_id)
);
create index if not exists evaluation_case_results_owner_run_idx on public.evaluation_case_results(user_id, run_id);
alter table public.evaluation_case_results enable row level security;
drop policy if exists evaluation_case_results_owner_all on public.evaluation_case_results;
create policy evaluation_case_results_owner_all on public.evaluation_case_results for all to authenticated using (auth.uid() = user_id) with check (auth.uid() = user_id);
grant select, insert, update, delete on public.evaluation_case_results to authenticated;
