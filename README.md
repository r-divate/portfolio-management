# WealthAI

WealthAI runs as a single Vercel project with a root Next.js app and a root Python function entrypoint that forwards to the FastAPI backend in `apps/api`.

## Structure

- `app`, `components`, `lib`: Next.js 15 frontend
- `api/index.py`: Vercel Python entrypoint for the FastAPI backend
- `apps/api`: FastAPI services, agent orchestration, data APIs
- `packages/shared`: shared TypeScript contracts
- `infra/supabase`: SQL migrations and RLS policies

## Quickstart

### Prereqs
- Node 20+
- pnpm 9+
- Python 3.11+
- uv (recommended) or pip

### Install

```bash
pnpm install
cd apps/api
uv venv
source .venv/bin/activate
uv pip install -e .[dev]
```

### Run

```bash
# terminal 1
pnpm dev

# terminal 2
source apps/api/.venv/bin/activate
pnpm dev:api
```

### Checks

```bash
pnpm lint
pnpm typecheck
pnpm test
```

## Vercel

This repo is structured for a single Vercel project:
- Next.js is served from the repo root.
- Python API requests are served by `api/index.py`, which imports the existing FastAPI app from `apps/api`.
- In production, leave `NEXT_PUBLIC_API_URL` unset so the frontend calls same-origin `/api/v1/...`.
- In local development, `NEXT_PUBLIC_API_URL` can stay `http://localhost:8000` while Next and FastAPI run separately.

## Auth Verification

The FastAPI backend verifies Supabase access tokens using Supabase JWKS:
- JWKS endpoint: `https://<project-ref>.supabase.co/auth/v1/.well-known/jwks.json`
- Configure `SUPABASE_URL` in `.env`
- Optional cache TTL: `SUPABASE_JWKS_TTL_SECONDS` (default: `600`)

## Current Phase 1 Scope

- Email/password signup/login pages wired to Supabase Auth.
- Dashboard session guard (redirects to `/auth/login` when unauthenticated).
- Holdings CRUD wired from web -> API.
- CSV import wired with preview/commit from web -> API.
- API holdings persistence uses Supabase when `SUPABASE_URL` + `SUPABASE_SERVICE_ROLE_KEY` are set.
- Automatic in-memory fallback when Supabase API env is missing.

## Agent Reasoner

`/api/v1/agent/chat` now uses Groq `openai/gpt-oss-120b` via PydanticAI with tool-guardrailed context:
- `get_portfolio_data`
- `fetch_market_context`
- `search_news_evidence`
- `fetch_options_chain_data`

Set:
- `EXA_API_KEY`
- `EXA_BASE_URL` (default `https://api.exa.ai`)
- `NEWS_DEFAULT_LOOKBACK_DAYS` (default `7`)
- `NEWS_CANDIDATE_LIMIT` (default `8`)
- `NEWS_RETURN_LIMIT` (default `4`)
- `NEWS_EXCERPT_MAX_CHARACTERS` (default `700`)
- `POLYGON_API_KEY`
- `POLYGON_BASE_URL` (default `https://api.polygon.io`)
- `POLYGON_OPTIONS_DATA_FEED` (`realtime` or `delayed`; default `delayed`)
- `OPTIONS_DEFAULT_MIN_DTE` (default `21`)
- `OPTIONS_DEFAULT_MAX_DTE` (default `45`)
- `OPTIONS_MAX_CONTRACTS_RETURNED` (default `40`)
- `OPTIONS_CANDIDATE_COUNT` (default `3`)
- `GROQ_API_KEY`
- `GROQ_MODEL` (default `openai/gpt-oss-120b`)
- `GROQ_BASE_URL` (default `https://api.groq.com`)
- `GROQ_REASONING_EFFORT` (`low`, `medium`, or `high`; default `high`)
- `AGENT_OBSERVABILITY_ENABLED` (`true` or `false`)
- `AGENT_OBSERVABILITY_CAPTURE_CONTENT` (`true` or `false`)
- `JUDGMENT_API_KEY`
- `JUDGMENT_ORG_ID`
- `JUDGMENT_PROJECT_NAME` (default `wealthai`)

If Groq is unavailable, deterministic fallback is used and response metadata includes fallback reason.

News retrieval is Exa-backed and returns excerpt-level evidence with citations instead of headline-only metadata.

Options retrieval is Polygon-backed and powers strict covered-call / cash-secured-put screening with normalized contracts, greeks, IV, and delay labeling.

## Agent Observability

When `AGENT_OBSERVABILITY_ENABLED=true`, the API configures Judgment Labs and emits:
- root agent traces
- tool spans with args, results, cache hits, and durations
- model-side tool call / tool result events
- final run metadata including tools used, fallback reason, and citations

Each `/api/v1/agent/chat` response includes an `agent_run_id` so a response can be correlated with its external trace.

## Canonical Supabase Schema

The backend now expects canonical tables/columns (no legacy aliases at runtime):
- `public.portfolios` with `user_id`
- `public.holdings` with `portfolio_id`, `user_id`, `ticker`, `shares`, `avg_cost_basis`

If your existing DB has legacy shape (for example `public.portfolio`), apply migrations in order:
- `infra/supabase/migrations/0001_initial_schema.sql`
- `infra/supabase/migrations/0002_portfolio_to_portfolios_canonical.sql`

After applying, restart API:

```bash
source apps/api/.venv/bin/activate
pnpm dev:api
```

The API runs a startup schema check and will fail fast with a clear message if required tables/columns are missing.
