"""Reproducible synthetic scale & concurrency benchmark (10, 25, 50, 100 facilities × 90 days).

Measures CPU-first deterministic analytics, memory allocations, bounded concurrent SQLite reads,
and executive export rendering times. Results are synthetic local measurements only — not production SLAs.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import date, timedelta
import json
import os
from pathlib import Path
import platform
from random import Random
import sqlite3
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter
import tracemalloc

from fastapi.testclient import TestClient

from backend.gothi.agent_provider import DeterministicProvider
from backend.gothi.api import create_app
from backend.gothi.contracts import RowEvidence
from backend.gothi.core import compute_metrics
from backend.gothi.kpis import Policy
from backend.gothi.performance import build_performance
from backend.gothi.studio_contract import StudioFinding, StudioSnapshot, StudioSpec, StudioTable
from backend.gothi.studio_render import render
from scripts.evaluate_sprint02 import check, sign_in
from scripts.rehearse_ui import prepare

ROOT = Path(__file__).resolve().parents[1]


def p95(values: list[float]) -> float:
    ordered = sorted(values)
    idx = min(len(ordered) - 1, max(0, int(round(0.95 * (len(ordered) - 1)))))
    return ordered[idx]


@dataclass(frozen=True)
class SyntheticRow:
    line: int
    unit: str
    day: date
    beds: int
    occupied: int


def synthesize(facility_count: int, day_count: int = 90) -> tuple[list[str], list[date], list[SyntheticRow]]:
    rng = Random(2026 + facility_count)
    start = date(2026, 1, 1)
    days = [start + timedelta(days=i) for i in range(day_count)]
    units = [f"SYN-{i:03d}" for i in range(1, facility_count + 1)]
    rows: list[SyntheticRow] = []
    line = 2
    for d in days:
        for u in units:
            beds = 50 + (hash(u) % 150)
            occ = rng.randint(int(beds * 0.4), beds)
            rows.append(SyntheticRow(line=line, unit=u, day=d, beds=beds, occupied=occ))
            line += 1
    return units, days, rows


def bench_analytics(facility_count: int, day_count: int = 90, iterations: int = 5) -> dict:
    units, days, rows = synthesize(facility_count, day_count)
    policy = Policy(occupancy_threshold=85.0)
    times_ms: list[float] = []
    peak_kib = 0.0

    for idx in range(iterations):
        if idx == 0:
            tracemalloc.start()
        t0 = perf_counter()
        by_unit: dict[str, list[RowEvidence]] = {u: [] for u in units}
        for r in rows:
            by_unit[r.unit].append(r)
        profile = [
            {
                "id": u,
                "metrics": compute_metrics(by_unit[u], expected=day_count, end=days[-1]),
                "source_lines": [r.line for r in by_unit[u]],
            }
            for u in units
        ]
        total = compute_metrics(rows, expected=facility_count * day_count, end=days[-1])
        perf = build_performance(
            units=units,
            days=days,
            visible=rows,
            profile=profile,
            gaps=[],
            issues=[],
            issues_available=True,
            previous=None,
            policy=policy,
        )
        elapsed_ms = (perf_counter() - t0) * 1000
        times_ms.append(elapsed_ms)
        if idx == 0:
            _, peak = tracemalloc.get_traced_memory()
            peak_kib = round(peak / 1024, 1)
            tracemalloc.stop()
        assert total.valid_unit_days == facility_count * day_count
        assert len(perf["scorecards"]) == facility_count

    return {
        "facilities": facility_count,
        "days": day_count,
        "rows": len(rows),
        "median_ms": round(median(times_ms), 2),
        "p95_ms": round(p95(times_ms), 2),
        "peak_traced_kib": peak_kib,
    }


def bench_api_and_exports() -> dict:
    from secrets import token_urlsafe

    accounts = {role: token_urlsafe(24) for role in ("author", "reviewer", "executive")}
    with TemporaryDirectory(prefix="gothi-bench-") as tmp:
        root = Path(tmp) / "exercise"
        prepare(root, accounts)
        app = create_app(root / "demo.sqlite3", provider=DeterministicProvider())
        with TestClient(app) as client:
            sign_in(client, "demo-author", accounts["author"])
            report = check(client.get("/v1/reports?status=APPROVED"))[0]
            params = {"report_id": report["report_id"], "version": report["version"]}

            # Sequential warm API projection latency (20 calls)
            seq_ms = []
            for _ in range(20):
                t0 = perf_counter()
                check(client.get("/v1/command/view", params=params))
                seq_ms.append((perf_counter() - t0) * 1000)

            # Concurrent read stress (8 parallel threads × 3 requests each = 24 requests)
            def worker(_):
                local_ms = []
                errors = 0
                with TestClient(app) as c:
                    sign_in(c, "demo-executive", accounts["executive"])
                    for _ in range(3):
                        t0 = perf_counter()
                        r = c.get("/v1/command/view", params=params)
                        local_ms.append((perf_counter() - t0) * 1000)
                        if r.status_code != 200:
                            errors += 1
                return local_ms, errors

            with ThreadPoolExecutor(max_workers=8) as pool:
                outcomes = list(pool.map(worker, range(8)))
            conc_ms = [ms for chunk, _ in outcomes for ms in chunk]
            conc_errors = sum(err for _, err in outcomes)

            # Export render timings across all 5 formats in AR & EN
            spec_base = {
                "report_id": report["report_id"],
                "version": report["version"],
                "template": "custom",
                "sections": ["performance", "geography", "facilities", "trend", "quality", "approvals", "evidence", "dictionary", "comparison", "source"],
            }
            export_timings = []
            for lang in ("ar", "en"):
                snap_json = check(client.post("/v1/studio/preview", json={**spec_base, "language": lang}))
                for fmt in ("xlsx", "pdf", "pptx", "svg", "png"):
                    snap = StudioSnapshot.model_validate({**snap_json, "spec": {**snap_json["spec"], "format": fmt}})
                    t0 = perf_counter()
                    blob = render(snap)
                    elapsed_ms = (perf_counter() - t0) * 1000
                    export_timings.append({
                        "language": lang,
                        "format": fmt,
                        "render_ms": round(elapsed_ms, 2),
                        "bytes": len(blob),
                    })

            return {
                "api_command_view_sequential_20": {
                    "median_ms": round(median(seq_ms), 2),
                    "p95_ms": round(p95(seq_ms), 2),
                },
                "api_command_view_concurrent_8x3": {
                    "requests": len(conc_ms),
                    "errors": conc_errors,
                    "median_ms": round(median(conc_ms), 2),
                    "p95_ms": round(p95(conc_ms), 2),
                },
                "export_render_timings": export_timings,
            }


def main() -> None:
    results = {
        "environment": {
            "os": platform.platform(),
            "processor": platform.processor(),
            "cpu_count": os.cpu_count(),
            "python": platform.python_version(),
            "sqlite": sqlite3.sqlite_version,
        },
        "analytics_scale_scenarios": [bench_analytics(n) for n in (10, 25, 50, 100)],
        "api_and_exports": bench_api_and_exports(),
    }
    out_path = ROOT / "docs/demo/ACCEPTANCE/performance_benchmark.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
