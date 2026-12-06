"""Reproduce the synthetic Sprint 2 evidence and export workflow."""

import argparse
import json
import os
from pathlib import Path
from secrets import token_urlsafe
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter, process_time
import tracemalloc
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.gothi.api import create_app
from backend.gothi.contracts import ImportMetadata
from backend.gothi.workflow import import_workflow


METADATA = {
    "synthetic_only": True,
    "scope": {"start": "2026-02-01", "end": "2026-02-04", "expected_units": ["DEMO-A", "DEMO-B"]},
    "mapping": {"unit": "unit", "day": "day", "beds": "beds", "occupied": "occupied"},
}
HEADERS = {"content-type": "text/csv", "x-gothi-import": json.dumps(METADATA)}
BODY = (
    b"unit,day,beds,occupied\nDEMO-A,2026-02-01,100,50\nDEMO-B,2026-02-01,10,10\n"
    b"DEMO-A,2026-02-02,100,100\nDEMO-B,2026-02-02,10,8\nDEMO-A,2026-02-03,100,80\n"
    b"DEMO-B,2026-02-03,10,8\nDEMO-A,2026-02-04,100,70\nDEMO-B,2026-02-04,10,7\n"
)
DIRTY = BODY.replace(b"DEMO-B,2026-02-04,10,7", b"DEMO-B,2026-02-04,10,11") + (
    b"DEMO-A,2026-02-02,100,99\nDEMO-C,2026-02-04,5,2\n"
)
GOLD_ISSUES = {(4, "duplicate_unit_day"), (10, "duplicate_unit_day"),
               (9, "occupied_exceeds_capacity"), (11, "unknown_unit")}


def check(response, code=200):
    if response.status_code != code:
        raise RuntimeError(f"Unexpected HTTP {response.status_code} for {response.request.url.path}")
    return response.json()


def sign_in(client, username, password):
    auth = check(client.post("/v1/session/login", json={"username": username, "password": password}))
    client.headers["X-Gothi-CSRF"] = auth["csrf"]


def evaluate(destination: Path | None, repetitions: int) -> dict:
    contract = ImportMetadata.model_validate_json(json.dumps(METADATA))
    samples: dict[str, list[float]] = {}

    def timed(name, fn):
        before = perf_counter()
        result = fn()
        samples.setdefault(name, []).append((perf_counter() - before) * 1000)
        return result

    credentials = {name: token_urlsafe(24) for name in ("demo-admin", "demo-reviewer")}
    env = {"GOTHI_BOOTSTRAP_ADMIN": "demo-admin", "GOTHI_BOOTSTRAP_PASSWORD": credentials["demo-admin"]}
    with TemporaryDirectory(prefix="gothi-sprint02-eval-") as root, patch.dict(os.environ, env):
        app = create_app(Path(root) / "evaluation.sqlite3")
        with TestClient(app) as analyst, TestClient(app) as reviewer:
            sign_in(analyst, "demo-admin", credentials["demo-admin"])
            account = check(analyst.post("/v1/governance/users", json={
                "username": "demo-reviewer", "password": credentials["demo-reviewer"], "role": "reviewer",
            }), 201)
            check(analyst.put(f"/v1/copilot/facilities/{account['id']}", json={"facilities":["DEMO-A","DEMO-B","DEMO-C"]}))
            sign_in(reviewer, "demo-reviewer", credentials["demo-reviewer"])
            preview = check(analyst.post("/v1/imports/preview", content=DIRTY, headers=HEADERS))
            observed = {(item["line"], item["code"]) for item in preview["issues"]}
            assert observed == GOLD_ISSUES
            assert preview["quality"]["quarantined_rows"] == 4
            cpu = process_time()

            for _ in range(repetitions):
                workflow = timed("parse_validate_ms", lambda: import_workflow(BODY, "csv", contract))
                metrics = timed("analytics_only_ms", workflow.analyze)
                assert metrics.period.bed_days == 440 and metrics.period.occupied_bed_days == 333
                assert metrics.period.occupancy_pct == 75.68 and metrics.completeness_pct == 100
                run = timed("import_validate_compute_persist_ms", lambda: check(analyst.post(
                    "/v1/runs/import", headers=HEADERS, content=BODY,
                ), 201))
                draft = timed("draft_snapshot_ms", lambda: check(analyst.post(
                    "/v1/reports", json={"run_id": run["id"]},
                ), 201))
                path = f"/v1/reports/{draft['report_id']}/1"
                check(analyst.post(f"{path}/submit"))
                rejected = analyst.post(f"{path}/review/approve", json={})
                assert rejected.status_code == 403 and rejected.json()["error"]["code"] == "self_review"
                approved = timed("approval_ms", lambda: check(reviewer.post(f"{path}/review/approve", json={})))
                assert approved["status"] == "APPROVED"
                report = check(reviewer.get(path))
                assert report["snapshot"]["run"]["id"] == run["id"]
                assert report["snapshot"]["period"]["source_lines"] == list(range(2, 10))
                assert report["snapshot"]["definitions"][0]["version"] == "1.0.0"
                outputs = {}
                for suffix, magic in (("pdf", b"%PDF"), ("xlsx", b"PK")):
                    output = timed(f"{suffix}_export_ms", lambda: reviewer.get(f"{path}/export/{suffix}"))
                    assert output.status_code == 200 and output.content.startswith(magic)
                    outputs[suffix] = output.content
            cpu_ms = (process_time() - cpu) * 1000
            tracemalloc.start()
            import_workflow(BODY, "csv", contract).analyze()
            _, memory_peak = tracemalloc.get_traced_memory()
            tracemalloc.stop()
        if destination:
            destination.mkdir(parents=True, exist_ok=True)
            for suffix, data in outputs.items():
                (destination / f"gothi-synthetic-approved.{suffix}").write_bytes(data)
    return {
        "repetitions": repetitions, "median_ms": {key: round(median(values), 2) for key, values in samples.items()},
        "cpu_ms_all_repetitions": round(cpu_ms, 2), "traced_python_parse_compute_peak_bytes": memory_peak,
        "quality_tp": len(observed & GOLD_ISSUES), "quality_fp": len(observed - GOLD_ISSUES),
        "quality_fn": len(GOLD_ISSUES - observed), "weighted_occupancy_pct": 75.68,
        "completeness_pct": 100, "traceable_source_rows": 8,
        "approval": "separate reviewer approved after the self-approval denial",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--repetitions", type=int, choices=range(1, 21), default=5)
    parser.add_argument("--exports-to", type=Path)
    options = parser.parse_args()
    print(json.dumps(evaluate(options.exports_to, options.repetitions), indent=2))
