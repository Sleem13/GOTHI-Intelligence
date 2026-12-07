# GOTHI Intelligence — PostgreSQL Serving Persistence Guide (Phase 5.1)

**Scope Notice:** Strictly synthetic demonstration & staging mode (`data_classification: "synthetic_demonstration"`). Never point this PoV at real hospital or patient-adjacent databases without formal institutional security sign-off (IdP/SSO, external WORM/SIEM audit sink, TLS 1.3, KMS encryption, and ratified governance).

---

## 1. Architecture Overview

Phase 5.1 introduces a **single-architecture** dual-backend persistence layer without duplicating domain repositories or breaking SQLite development mode:

- **[`backend/gothi/db_adapter.py`](../../backend/gothi/db_adapter.py):** Dialect-aware DB-API adapter (`PgConnection`) translating parameterized `?` placeholders outside SQL literals to `psycopg` `%s`, plus injection-safe JSON/JSONB predicate helpers (`run_visible_sql`, `report_visible_sql`, `json_extract_text`, `json_array_each_sql`, `json_param_each_sql`) and unified `storage_error_types()`.
- **[`backend/gothi/postgres_store.py`](../../backend/gothi/postgres_store.py):** `PostgresRuns` (inheriting the exact `SqliteRuns` interface) backed by `psycopg_pool.ConnectionPool`, MVCC transactions (`SET TRANSACTION READ ONLY` for reads, read-write without global DB write locks for concurrent `governance_audit` inserts), advisory-locked versioned migrations (`v1`→`v4`), explicit staging rollback (`rollback_migration(target_version)`), and PostgreSQL `BEFORE UPDATE OR DELETE OR TRUNCATE` append-only audit triggers.
- **[`backend/gothi/storage.py`](../../backend/gothi/storage.py):** `create_store(db_path=None)` factory preserves `SqliteRuns` whenever `db_path` is passed or `GOTHI_DB_BACKEND` is unset/`sqlite`, and activates `PostgresRuns.from_env()` when `GOTHI_DB_BACKEND=postgresql` (or `GOTHI_DATABASE_URL` is configured).

---

## 2. Environment Variable Configuration

See [`.env.postgres.example`](../../.env.postgres.example). No credentials are hardcoded in source code.

| Variable | Default | Description |
| --- | --- | --- |
| `GOTHI_DB_BACKEND` | `sqlite` | `sqlite` (default local mode) or `postgresql` |
| `GOTHI_DATABASE_URL` | *(unset)* | PostgreSQL connection DSN (required when `GOTHI_DB_BACKEND=postgresql`) |
| `GOTHI_PG_SCHEMA` | `public` | Target PostgreSQL schema (`^[A-Za-z_][A-Za-z0-9_]{0,62}$`) |
| `GOTHI_PG_POOL_MIN` | `2` | Minimum pooled connections (`1..64`) |
| `GOTHI_PG_POOL_MAX` | `16` | Maximum pooled connections (`pool_min..64`) |
| `GOTHI_PG_POOL_TIMEOUT` | `10` | Pool checkout timeout in seconds (`1..120`) |
| `GOTHI_PG_STATEMENT_TIMEOUT_MS` | `30000` | Per-statement timeout in ms (`1000..300000`) |
| `GOTHI_PG_LOCK_TIMEOUT_MS` | `5000` | Per-lock timeout in ms (`500..60000`) |

---

## 3. Reproducible Local Disposable PostgreSQL Setup

Install optional PostgreSQL drivers:
```bash
python -m pip install -r requirements-dev.txt -r requirements-postgres.txt
```

Start a loopback-only disposable PostgreSQL 16 instance via Docker Compose:
```bash
export GOTHI_PG_PASSWORD="use-a-strong-local-synthetic-password"
docker compose -f docker-compose.postgres.yml up -d
```

Run the API against PostgreSQL:
```bash
export GOTHI_DB_BACKEND=postgresql
export GOTHI_DATABASE_URL="postgresql://gothi_dev:${GOTHI_PG_PASSWORD}@127.0.0.1:5432/gothi_synthetic"
export GOTHI_BOOTSTRAP_ADMIN=gothi-admin
export GOTHI_BOOTSTRAP_PASSWORD="use-at-least-14-chars-local-password"
uvicorn backend.gothi.api:app --host 127.0.0.1 --port 8000
```

Verify readiness (`GET /ready`, header `X-Gothi-Storage-Backend: postgresql`):
```json
{"status": "ready", "mode": "synthetic_only", "schema": 4}
```

---

## 4. Migrations, Rollback & Synthetic SQLite Transfer

- **Forward Migration:** Executed automatically on FastAPI lifespan startup via `PostgresRuns.migrate()` under `pg_advisory_xact_lock`, recording versions `1..4` in `schema_migrations`.
- **Rollback Procedure (Disposable / Staging Only):**
  ```python
  from backend.gothi.postgres_store import PostgresRuns
  store = PostgresRuns.from_env()
  store.rollback_migration(target_version=2)  # drops v4 and v3 objects transactionally
  store.close()
  ```
- **Synthetic SQLite v4 → PostgreSQL Serving Migration:**
  ```bash
  python -m scripts.migrate_sqlite_to_postgres_serving path/to/synthetic.sqlite3 \
    --dsn "$GOTHI_DATABASE_URL" --schema public --synthetic-only
  ```
  This verifies SQLite schema v4, `synthetic_only: true`, approval seals, exact row counts, refuses to overwrite a populated schema, and synchronizes PostgreSQL `IDENTITY` sequences (`governance_audit`, `review_decisions`) via `setval()`.

---

## 5. Verification & Concurrency Benchmark Commands

- **Unit + Live PostgreSQL Integration Tests:**
  ```bash
  GOTHI_TEST_POSTGRES_URL="$GOTHI_DATABASE_URL" python -m pytest -q tests/test_postgres_serving.py
  ```
- **SQLite vs PostgreSQL Synthetic Concurrency Benchmark:**
  ```bash
  python -m scripts.benchmark_postgres_vs_sqlite \
    --postgres-dsn "$GOTHI_DATABASE_URL" \
    --output docs/demo/ACCEPTANCE/postgres_vs_sqlite_benchmark.json
  ```
- **GitHub Actions CI:** `.github/workflows/ci.yml` (`postgres-migration` job on `ubuntu-24.04`) spins up an isolated ephemeral PostgreSQL server via `initdb`/`pg_ctl`, runs `scripts/verify_postgres_migration.py`, executes `pytest -q tests/test_postgres_serving.py`, and runs `scripts/benchmark_postgres_vs_sqlite.py`.

---

## 6. Lifecycle Hardening & CI Run #38 Remediation

- **Confirmed Root Cause (CI Run #38, commit `a432994`):**
  1. Concurrent test/benchmark workers previously opened nested `with TestClient(app)` contexts on the same FastAPI `app`, causing the first finished worker to run `lifespan` shutdown and close the shared `ConnectionPool` (`psycopg_pool.PoolClosed`) while sibling threads were still active.
  2. `PostgresRuns._ensure_pool()` and `close()` lacked a `threading.Lock`, allowing concurrent initialization races and GC-time `ConnectionPool.__del__` warnings (`RuntimeError: cannot join current thread`).
  3. `api.py` `lifespan` did not close the store if `studio_api.initialize()` or `identity.initialize()` failed after `runs.migrate()`.
- **Implemented Fix:** Added double-checked `threading.Lock` synchronization, idempotent `open()`/`close()`, and `pool_stats()` in `PostgresRuns`; moved `try ... finally: runs.close()` in `api.py` to cover the entire startup sequence; refactored concurrent integration tests and `scripts/benchmark_postgres_vs_sqlite.py` to run a single local loopback `uvicorn` ASGI lifespan with independent `_LoopbackClient` workers; and added `!.env.postgres.example` to `.gitignore` so the placeholder environment template is safely tracked.
- **Current Verification Status:** Local unit & lifecycle regression tests pass (`8 passed, 1 skipped` in `test_postgres_serving.py` + `test_operational_integrity.py`) and local SQLite single-lifespan baseline is recorded in `docs/demo/ACCEPTANCE/postgres_vs_sqlite_benchmark.json` (`30.33 ms` seq p50 / `34.71 ms` p95; `292.06 ms` conc p50 / `1,816.75 ms` p95 / `2,628.68 ms` p99 at 8T×4=32, `32/32` audits complete). Live PostgreSQL integration & side-by-side benchmark remain **NOT VERIFIED locally** (no local PostgreSQL/Docker daemon) and are verified by the GitHub Actions `postgres-migration` job on `feature/postgresql-serving-adapter`.
