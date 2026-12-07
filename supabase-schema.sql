create extension if not exists vector;
create extension if not exists pgcrypto;

create table if not exists public.brochures (
  id uuid primary key default gen_random_uuid(),
  owner_id uuid not null references auth.users(id) on delete cascade,
  file_name text not null,
  model text,
  uploaded_at timestamptz not null default now(),
  status text not null default 'processing' check (status in ('processing','ready','failed')),
  page_count integer default 0,
  chunk_count integer default 0,
  error text,
  storage_path text not null,
  file_data bytea
);

alter table public.brochures add column if not exists file_data bytea;

create table if not exists public.brochure_chunks (
  id bigserial primary key,
  document_id uuid not null references public.brochures(id) on delete cascade,
  owner_id uuid not null references auth.users(id) on delete cascade,
  page_number integer not null,
  content text not null,
  embedding vector(1536) not null
);
create index if not exists brochure_chunks_owner_idx on public.brochure_chunks(owner_id);
create index if not exists brochure_chunks_embedding_idx on public.brochure_chunks using ivfflat (embedding vector_cosine_ops) with (lists = 100);

alter table public.brochures enable row level security;
alter table public.brochure_chunks enable row level security;
create policy "owners read brochures" on public.brochures for select using (auth.uid() = owner_id);
create policy "owners manage brochures" on public.brochures for all using (auth.uid() = owner_id) with check (auth.uid() = owner_id);
create policy "owners read chunks" on public.brochure_chunks for select using (auth.uid() = owner_id);
create policy "owners manage chunks" on public.brochure_chunks for all using (auth.uid() = owner_id) with check (auth.uid() = owner_id);
