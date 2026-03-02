-- WealthAI Phase 1 schema
create extension if not exists pgcrypto;

create table if not exists public.profiles (
  id uuid primary key references auth.users(id) on delete cascade,
  full_name text,
  model_provider text not null default 'openai',
  created_at timestamptz not null default now()
);

create table if not exists public.portfolios (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  name text not null default 'Primary Portfolio',
  created_at timestamptz not null default now(),
  unique (user_id, name)
);

create table if not exists public.holdings (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  portfolio_id uuid not null references public.portfolios(id) on delete cascade,
  ticker text not null,
  shares numeric(18,6) not null check (shares > 0),
  avg_cost_basis numeric(18,6) not null check (avg_cost_basis > 0),
  created_at timestamptz not null default now()
);

create table if not exists public.transactions (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  portfolio_id uuid not null references public.portfolios(id) on delete cascade,
  ticker text not null,
  side text not null check (side in ('BUY', 'SELL')),
  quantity numeric(18,6) not null check (quantity > 0),
  fill_price numeric(18,6) not null check (fill_price > 0),
  executed_at timestamptz not null,
  created_at timestamptz not null default now()
);

create table if not exists public.cash_accounts (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  portfolio_id uuid not null references public.portfolios(id) on delete cascade,
  balance numeric(18,2) not null default 0,
  updated_at timestamptz not null default now(),
  unique (portfolio_id)
);

create table if not exists public.agent_sessions (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  portfolio_id uuid references public.portfolios(id) on delete set null,
  selected_ticker text,
  created_at timestamptz not null default now()
);

create table if not exists public.agent_messages (
  id uuid primary key default gen_random_uuid(),
  session_id uuid not null references public.agent_sessions(id) on delete cascade,
  user_id uuid not null references auth.users(id) on delete cascade,
  role text not null check (role in ('user', 'assistant', 'system')),
  content text not null,
  created_at timestamptz not null default now()
);

create table if not exists public.recommendations (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  portfolio_id uuid references public.portfolios(id) on delete set null,
  ticker text not null,
  decision text not null check (decision in ('BUY', 'SELL', 'HOLD')),
  confidence numeric(4,3) not null check (confidence >= 0 and confidence <= 1),
  payload jsonb not null,
  created_at timestamptz not null default now()
);

create index if not exists idx_holdings_user_portfolio on public.holdings(user_id, portfolio_id);
create index if not exists idx_transactions_user_ticker on public.transactions(user_id, ticker, executed_at desc);
create index if not exists idx_recommendations_user_ticker on public.recommendations(user_id, ticker, created_at desc);

alter table public.profiles enable row level security;
alter table public.portfolios enable row level security;
alter table public.holdings enable row level security;
alter table public.transactions enable row level security;
alter table public.cash_accounts enable row level security;
alter table public.agent_sessions enable row level security;
alter table public.agent_messages enable row level security;
alter table public.recommendations enable row level security;

create policy "profiles owner access" on public.profiles
for all using (auth.uid() = id) with check (auth.uid() = id);

create policy "portfolios owner access" on public.portfolios
for all using (auth.uid() = user_id) with check (auth.uid() = user_id);

create policy "holdings owner access" on public.holdings
for all using (auth.uid() = user_id) with check (auth.uid() = user_id);

create policy "transactions owner access" on public.transactions
for all using (auth.uid() = user_id) with check (auth.uid() = user_id);

create policy "cash accounts owner access" on public.cash_accounts
for all using (auth.uid() = user_id) with check (auth.uid() = user_id);

create policy "agent sessions owner access" on public.agent_sessions
for all using (auth.uid() = user_id) with check (auth.uid() = user_id);

create policy "agent messages owner access" on public.agent_messages
for all using (auth.uid() = user_id) with check (auth.uid() = user_id);

create policy "recommendations owner access" on public.recommendations
for all using (auth.uid() = user_id) with check (auth.uid() = user_id);
