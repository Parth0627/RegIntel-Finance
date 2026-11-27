# RegIntel Finance: Code Map

Read-only review of branch `claude-review` (commit 21390b8), 2026-11-26. This file describes the code as built. It is not a feature overview.

## Orientation

- **Backend:** Python 3.11, FastAPI, SQLAlchemy 2 (async), Alembic (19 migrations, 0001 to 0019), Celery with Redis (only `tasks.ping`), Neo4j, pgvector, Docling and OCR, sentence-transformers. Postgres is the main target, with a SQLite fallback (`backend/app/core/config.py:103`, `backend/app/db/session.py:27`).
- **Frontend:** React 18, Vite, TypeScript, Tailwind 3, ECharts, Cytoscape, Playwright. No frontend unit-test runner.
- **Services** (`infra/docker-compose.yml`): postgres 5432, redis 6379, neo4j 7474 and 7687, api 8000, worker (celery), frontend (nginx) on host port 5173 proxying `/v1/` to the api. The Vite dev server also proxies `/v1` to 127.0.0.1:8000.
- **Commands:**
  - Tests: `.\.venv\Scripts\python.exe -m pytest backend/tests -v` (about 308 tests)
  - Build: `npm run build` (`tsc && vite build`)
  - E2E: Playwright (about 43 tests, desktop and tablet) against `npm run preview`
- **Env var names:**
  - In `.env.example`: ENVIRONMENT, LOG_LEVEL, CORPUS_VERSION, APP_PORT, FRONTEND_PORT, POSTGRES_*, DATABASE_URL, DATABASE_SYNC_URL, REDIS_*, CELERY_*, NEO4J_*, STORAGE_PATH, GEMINI_API_KEY.
  - In `.env` only: BROKER_PROVIDER, ANGEL_*, MARKET_DATA_FALLBACK, GROQ_API_KEY, GROQ_MODEL, LLM_PRIMARY, LLM_FALLBACK, GEMINI_MODEL.
  - Only in `config.py` with defaults: ADMIN_MODE, ADMIN_TOKEN, GROQ_DAILY_*_CAP, SUMMARY_*, CHAT_PER_USER_PER_HOUR, DEFAULT_STARTING_BALANCE, SIMULATION_FEE_*, BASE_CURRENCY, FEATURE_* flags.
- **Docs that don't match the code:**
  - The README says migrations are 0001 to 0010; there are 19.
  - The README seed command uses `-U postgres -d regintel`, but the compose defaults are `regintel` and `regintel_db`.
  - `docs/PROGRESS.md` says M1.11 is current and repeats some entries.
  - `.env.example` is missing the Groq, LLM and broker variables.
  - `frontend/src/routes.tsx` is a placeholder.
  - `data/regintel.db-shm` and `data/regintel.db-wal` are committed to git.

## System as built

RegIntel Finance is a FastAPI and React app for Indian IPO and filing documents.

- **M1** turns PDFs into evidence-linked facts: registry, parse, chunk and embed, rule plus Gemini extraction, entity resolution, validation, a human review queue, then Postgres facts and a Neo4j graph (through an outbox). Long jobs run in the API process or from scripts, not in Celery.
- **M2** provides market and compare views, LLM summaries (Groq, then Gemini, then a template) gated by a validator, and filing Q&A using retrieval.
- **M3** is a curated glossary plus a terms chatbot.
- **M4** is a virtual-portfolio ledger and order engine with analytics, behaviour, attribution, goals, stress tests, replay scenarios and an LLM debrief.
- **Auth:** real accounts with JWT access tokens and rotating refresh cookies, used by the backend and the frontend (see Auth and guards).

## Module map

### M1: filings, extraction, review, graph

- **Routes** in `backend/app/api/v1/`:
  - `filings.py`: upload, json, get, pdf, parse, pages, tables, index, extract, validate
  - `extraction.py`: `/extraction-runs/{id}`
  - `jobs.py`: `/jobs/{id}`
  - `review.py`: items, item, decision, sync
  - `entities.py`: resolve, get, aliases, alias approve, merge
  - `companies.py`: list, coverage, facts, graph
  - `facts.py`: validation
  - `evidence.py`: evidence record, page-image
  - `ingestion_requests.py`, `debug.py`
- **Services** in `backend/app/services/`: `m1_ingestion/*`, `m1_extraction/*`, `m1_validation/*`, `m1_review/*`, `m1_facts/*`, `m1_graph/*`
- **Repositories:** all 9 in `backend/app/repositories/` are M1-only.
- **Frontend:** `frontend/src/pages/Company.tsx`, `frontend/src/pages/admin/*`

### M2: market data, compare, summary, filing Q&A

- **Routes:** `market.py` (overview, sectors, movers), `compare.py` (compare, summary, prices, shareholding), `instruments.py` (list, get, summary), `chat.py` (`/chat/query`)
- **Services:** `services/market/*`, `services/m2_rag/*`, `services/m2_comparison/insights.py`, `services/llm/*`
- **Prompts:** `prompts/summary_v2.md` (v1 is the fallback), `prompts/qa_v1.md`
- **Frontend:** `pages/Compare.tsx`, `pages/StockPage.tsx`, `pages/MarketsPage.tsx`, `components/domain/*`

### M3: glossary and chat

- **Routes:** `glossary.py`, `terms.py` (list, get, example, example-options, explain, chat sessions and feedback)
- **Admin routes** for glossary and terms are in `admin.py`.
- **Services:** `services/m3_learning/*`
- **Data:** `config/glossary_terms.yaml` and `data/glossary/terms.yaml` (two glossary sources)
- **Prompts:** `prompts/term_chat_v1.md`, `prompts/term_paraphrase_v1.md`
- **Frontend:** `pages/Terms.tsx`, `pages/Chat.tsx`, `components/terms/*`

### M4: portfolio, ledger, replay, debrief

- **Routes:** `portfolios.py` (20 routes: create and list, quote lookup, get and delete, orders and preview, analytics, equity-curve, behaviour, attribution, decisions, export, debrief and debriefs, goals, stress-test, report)
- **Services:** `services/m4_portfolio/*`. `simulation_clock.get_view_date` is the replay clock.
- **Data:** `data/scenarios/scenario_{a_2022,b_2023,c_2024}.yaml`
- **Prompts:** `prompts/session_debrief_v2.md`
- **Frontend:** `pages/PortfolioPage.tsx`, `components/portfolio/*`

### Shared code

- **Models** (15): chat, entities, extraction, filings, glossary, graph, indexing, instruments, market, metrics, parsing, portfolio, review, sanity, validation.
- **Config:** `config/banned_phrases.yaml`
- **Seed, ingest and eval scripts:** `backend/app/scripts/*` (about 26)

## LLM layer

- **Clients:** `services/llm/groq_client.py` and `services/llm/gemini_client.py` make raw httpx calls.
- **Summary flow:** Groq, one Groq retry, Gemini, then the template (`services/llm/summary_service.py`). Every LLM result must pass `validate_summary`. Daily request and token caps and a per-user hourly limit send users to the template.
- **Caching:** the template result is cached under the same key for 10 minutes (line 299). The cache is in process memory, with one instance each in `compare.py:22` and `instruments.py:18`.
- **Provider routing:** `LLM_PRIMARY` and `LLM_FALLBACK` are only read by `m3_learning/chatbot_service.py:554`. Summary, Q&A (`m2_rag/qa_service.py`) and debrief (`m4_portfolio/debrief_service.py`) always try Groq first. Paraphrase uses Gemini only.

## Auth and guards

Updated for the auth branch (AUTH-2, 2026-11-27).

- **Accounts:**
  - `users`, `refresh_tokens`, `auth_events` and `rate_limits`, created by Alembic `0021_auth_tables`
  - owner columns from `0022_owner_columns`: `portfolio.owner_user_id`, `chat_session.owner_user_id` and `ingestion_request.requested_by_user_id`
- **Passwords:** bcrypt with cost 12. The policy is 10 to 72 bytes, not among the 1,000 most common passwords (`services/auth/common_passwords.txt`, from SecLists, MIT licence), and not containing the email name or display name.
- **Tokens:**
  - The access token is a JWT (HS256, 15 minutes, signed with `JWT_SECRET`) sent as `Authorization: Bearer`.
  - The refresh token is an opaque random value, valid for 7 days, stored only as SHA-256 and rotated on every use.
  - Reusing a token after it has been rotated revokes its whole family, except within a 10-second grace window for two tabs refreshing at once.
- **Refresh cookie:** `regintel_refresh` is httpOnly, SameSite=Lax and scoped to `/v1/auth`. Refresh and logout also require `X-Requested-With`.
- **Endpoints** (`api/v1/auth.py`): register, login, refresh, logout, me (GET, PATCH and DELETE) and change-password. Five failed logins lock the account for 10 minutes, and the error message is always the same.
- **Guards** (`api/deps_auth.py`): every `/v1` route declares exactly one of `public`, `require_user` or `require_admin`. `tests/api/test_route_protection.py` reads the live route table and fails on a route that has no guard or an unexpected one. Guards trust the signed token, without a database lookup.
- **Ownership:** a portfolio or chat session belonging to someone else returns 404. Chat history and filing Q&A take the caller from the token.
- **Rate limits:** stored in the database (no Redis). They cover login and register per IP, and the AI routes per user and per IP.
- **Removed:** the shared `ADMIN_TOKEN`, `ADMIN_MODE`, `X-Session-ID` ownership, the portfolio handover rule, and `user_id` query parameters.
- **CORS:** only the origins listed in `CORS_ALLOWED_ORIGINS`, never `*`.
- **Debug route:** `/debug/search` is mounted only when `ENVIRONMENT=development`, and it is admin only.
- **Startup check:** outside development the API refuses to start without a `JWT_SECRET` of at least 32 bytes.
- **Email codes** (AUTH-3, Alembic `0023_otp_challenges`, `services/auth/otp.py`):
  - **Code:** 6 digits, only HMAC-SHA256 with `OTP_PEPPER` stored, valid 10 minutes, single use; 5 wrong tries cancel it, and a new code cancels the previous one.
  - **Sending limits:** one per address per 60 seconds, 5 per address and 20 per IP each hour, checked before any account lookup.
  - **Sign-up:** registration always creates an unverified account (or, for a verified address, sends an "account exists" email) with the same response, and unverified users get `EMAIL_NOT_VERIFIED` at login.
  - **Endpoints:** `verify-email`, `resend-code`, `forgot-password`, `reset-password/verify` (returns a one-time 10-minute reset token) and `reset-password`, which revokes every refresh token, clears the lockout and sends a notice. No code at ordinary sign-in.
- **Email** (`services/email/`, templates in `app/emails/`):
  - **Backends:** `smtp`, `console` (development only, refused in production), `memory` (unit tests) and `file` (development and test only; writes JSON to `EMAIL_FILE_DIR` for browser tests).
  - **Sending:** after the response, as a background task. Failures are logged with a masked address and never the code.
  - **Setup:** see `docs/EMAIL_SETUP.md`.
- **Seeding:** `PYTHONPATH=. python -m app.scripts.seed_users` (run from `backend/`) creates the admin from `SEED_ADMIN_EMAIL` and `SEED_ADMIN_PASSWORD`, plus demo customers whose passwords are printed once. Running it again changes nothing. It also gives the demo portfolios and their rows to the first demo customer.
- **Ownership** (AUTH-5): every per-user table has `owner_user_id` (Alembic `0024_child_owner_columns`; child rows copy it from their parent on insert). Per-user routes use `OwnedDb` (`api/deps_auth.py`), which marks the session so `db/owner_scope.py` adds the owner filter to every ORM query; other accounts' rows answer 404. `services/auth/ownership.py` lists owned tables; `scripts/backup_user_data.py` exports and counts them; `scripts/legacy_data.py` (admin only) handles rows with no owner. `tests/api/test_owner_isolation.py` checks every per-user route.
- **Admin user management:** `api/v1/admin_users.py` (`/v1/admin/users`: list, detail, PATCH role or is_active, unlock, sign-out, verify-email, send-code, DELETE) on `services/auth/admin_users.py`, which holds the rules: no self-actions, never remove the last active admin, revoke sessions on role change, disable and delete, and record every action in `auth_events` with the acting admin. `require_admin` re-checks the account's role and status in the database (`ADMIN_LIVE_ROLE_CHECK`, on by default), so a demoted or disabled admin loses access at once. Account deletion (self-service and admin) shares `AuthService.purge_user`. Tests: `tests/api/test_admin_users.py`, `frontend/e2e/admin-users.spec.ts`.
- **Glossary editing:** `PATCH /v1/admin/glossary/terms/{term_id}` (`services/m3_learning/glossary_editing.py`) edits a term with an audit entry; approval is refused while placeholder text remains (`TERM_INCOMPLETE`); drafts from unknown terms use `clean_term_name`. Category `technical` added. Tests: `tests/api/test_glossary_editing.py`, `frontend/e2e/glossary-editing.spec.ts`.
- **AI limits:** `ai_rate_limit` (per user, per IP, global `AI_GLOBAL_PER_HOUR`) plus per-feature limits for summaries, chat and debriefs, all in the `rate_limits` table.
- **Frontend** (AUTH-4):
  - `api/http.ts`: `authFetch` keeps the access token in memory only (never in storage), adds `Authorization` and `X-Requested-With`, and after a 401 refreshes once (shared between calls) and retries once; if that fails the session is cleared. Every API client and admin page uses it.
  - `auth/AuthContext.tsx`: restores the session from the refresh cookie on load, refreshes 60 seconds before expiry, and takes the role from `/me` and the login answer. `auth/authClient.ts` covers every `/v1/auth` endpoint.
  - Screens (`pages/auth/`): `/signin`, `/signup`, `/verify-email`, `/forgot-password`, `/reset-password`; `pages/AccountPage.tsx` at `/account`. Shared parts in `components/auth/` (six-box `CodeInput`, `CodeStep`, `PasswordPolicy`, `AuthLayout`, `SignInPrompt`). Old `/login`, `/register` and `/admin/login` redirect.
  - Guards (`App.tsx`): `/portfolio` and `/account` need sign-in; `/admin/*` needs sign-in and ADMIN, and a customer gets the no-access page. Admin links appear only for admins.
  - AI features (Compare summary, stock filing Q&A, Terms chat, ingestion requests) show "Sign in to use this" when signed out and make no API call.
- **Browser tests:** `npm run test:auth-e2e` (`frontend/e2e/run-auth-e2e.mjs`) copies the database into a temporary folder, migrates it, seeds an admin with a random in-memory password, runs the API on 8001 with the file email backend and LLM keys blank, and runs `e2e/auth-roles.spec.ts` against Vite on 5174. Everything is deleted afterwards.

## Replay (as-of date) correctness

- `get_view_date` is used by attribution, goals, report and stress.
- **Gaps:**
  - Analytics without a date uses the newest `PriceBar` in the whole table (`analytics_service.py:68`).
  - `/analytics` and `/equity-curve` accept a date from the client.
  - Behaviour uses `datetime.now()` (`behaviour_service.py:153`).
  - Export uses `date.today()` (`portfolios.py:489`).
- Price lookups themselves are correctly limited to `<= date`.

## Summary validation

- `services/llm/summary_validator.py` checks numbers against the data pack, banned phrases (YAML plus a hardcoded fallback list), the Simple-view stats words (line 46), Simple-view length (rejects only over 135 words, line 181, so there's no 60-word minimum), and that bullets containing values cite `value_ids`.
- Qualitative prose with no numbers isn't checked. `why_numbers_differ` allows general explanations (`prompts/summary_v2.md:25`).

## Frontend

- **Routing:** done by hand in `frontend/src/App.tsx` (path plus migration of old hash links).
- **Customer shell:** Landing, Intelligence, Compare, Stock, Markets, Portfolio, Terms, Chat, DesignSystem.
- **Admin shell:** shown only when `role === 'ADMIN'` (line 111). Overview, Review, Ingest, Coverage, Requests, Health, Users, GlossaryAdmin, UnknownTerms, TermsFeedback, TermsUsage.
- **Design:** `frontend/src/design/{tokens,theme,echartsTheme,graphStyle}.ts` and `ThemeToggle.tsx`. `test_raw_color_lint.py` checks that no raw colours are used.
- **State:** React `useState` and context only.
- **At a Glance cards** (`components/domain/AtAGlanceSection.tsx`): primary colour throughout. Success and warning appear only as the two colours of the FII/DII bar (lines 909-925). Nothing is coloured as good or bad.
- **Practice goals** (`components/portfolio/PracticeGoalsWidget.tsx`): "Met" is green, "In Progress" uses the primary colour, "Not Met" is neutral grey.
- **Goal thresholds:** hardcoded in `services/m4_portfolio/goals_service.py`: at least 3 sectors, at most 25% per stock (line 143), at least 10% cash (line 153), fees under 0.5% (line 199).

## Tests

- **Backend, about 308:**
  - `tests/api` has 104 (25 for M2, about 79 for the M1 pipeline, review, graph and coverage).
  - Unit tests: 82 for M4, 77 for M3, 20 for M2, about 25 for core, config, seed, eval and lint.
- **E2E, about 43:** auth roles 9, graph 9, compare 5, M3 terms and chat 9, portfolio 5, screenshots 2, theme 2, verification 2.
- **Frontend unit tests:** `npm test` (Vitest, jsdom): code input, password policy, returnTo, route guards and header menus (20).
- **Gaps:** no replay look-ahead tests, no auth tests for non-admin write routes, and no E2E tests for most admin pages.

## Seed and demo data

- `seed_all_20_companies.py`: the 20 registry companies (`data/registry/companies.yaml`), matched by ISIN.
- `seed_m4_demo.py`:
  - Creates 9 large-cap demo companies (RELIANCE, TCS, HDFCBANK and others). None of them are in the registry.
  - Writes synthetic `PriceBar` rows with `source="demo-seed"` from hardcoded base prices.
  - Also seeds the demo portfolio and debriefs.
- `ingest_price_history.py` brings in real bars with `source="yfinance"`.
- Compare leaves out `demo-seed` (`services/market/compare_service.py:644`). The M4 quote, order and analytics services don't filter by source.
- `pages/fixtures.ts` graph fixtures are used only with `?fixture=`.
- There's no demo-data banner in the UI.

## Secret-like strings (paths only)

- `backend/app/core/config.py` (ADMIN_TOKEN default)
- `infra/docker-compose.yml` (default database passwords)
- `.ssh/id_ed25519` (private key in the project folder; ignored by git, never committed)
- `.env` (ignored by git)

## Risks

- **Security:** unguarded write routes; portfolio takeover; Bearer value used directly as identity; admin token in the frontend bundle; CORS allows every origin with credentials; mock login.
- **Correctness:** replay can see future prices; synthetic prices can reach portfolios; in-memory summary cache; the rate-limit template is replayed to everyone for 10 minutes.
- **Duplication:** two glossary YAML files; `seed_all_20_companies` and its `_sync` twin; repeated hash-route handling in `App.tsx`; repeated PROGRESS entries.
- **Hygiene:** committed SQLite WAL and SHM files; `scratch/`; loose `frontend/*.mjs` debug scripts; a Celery worker that does nothing.

## Owner decisions (2026-11-26)

- Mock login stays for the demo UI. A minimal real JWT system is planned: users table, hashed passwords, access and refresh tokens, roles USER and ADMIN, ownership checks based on the verified user id.
- Demo-seed prices must not reach portfolios or replay. Only real historical prices are allowed.
- Moats, trajectory and risk-factor commentary is out of scope. That overview line is wrong.
