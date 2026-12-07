"""Reproducible SQLite vs PostgreSQL synthetic concurrency & performance benchmark.

Runs identical synthetic datasets and workloads against SQLite (default) and,
when --postgres-dsn (or GOTHI_TEST_POSTGRES_URL) is supplied, against a disposable
PostgreSQL schema. Uses a single real local loopback ASGI server lifespan per
backend with independent HTTP clients across worker threads so SQLite and
PostgreSQL are compared under equivalent application lifecycle conditions.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import http.cookiejar
import json
import os
import platform
import socket
import statistics
import threading
import time
import tracemalloc
import urllib.error
import urllib.request
from collections.abc import Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from secrets import token_urlsafe
from tempfile import TemporaryDirectory
from uuid import uuid4

import uvicorn

from backend.gothi.api import create_app
from backend.gothi.studio_contract import StudioSpec, capture
from backend.gothi.studio_render import render
from scripts.evaluate_sprint02 import BODY, HEADERS, check, sign_in


class _CaseInsensitiveHeaders(Mapping[str, str]):
    """Case-insensitive HTTP response headers preserving RFC 9110 semantics."""

    def __init__(self, items):
        self._store: dict[str, str] = {k.lower(): v for k, v in items}

    def __getitem__(self, key: str) -> str:
        return self._store[key.lower()]

    def __iter__(self):
        return iter(self._store)

    def __len__(self) -> int:
        return len(self._store)


@dataclass
class _HttpResp:
    status_code: int
    headers: _CaseInsensitiveHeaders
    body: bytes

    def json(self):
        return json.loads(self.body.decode("utf-8"))

    @property
    def text(self) -> str:
        return self.body.decode("utf-8", errors="replace")


class _LoopbackClient:
    """Dependency-free loopback HTTP client bypassing proxy env vars."""

    def __init__(self, base_url: str, *, cookies: dict[str, str] | None = None, timeout: float = 30.0):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.headers: dict[str, str] = {}
        self._jar = http.cookiejar.CookieJar()
        self._opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({}),
            urllib.request.HTTPCookieProcessor(self._jar),
        )
        self._extra_cookies = dict(cookies or {})

    @property
    def cookies(self) -> dict[str, str]:
        out = dict(self._extra_cookies)
        for c in self._jar:
            out[c.name] = c.value
        return out

    def _request(self, method: str, path: str, *, json_body=None, content: bytes | None = None, headers=None) -> _HttpResp:
        hdrs = dict(self.headers)
        if headers:
            hdrs.update(headers)
        if self._extra_cookies and "Cookie" not in hdrs:
            hdrs["Cookie"] = "; ".join(f"{k}={v}" for k, v in self._extra_cookies.items())
        data = content
        if json_body is not None:
            data = json.dumps(json_body).encode("utf-8")
            hdrs.setdefault("Content-Type", "application/json")
        req = urllib.request.Request(self.base_url + path, data=data, headers=hdrs, method=method)
        try:
            with self._opener.open(req, timeout=self.timeout) as resp:
                return _HttpResp(resp.status, _CaseInsensitiveHeaders(resp.headers.items()), resp.read())
        except urllib.error.HTTPError as err:
            return _HttpResp(err.code, _CaseInsensitiveHeaders(err.headers.items()), err.read())

    def get(self, path: str, **kw) -> _HttpResp:
        return self._request("GET", path, **kw)

    def post(self, path: str, *, json=None, content=None, headers=None) -> _HttpResp:
        return self._request("POST", path, json_body=json, content=content, headers=headers)

    def put(self, path: str, *, json=None, content=None, headers=None) -> _HttpResp:
        return self._request("PUT", path, json_body=json, content=content, headers=headers)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False


def _percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = min(len(ordered) - 1, max(0, int(round((pct / 100.0) * (len(ordered) - 1)))))
    return round(ordered[idx], 2)


@contextmanager
def _serve_app(app):
    """Run one FastAPI app lifespan on a loopback ephemeral port."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]

    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
    server = uvicorn.Server(config)
    server.install_signal_handlers = lambda: None  # type: ignore[method-assign]
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 15.0
    while not server.started:
        if not thread.is_alive():
            raise RuntimeError("Local ASGI benchmark server exited before startup.")
        if time.monotonic() > deadline:
            server.should_exit = True
            raise TimeoutError("Timed out waiting for local ASGI benchmark server startup.")
        time.sleep(0.02)
    try:
        yield f"http://127.0.0.1:{port}"
    finally:
        server.should_exit = True
        thread.join(timeout=15.0)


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
        with _serve_app(app) as base_url:
            with (
                _LoopbackClient(base_url, timeout=30.0) as admin,
                _LoopbackClient(base_url, timeout=30.0) as reviewer,
            ):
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
                    with _LoopbackClient(base_url, cookies=cookies, timeout=30.0) as c:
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
                pool_stats = (
                    app.state.run_store.pool_stats()
                    if hasattr(app.state.run_store, "pool_stats")
                    else {}
                )

                with app.state.run_store.transaction() as db:
                    audit_after = db.execute(
                        "SELECT COUNT(*) FROM governance_audit WHERE action='command.view'"
                    ).fetchone()[0]
                    user_id = db.execute("SELECT id FROM users WHERE username=?", (f"bench-{name}",)).fetchone()[0]
                    snaps = {
                        fmt: capture(
                            db,
                            user_id,
                            StudioSpec(report_id=rep_id, version=1, format=fmt, language="ar"),
                            "2026-12-07T00:00:00+00:00",
                        )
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
                    "lifecycle": "single_loopback_uvicorn_asgi_server",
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
                    "pool_stats": pool_stats,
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
