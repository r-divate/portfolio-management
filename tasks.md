# WealthAI Tasks

## 0. Program Setup
- [x] Create monorepo scaffolding (`apps/web`, `apps/api`, `packages/shared`, `infra`)
- [x] Add workspace tooling (`pnpm` scripts, lint/typecheck/test entrypoints)
- [x] Add environment templates (`.env.example`)
- [x] Add CI skeleton (`.github/workflows/ci.yml`)

## 1. Supabase Foundation
- [x] Initial schema migration for auth-linked tables, holdings, transactions, chat, recommendations
- [x] Enable and define RLS policies for tenant isolation
- [ ] Add migration tests

## 2. Backend API (FastAPI)
- [x] App bootstrap + health endpoint + versioned router
- [x] JWT auth dependency scaffold
- [x] Holdings CRUD endpoints
- [x] CSV preview/commit ingestion endpoint scaffold
- [x] Market context endpoint (yfinance adapter)
- [x] News endpoint (NewsAPI adapter)
- [x] Recommendation endpoint scaffold
- [x] Agent chat endpoint with deterministic tool routing
- [x] Groq `openai/gpt-oss-120b` reasoner via PydanticAI with tool-context guardrails + deterministic fallback
- [x] Supabase-backed holdings persistence integration (with in-memory fallback)
- [ ] Transaction rollups and portfolio performance materialization

## 3. Frontend App (Next.js)
- [x] App shell with left nav / center content / right AI panel
- [x] Fintech dark design tokens and base UI
- [x] Custom auth pages (login/signup)
- [x] Portfolio table scaffold + ticker context sync to AI panel
- [x] Decision card UI scaffold
- [x] Session-protected routing + live holdings CRUD + live agent chat integration
- [x] CSV upload flow with preview/commit wiring

## 4. Testing & Reliability
- [x] Backend unit tests for recommendation logic and router behavior
- [ ] Frontend E2E tests (Playwright)
- [ ] Rate limiting, retries, structured logging

## 5. Docs
- [x] Root README with setup and structure
- [ ] Add architecture decision records and API examples
