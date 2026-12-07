"""Reproducible SQLite vs PostgreSQL synthetic concurrency & performance benchmark.

Runs identical synthetic datasets and workloads against SQLite (default) and,
when --postgres-dsn (or GOTHI_TEST_POSTGRES_URL) is supplied, against a disposable
PostgreSQL schema. Measures p50/p95/p99 latency, throughput, concurrent failures,
audit event completeness, peak tracked Python memory, and Studio report export times.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import platform
import statistics
import time
import tracemalloc
from pathlib import Path
from secrets import token_urlsafe
from tempfile import TemporaryDirectory
from uuid import uuid4

from fastapi.testclient import TestClient

from backend.gothi.api import create_app
from backend.gothi.studio_contract import StudioSpec, capture
from backend.gothi.studio_render import render
from scripts.evaluate_sprint02 import BODY, HEADERS, check, sign_in


def _percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = min(len(ordered) - 1, max(0, int(round((pct / 100.0) * (len(ordered) - 1)))))
    return round(ordered[idx], 2)


def _benchmark_backend(
    name: str,
    *,
    db_path: Path | None,
    postgres_dsn: str | None = None,
    postgres_schema: str | None = None,
    seq_calls: int = 20,
    threads: int = 8,
    per_thread: int = 4,
) -> dict:
    old_env = {
        k: os.environ.get(k)
        for k in (
            "GOTHI_DB_BACKEND",
            "GOTHI_DATABASE_URL",
            "GOTHI_PG_SCHEMA",
            "GOTHI_BOOTSTRAP_ADMIN",
            "GOTHI_BOOTSTRAP_PASSWORD",
        )
    }
    admin_pw = token_urlsafe(24)
    reviewer_pw = token_urlsafe(24)
    try:
        os.environ["GOTHI_BOOTSTRAP_ADMIN"] = f"bench-{name}"
        os.environ["GOTHI_BOOTSTRAP_PASSWORD"] = admin_pw
        if postgres_dsn:
            os.environ["GOTHI_DB_BACKEND"] = "postgresql"
            os.environ["GOTHI_DATABASE_URL"] = postgres_dsn
            os.environ["GOTHI_PG_SCHEMA"] = postgres_schema or "public"
        else:
            os.environ.pop("GOTHI_DB_BACKEND", None)
            os.environ.pop("GOTHI_DATABASE_URL", None)
            os.environ.pop("GOTHI_PG_SCHEMA", None)

        app = create_app(db_path=db_path)
        with TestClient(app) as admin, TestClient(app) as reviewer:
            sign_in(admin, f"bench-{name}", admin_pw)
            run = check(admin.post("/v1/runs/import", headers=HEADERS, content=BODY), 201)
            draft = check(admin.post("/v1/reports", json={"run_id": run["id"]}), 201)
            rep_id = draft["report_id"]
            report_path = f"/v1/reports/{rep_id}/1"
            check(admin.post(report_path + "/submit"))
            rev = check(
                admin.post(
                    "/v1/governance/users",
                    json={"username": f"rev-{name}", "role": "reviewer", "password": reviewer_pw},
                ),
                201,
            )
            check(admin.put(f"/v1/copilot/facilities/{rev['id']}", json={"facilities": ["DEMO-A", "DEMO-B"]}))
            sign_in(reviewer, f"rev-{name}", reviewer_pw)
            check(reviewer.post(report_path + "/review/approve", json={}))

            # Sequential /v1/command/view latency
            seq_ms: list[float] = []
            seq_errors = 0
            tracemalloc.start()
            t_seq0 = time.perf_counter()
            for _ in range(seq_calls):
                t0 = time.perf_counter()
                resp = admin.get(f"/v1/command/view?report_id={rep_id}&version=1")
                seq_ms.append((time.perf_counter() - t0) * 1000.0)
                if resp.status_code != 200:
                    seq_errors += 1
            seq_total_s = time.perf_counter() - t_seq0
            _, seq_peak = tracemalloc.get_traced_memory()
            tracemalloc.stop()

            # Concurrent /v1/command/view latency & audit completeness
            with app.state.run_store.transaction() as db:
                audit_before = db.execute(
                    "SELECT COUNT(*) FROM governance_audit WHERE action='command.view'"
                ).fetchone()[0]

            cookies = dict(admin.cookies)
            total_conc = threads * per_thread

            def _worker(_: int) -> tuple[float, int]:
                t0 = time.perf_counter()
                with TestClient(app, cookies=cookies) as c:
                    r = c.get(f"/v1/command/view?report_id={rep_id}&version=1")
                    return (time.perf_counter() - t0) * 1000.0, r.status_code

            tracemalloc.start()
            t_conc0 = time.perf_counter()
            with concurrent.futures.ThreadPoolExecutor(max_workers=threads) as pool:
                conc_results = list(pool.map(_worker, range(total_conc)))
            conc_total_s = time.perf_counter() - t_conc0
            _, conc_peak = tracemalloc.get_traced_memory()
            tracemalloc.stop()

            conc_ms = [item[0] for item in conc_results]
            conc_errors = sum(1 for _, code in conc_results if code != 200)

            with app.state.run_store.transaction() as db:
                audit_after = db.execute(
                    "SELECT COUNT(*) FROM governance_audit WHERE action='command.view'"
                ).fetchone()[0]
                user_id = db.execute("SELECT id FROM users WHERE username=?", (f"bench-{name}",)).fetchone()[0]
                snaps = {
                    fmt: capture(db, user_id, StudioSpec(report_id=rep_id, version=1, format=fmt, language="ar"), "2026-12-07T00:00:00+00:00")
                    for fmt in ("xlsx", "pdf", "pptx")
                }

            # Report export timings
            exports_ms: dict[str, float] = {}
            for fmt, snap in snaps.items():
                t0 = time.perf_counter()
                render(snap)
                exports_ms[fmt] = round((time.perf_counter() - t0) * 1000.0, 2)

            recorded_audits = audit_after - audit_before
            return {
                "backend": name,
                "sequential": {
                    "calls": seq_calls,
                    "errors": seq_errors,
                    "median_ms": round(statistics.median(seq_ms), 2),
                    "p95_ms": _percentile(seq_ms, 95),
                    "p99_ms": _percentile(seq_ms, 99),
                    "throughput_rps": round(seq_calls / max(seq_total_s, 1e-6), 2),
                    "peak_traced_kib": round(seq_peak / 1024.0, 1),
                },
                "concurrent": {
                    "threads": threads,
                    "total_calls": total_conc,
                    "errors": conc_errors,
                    "median_ms": round(statistics.median(conc_ms), 2),
                    "p95_ms": _percentile(conc_ms, 95),
                    "p99_ms": _percentile(conc_ms, 99),
                    "throughput_rps": round(total_conc / max(conc_total_s, 1e-6), 2),
                    "peak_traced_kib": round(conc_peak / 1024.0, 1),
                    "expected_audit_events": total_conc - conc_errors,
                    "recorded_audit_events": recorded_audits,
                    "audit_complete": recorded_audits == (total_conc - conc_errors),
                },
                "export_render_ms_ar": exports_ms,
            }
    finally:
        for k, v in old_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--postgres-dsn", default=os.environ.get("GOTHI_TEST_POSTGRES_URL", "").strip())
    parser.add_argument("--threads", type=int, default=8)
    parser.add_argument("--per-thread", type=int, default=4)
    parser.add_argument("--seq-calls", type=int, default=20)
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()

    results: dict[str, object] = {
        "environment": {
            "os": platform.platform(),
            "python": platform.python_version(),
            "cpu_count": os.cpu_count(),
        },
        "data_classification": "synthetic_demonstration",
        "benchmarks": {},
    }

    with TemporaryDirectory() as folder:
        sqlite_res = _benchmark_backend(
            "sqlite",
            db_path=Path(folder) / "bench.sqlite3",
            seq_calls=args.seq_calls,
            threads=args.threads,
            per_thread=args.per_thread,
        )
        results["benchmarks"]["sqlite"] = sqlite_res

    if args.postgres_dsn:
        import psycopg

        schema = f"gothi_bench_{uuid4().hex[:10]}"
        try:
            pg_res = _benchmark_backend(
                "postgresql",
                db_path=None,
                postgres_dsn=args.postgres_dsn,
                postgres_schema=schema,
                seq_calls=args.seq_calls,
                threads=args.threads,
                per_thread=args.per_thread,
            )
            results["benchmarks"]["postgresql"] = pg_res
        finally:
            with psycopg.connect(args.postgres_dsn, autocommit=True) as conn:
                conn.execute(f"DROP SCHEMA IF EXISTS {schema} CASCADE")
    else:
        results["benchmarks"]["postgresql"] = {
            "status": "NOT VERIFIED",
            "reason": "No local PostgreSQL server DSN supplied (--postgres-dsn or GOTHI_TEST_POSTGRES_URL).",
        }

    text = json.dumps(results, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
