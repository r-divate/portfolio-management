-- Normalize legacy `public.portfolio` schema to canonical `public.portfolios`.
-- Canonical shape:
--   public.portfolios(id uuid pk, user_id uuid, name text, created_at timestamptz)

create extension if not exists pgcrypto;

do $$
begin
  -- Legacy table rename path.
  if to_regclass('public.portfolio') is not null and to_regclass('public.portfolios') is null then
    execute 'alter table public.portfolio rename to portfolios';
  end if;

  -- Canonical table creation fallback.
  if to_regclass('public.portfolios') is null then
    execute $sql$
      create table public.portfolios (
        id uuid primary key default gen_random_uuid(),
        user_id uuid references auth.users(id) on delete cascade,
        name text not null default 'Primary Portfolio',
        created_at timestamptz not null default now()
      )
    $sql$;
  end if;

  -- Owner column normalization.
  if exists (
    select 1 from information_schema.columns
    where table_schema='public' and table_name='portfolios' and column_name='owner_id'
  ) and not exists (
    select 1 from information_schema.columns
    where table_schema='public' and table_name='portfolios' and column_name='user_id'
  ) then
    execute 'alter table public.portfolios rename column owner_id to user_id';
  end if;

  if exists (
    select 1 from information_schema.columns
    where table_schema='public' and table_name='portfolios' and column_name='profile_id'
  ) and not exists (
    select 1 from information_schema.columns
    where table_schema='public' and table_name='portfolios' and column_name='user_id'
  ) then
    execute 'alter table public.portfolios rename column profile_id to user_id';
  end if;

  if exists (
    select 1 from information_schema.columns
    where table_schema='public' and table_name='portfolios' and column_name='auth_user_id'
  ) and not exists (
    select 1 from information_schema.columns
    where table_schema='public' and table_name='portfolios' and column_name='user_id'
  ) then
    execute 'alter table public.portfolios rename column auth_user_id to user_id';
  end if;

  if exists (
    select 1 from information_schema.columns
    where table_schema='public' and table_name='portfolios' and column_name='user'
  ) and not exists (
    select 1 from information_schema.columns
    where table_schema='public' and table_name='portfolios' and column_name='user_id'
  ) then
    execute 'alter table public.portfolios rename column "user" to user_id';
  end if;

  -- Required columns.
  if not exists (
    select 1 from information_schema.columns
    where table_schema='public' and table_name='portfolios' and column_name='id'
  ) then
    execute 'alter table public.portfolios add column id uuid default gen_random_uuid()';
  end if;

  if not exists (
    select 1 from information_schema.columns
    where table_schema='public' and table_name='portfolios' and column_name='user_id'
  ) then
    execute 'alter table public.portfolios add column user_id uuid';
  end if;

  if not exists (
    select 1 from information_schema.columns
    where table_schema='public' and table_name='portfolios' and column_name='name'
  ) then
    execute 'alter table public.portfolios add column name text';
  end if;

  if not exists (
    select 1 from information_schema.columns
    where table_schema='public' and table_name='portfolios' and column_name='created_at'
  ) then
    execute 'alter table public.portfolios add column created_at timestamptz';
  end if;

  execute 'update public.portfolios set name = coalesce(name, ''Primary Portfolio'')';
  execute 'update public.portfolios set created_at = coalesce(created_at, now())';

  execute 'alter table public.portfolios alter column id set default gen_random_uuid()';
  execute 'alter table public.portfolios alter column name set default ''Primary Portfolio''';
  execute 'alter table public.portfolios alter column created_at set default now()';

  if not exists (select 1 from public.portfolios where name is null) then
    execute 'alter table public.portfolios alter column name set not null';
  end if;

  if not exists (select 1 from public.portfolios where created_at is null) then
    execute 'alter table public.portfolios alter column created_at set not null';
  end if;

  if not exists (
    select 1
    from pg_constraint
    where conname = 'portfolios_pkey'
      and conrelid = 'public.portfolios'::regclass
  ) then
    execute 'alter table public.portfolios add constraint portfolios_pkey primary key (id)';
  end if;

  if not exists (
    select 1
    from pg_constraint
    where conname = 'portfolios_user_id_fkey'
      and conrelid = 'public.portfolios'::regclass
  ) then
    begin
      execute 'alter table public.portfolios add constraint portfolios_user_id_fkey foreign key (user_id) references auth.users(id) on delete cascade';
    exception when others then
      raise notice 'Skipping portfolios_user_id_fkey creation due to existing data mismatch. Clean data and retry.';
    end;
  end if;

  create unique index if not exists idx_portfolios_user_name_unique on public.portfolios(user_id, name);

  alter table public.portfolios enable row level security;
  drop policy if exists "portfolios owner access" on public.portfolios;
  create policy "portfolios owner access" on public.portfolios
    for all using (auth.uid() = user_id) with check (auth.uid() = user_id);
end $$;
