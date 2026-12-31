-- ProjectIQ — Supabase PostgreSQL Schema
-- Run in Supabase SQL Editor. Enables RLS on all user-owned tables.

-- Extensions
create extension if not exists "uuid-ossp";
create extension if not exists "pgcrypto";

-- ============ PROFILES ============
create table public.profiles (
  id uuid primary key references auth.users(id) on delete cascade,
  email text not null,
  full_name text,
  avatar_url text,
  headline text,
  created_at timestamptz default now(),
  updated_at timestamptz default now()
);

-- ============ CONNECTED ACCOUNTS (GitHub etc.) ============
create table public.connected_accounts (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  provider text not null check (provider in ('github','gitlab','bitbucket')),
  provider_user_id text not null,
  access_token_encrypted text not null, -- Fernet-encrypted, never plaintext
  refresh_token_encrypted text,
  scopes text[] default '{}',
  created_at timestamptz default now(),
  updated_at timestamptz default now(),
  unique(user_id, provider)
);

-- ============ PROJECTS ============
create table public.projects (
  id text primary key, -- app-generated (pj_...)
  user_id uuid not null, -- auth.uid(); ownership enforced by RLS + app layer
  name text not null,
  description text,
  category text not null default 'other',
  source_type text not null check (source_type in ('github','zip','manual')),
  github_url text,
  github_repo_id bigint,
  storage_path text, -- Supabase Storage path for uploaded ZIP
  tech_stack text[] default '{}',
  languages text[] default '{}',
  frameworks text[] default '{}',
  is_synthetic boolean default false, -- demo/sample data flag
  created_at timestamptz default now(),
  updated_at timestamptz default now()
);
create index idx_projects_user on public.projects(user_id);
create index idx_projects_category on public.projects(category);

-- ============ PROJECT FILES METADATA ============
create table public.project_files_metadata (
  id uuid primary key default gen_random_uuid(),
  project_id text not null references public.projects(id) on delete cascade,
  file_path text not null,
  file_size_bytes bigint,
  language text,
  loc integer default 0,
  hash text,
  created_at timestamptz default now()
);
create index idx_files_project on public.project_files_metadata(project_id);

-- ============ PROJECT ANALYSES ============
create table public.project_analyses (
  id text primary key, -- app-generated (an_...)
  project_id text not null references public.projects(id) on delete cascade,
  status text not null default 'pending' check (status in ('pending','running','completed','failed')),
  detected_category text,
  summary jsonb default '{}',
  code_quality jsonb default '{}',
  architecture jsonb default '{}',
  recommendations jsonb default '[]',
  started_at timestamptz,
  completed_at timestamptz,
  error_message text,
  created_at timestamptz default now()
);
create index idx_analyses_project on public.project_analyses(project_id);

-- ============ METRICS ============
create table public.metrics (
  id text primary key, -- app-generated (mt_...)
  analysis_id text not null references public.project_analyses(id) on delete cascade,
  project_id text not null references public.projects(id) on delete cascade,
  name text not null,
  value double precision, -- null when not_measured
  value_text text, -- for non-numeric values
  unit text,
  category text, -- ml, backend, web, etc.
  methodology text,
  source text, -- file path, test name, benchmark run id
  verification_status text not null check (
    verification_status in (
      'automatically_detected','experimentally_measured',
      'user_provided','estimated','not_measured'
    )
  ),
  reproducibility text, -- steps to reproduce
  measured_at timestamptz default now(),
  created_at timestamptz default now()
);
create index idx_metrics_analysis on public.metrics(analysis_id);
create index idx_metrics_project on public.metrics(project_id);

-- ============ BENCHMARK RUNS ============
create table public.benchmark_runs (
  id uuid primary key default gen_random_uuid(),
  project_id text not null references public.projects(id) on delete cascade,
  analysis_id text references public.project_analyses(id) on delete set null,
  benchmark_type text not null, -- latency, throughput, load_test, inference
  config jsonb default '{}',
  results jsonb default '{}',
  environment jsonb default '{}', -- cpu, memory, python version
  status text default 'completed',
  created_at timestamptz default now()
);
create index idx_benchmarks_project on public.benchmark_runs(project_id);

-- ============ RESUME BULLETS ============
create table public.resume_bullets (
  id text primary key, -- app-generated (bl_...)
  project_id text not null references public.projects(id) on delete cascade,
  analysis_id text references public.project_analyses(id) on delete set null,
  bullet_text text not null,
  variation_index integer default 0,
  metrics_used jsonb default '[]', -- metric ids backing this bullet
  is_edited boolean default false,
  created_at timestamptz default now()
);
create index idx_bullets_project on public.resume_bullets(project_id);

-- ============ ACTIVITY LOGS ============
create table public.activity_logs (
  id text primary key, -- app-generated (ac_...)
  user_id uuid not null, -- ownership enforced by RLS + app layer
  project_id uuid references public.projects(id) on delete set null,
  action text not null, -- project_created, analysis_completed, bullet_generated, etc.
  metadata jsonb default '{}',
  created_at timestamptz default now()
);
create index idx_activity_user on public.activity_logs(user_id);

-- ============ ROW LEVEL SECURITY ============
alter table public.profiles enable row level security;
alter table public.connected_accounts enable row level security;
alter table public.projects enable row level security;
alter table public.project_files_metadata enable row level security;
alter table public.project_analyses enable row level security;
alter table public.metrics enable row level security;
alter table public.benchmark_runs enable row level security;
alter table public.resume_bullets enable row level security;
alter table public.activity_logs enable row level security;

-- Users can only access their own data
create policy "Users manage own profile" on public.profiles
  for all using (auth.uid() = id) with check (auth.uid() = id);

create policy "Users manage own connected accounts" on public.connected_accounts
  for all using (auth.uid() = user_id) with check (auth.uid() = user_id);

create policy "Users manage own projects" on public.projects
  for all using (auth.uid() = user_id) with check (auth.uid() = user_id);

create policy "Users manage own files" on public.project_files_metadata
  for all using (
    exists (select 1 from public.projects p where p.id = project_id and p.user_id = auth.uid())
  ) with check (
    exists (select 1 from public.projects p where p.id = project_id and p.user_id = auth.uid())
  );

create policy "Users manage own analyses" on public.project_analyses
  for all using (
    exists (select 1 from public.projects p where p.id = project_id and p.user_id = auth.uid())
  ) with check (
    exists (select 1 from public.projects p where p.id = project_id and p.user_id = auth.uid())
  );

create policy "Users manage own metrics" on public.metrics
  for all using (
    exists (select 1 from public.projects p where p.id = project_id and p.user_id = auth.uid())
  ) with check (
    exists (select 1 from public.projects p where p.id = project_id and p.user_id = auth.uid())
  );

create policy "Users manage own benchmarks" on public.benchmark_runs
  for all using (
    exists (select 1 from public.projects p where p.id = project_id and p.user_id = auth.uid())
  ) with check (
    exists (select 1 from public.projects p where p.id = project_id and p.user_id = auth.uid())
  );

create policy "Users manage own bullets" on public.resume_bullets
  for all using (
    exists (select 1 from public.projects p where p.id = project_id and p.user_id = auth.uid())
  ) with check (
    exists (select 1 from public.projects p where p.id = project_id and p.user_id = auth.uid())
  );

create policy "Users manage own activity" on public.activity_logs
  for all using (auth.uid() = user_id) with check (auth.uid() = user_id);

-- ============ TRIGGERS ============
create or replace function public.handle_updated_at()
returns trigger as $$
begin
  new.updated_at = now();
  return new;
end;
$$ language plpgsql;

create trigger trg_profiles_updated before update on public.profiles
  for each row execute function public.handle_updated_at();
create trigger trg_projects_updated before update on public.projects
  for each row execute function public.handle_updated_at();
create trigger trg_connected_updated before update on public.connected_accounts
  for each row execute function public.handle_updated_at();

-- Auto-create profile on signup
create or replace function public.handle_new_user()
returns trigger as $$
begin
  insert into public.profiles (id, email, full_name)
  values (new.id, new.email, coalesce(new.raw_user_meta_data->>'full_name', ''));
  return new;
end;
$$ language plpgsql security definer;

create trigger on_auth_user_created
  after insert on auth.users
  for each row execute function public.handle_new_user();
