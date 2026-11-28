# RegIntel Finance: Run Notes

Verified on 2026-11-26 (Windows 11, Python 3.12.8 in `.venv`, Node 24.18, npm 11.16).

## Path used: local, no Docker

The Docker CLI is installed, but the Docker Desktop engine wasn't running. The `.env` file already points the app at SQLite (`data/regintel.db`), so the app runs locally:

- Backend: uvicorn on `127.0.0.1:8000`, using the `.venv` Python.
- Frontend: Vite dev server on `127.0.0.1:5173`. It proxies `/v1` to the backend.
- Redis and Neo4j aren't running. Redis is only used by the health check and Celery (which only has a ping task). The graph uses its in-memory fallback. `/v1/health` therefore reports `partial`, with `database: up, redis: down, neo4j: down`.

## Start (two PowerShell windows)

Backend (window 1):

```powershell
cd C:\Users\artha\Downloads\Capstone\backend
$env:BROKER_PROVIDER = "none"; $env:PYTHONPATH = "."
..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Frontend (window 2):

```powershell
cd C:\Users\artha\Downloads\Capstone\frontend
npx vite --host 127.0.0.1 --port 5173 --strictPort
```

- `--host 127.0.0.1` overrides `host: true` in `vite.config.ts`, which would otherwise listen on all network interfaces.
- `BROKER_PROVIDER=none` is only a safety measure. No code outside `config.py` reads the broker settings, and no broker login happens on startup.
- Since fix batch 1 (Fix 2), Angel One is used for price refreshes, but only when a refresh runs. Starting the API does not log in unless `PRICE_REFRESH_ENABLED=true`. Without the `BROKER_PROVIDER=none` override, the API reads `backend\.env`.

## Refresh end-of-day prices (Fix 2)

Angel One is the primary source; Yahoo Finance (unofficial) only fills gaps. The refresh is idempotent: running it twice adds nothing. Credentials are read from `backend\.env` (`ANGEL_CLIENT_CODE`, `ANGEL_PIN`, `ANGEL_TOTP_SECRET`, `ANGEL_API_KEY`, `BROKER_PROVIDER=angel`, `MARKET_DATA_FALLBACK=yfinance`).

Before a demo, run it once by hand. A full run takes about 4–5 minutes because Angel One rate-limits historical requests.

```powershell
cd C:\Users\artha\Downloads\Capstone\backend
..\.venv\Scripts\python.exe -m app.scripts.refresh_prices --dry-run        # list missing days, no network
..\.venv\Scripts\python.exe -m app.scripts.refresh_prices --symbols TCS    # a few symbols
..\.venv\Scripts\python.exe -m app.scripts.refresh_prices                  # all active instruments
```

There are two other ways to run it:
- **Admin page:** http://127.0.0.1:5173/admin/data-sources has a "Run refresh now" button. It needs the `ADMIN_TOKEN` value.
- **Automatic:** start the API with `$env:PRICE_REFRESH_ENABLED = "true"`. It catches up on startup and then runs after 16:45 IST on trading days. It only works while the API process is running.

**Confirm it ran:** `GET /v1/market/status` (`prices_as_of`, chip states) or the admin page's run table (`provider_run` rows).

**Holidays:** fill `data/calendar/nse_holidays.yaml` from the NSE circular. Until then, weekdays count as trading days.

## Check

```powershell
Invoke-WebRequest http://127.0.0.1:8000/v1/health -UseBasicParsing | Select-Object -Expand Content
```

| Check | Result on 2026-11-26 |
|---|---|
| `GET http://127.0.0.1:5173/` | 200 |
| `GET http://127.0.0.1:5173/v1/health` (through the proxy) | 200, status `partial` |
| `GET /v1/companies` | 200, 20 companies |
| `GET /v1/instruments?query=TCS&limit=5` | 200, 1 item |
| `GET /v1/glossary` | 200, 50 items (first page) |
| `GET /v1/portfolios` with header `X-Session-ID: user-customer-001` | 200 |

## Stop (keeps all data)

Press Ctrl+C in each window. Or stop whatever is listening on the two ports:

```powershell
Get-NetTCPConnection -State Listen -LocalPort 8000,5173 | ForEach-Object { Stop-Process -Id $_.OwningProcess }
```

All data stays in `data/regintel.db`.

## Using the app

- **URLs:**
  - Customer app: http://127.0.0.1:5173/
  - Admin pages: http://127.0.0.1:5173/admin/overview (also review, ingest, coverage, requests, health, users, glossary)
  - API docs: http://127.0.0.1:8000/docs
- **Mock login** (runs in the browser only; see `frontend/src/auth/authClient.ts`):
  - Customer: `user@regintel.com`
  - Admin: `admin@regintel.com` (use the admin login page)
  - Password rule: any password of 6 or more characters is accepted in mock mode.
- **Admin API:** requests need `ADMIN_MODE` enabled and a token equal to `ADMIN_TOKEN`, sent as `Authorization: Bearer …` or `X-Admin-Token`. The admin pages fill this in from a built-in default.

## Database state (no migration or seed was needed)

- Alembic version: `0019_m4_9_decision_snapshots` (head).
- Row counts:
  - companies 20, documents 20
  - facts 127 (all ACCEPTED)
  - review items 71 (all RESOLVED)
  - instruments 71
  - price bars 79,276
  - glossary terms 78
  - portfolios 20 (2 demo: 1 live, 1 replay)
- **Synthetic data:**
  - 152 `demo-seed` price bars (2026-11-02 to 2026-11-17, from `seed_m4_demo.py`), including SAEL, which has no real prices.
  - The demo portfolios and debriefs.
  - The filing PDFs made by `generate_official_filing_pdfs.py`, if they were used.
  - Real prices are the 79,124 `yfinance` bars.
- Leftover test portfolios are in the dev database. Owners include `test-owner-789` (9 portfolios), `test-orm-cascade`, `live_test_user` and `non-existent-session-1`, which suggests some tests wrote to `data/regintel.db`. There's also a leftover `_alembic_tmp_portfolio` table (0 rows).

## Known problems

1. Docker Desktop wasn't running, so the compose path (Path A) wasn't tested.
2. If you use compose, note that it publishes its ports on all interfaces, not only localhost.
3. The README seed command `psql -U postgres -d regintel` doesn't match the compose defaults (`regintel` / `regintel_db`).
4. The README says migrations are 0001 to 0010; there are 19.
5. `docs/DEMO.md` is an empty placeholder.
6. `.env` sets `REDIS_URL` and `NEO4J_URI` to the Docker hostnames `redis` and `neo4j`. Locally these can't be reached, so health is always `partial`.
7. Seeded demo portfolios belong to `demo-session-user-primary`. The mock customer (`user-customer-001`) can't see them; it has its own 2 portfolios.
8. Replay can't be started or moved forward from the UI or API. Only the seeded replay portfolio exists. See `docs/CODE_MAP.md`.
9. `vite.config.ts` uses `host: true`, so pass `--host 127.0.0.1` to keep the frontend on localhost.
10. `backend/app/core/config.py` contains hardcoded default values for secret-type settings (`ADMIN_TOKEN`, `ANGEL_API_KEY`).
