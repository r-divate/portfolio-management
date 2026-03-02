# WealthAI

Monorepo for WealthAI (Next.js frontend + FastAPI agent backend + shared contracts).

## Structure

- `apps/web`: Next.js 15 dashboard and auth UI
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
python -m venv .venv
source .venv/bin/activate
pip install -e .[dev]
```

### Run

```bash
# terminal 1
pnpm dev:web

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
