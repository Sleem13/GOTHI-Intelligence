"""Benchmark the integrated, authenticated local executive walkthrough."""

import argparse
import json
import os
import platform
import sqlite3
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from pathlib import Path
from secrets import token_urlsafe
from tempfile import TemporaryDirectory
from time import perf_counter, process_time
from unittest.mock import patch

from fastapi.testclient import TestClient
from openpyxl import Workbook, load_workbook

from backend.gothi.agent_provider import DeterministicProvider
from backend.gothi.api import create_app
from backend.gothi.workflow import import_workflow
from backend.gothi.contracts import ImportMetadata
from scripts.benchmark_copilot import FailingProvider, measure, summarize, working_set_bytes
from scripts.evaluate_sprint02 import check, sign_in
from scripts.executive_demo import snapshot
from scripts.pov_fixtures import COLUMNS, exercise


def xlsx_bytes(item) -> bytes:
    book = Workbook()
    sheet = book.active
    sheet.append(COLUMNS)
    for row in item.records(corrected=True):
        sheet.append(row)
    buffer = BytesIO()
    book.save(buffer)
    book.close()
    return buffer.getvalue()


def assert_metrics(value: dict, expected: tuple) -> None:
    period = value["period"]
    actual = (period["bed_days"], period["occupied_bed_days"], period["occupancy_pct"], value["completeness_pct"])
    assert actual == expected, actual


def evaluate(repetitions: int) -> dict:
    fixture = exercise("A")
    gold = fixture.gold()
    workbook_data = xlsx_bytes(fixture)
    raw, corrected = fixture.csv_bytes(), fixture.csv_bytes(corrected=True)
    metadata = json.dumps(fixture.metadata)
    contract = ImportMetadata.model_validate_json(metadata)
    timings = defaultdict(list)
    failures = Counter()
    cpu_start = process_time()

    def sample(key, operation):
        started = perf_counter()
        value = operation()
        timings[key].append((perf_counter() - started) * 1000)
        return value

    names = {name: token_urlsafe(28) for name in ("demo-admin", "demo-reviewer", "demo-executive")}
    env = {"GOTHI_BOOTSTRAP_ADMIN": "demo-admin", "GOTHI_BOOTSTRAP_PASSWORD": names["demo-admin"]}
    with TemporaryDirectory(prefix="gothi-s04-perf-") as folder, patch.dict(os.environ, env):
        root = Path(folder)
        database = root / "local.sqlite3"
        app = create_app(database, provider=DeterministicProvider())
        csv_headers = {"content-type": "text/csv", "x-gothi-import": metadata}
        xlsx_headers = {"content-type": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        "x-gothi-import": metadata}
        with TestClient(app) as author, TestClient(app) as reviewer, TestClient(app) as executive:
            assert author.get("/health").json()["mode"] == "synthetic_only"
            assert author.get("/v1/runs").status_code == 401
            sign_in(author, "demo-admin", names["demo-admin"])
            for client, role in ((reviewer, "reviewer"), (executive, "executive")):
                username = "demo-" + role
                account = check(author.post("/v1/governance/users", json={
                    "username": username, "password": names[username], "role": role,
                }), 201)
                check(author.put(f"/v1/copilot/facilities/{account['id']}", json={"facilities":["DEMO-A","DEMO-B","DEMO-C"]}))
                sign_in(client, username, names[username])
            assert executive.get("/v1/runs").status_code == 403

            for _ in range(repetitions):
                start = perf_counter()
                workflow = sample("parse_validate", lambda: import_workflow(raw, "csv", contract))
                metrics = sample("analytics", workflow.analyze)
                assert summarize(metrics) == fixture.dirty_metrics
                preview = sample("authenticated_preview", lambda: check(author.post(
                    "/v1/imports/preview", headers=csv_headers, content=raw)))
                assert preview["quality"]["valid_rows"] == gold["dirty_valid_unit_days"]
                assert sorted([item["line"], item["code"]] for item in preview["issues"]) == gold["issues"]
                clean_csv = sample("authenticated_csv_upload", lambda: check(author.post(
                    "/v1/runs/import", headers=csv_headers, content=corrected), 201))
                clean_xlsx = sample("authenticated_xlsx_upload", lambda: check(author.post(
                    "/v1/runs/import", headers=xlsx_headers, content=workbook_data), 201))
                for imported in (clean_csv, clean_xlsx):
                    assert_metrics(imported["metrics"], fixture.clean_metrics)
                scoped = {"run_id": clean_csv["id"]}
                query = {"question": "ما نسبة الإشغال المرجّح؟", "language": "ar", "selection": scoped}

                def ask(body):
                    execution = check(author.post("/v1/copilot/runs", json=body), 202)
                    return check(author.get(f"/v1/copilot/runs/{execution['id']}"))

                answer = sample("copilot", lambda: ask(query))
                assert answer["state"] == "SUCCEEDED" and answer["evidence"] == "verified"
                assert_metrics(answer["answer"]["facts"][0]["groups"][0]["metrics"], fixture.clean_metrics)
                assert ask({**query, "question": "هل أدى الضغط التشغيلي إلى العدوى؟"})["state"] == "ABSTAINED"
                proposal = sample("report_proposal", lambda: ask({**query, "question": "جهّز مسودة تقرير"}))
                assert proposal["state"] == "AWAITING_CONFIRMATION"
                draft = sample("report_snapshot", lambda: check(author.post(
                    f"/v1/copilot/runs/{proposal['id']}/confirm", json={"confirmed": True})))
                report_id = draft["answer"]["facts"][-1]["draft"]["report_id"]
                report_path = f"/v1/reports/{report_id}/1"
                assert executive.get(report_path).status_code == 404
                check(author.post(report_path + "/submit"))
                assert author.post(report_path + "/review/approve", json={}).status_code == 403
                sample("review_approval", lambda: check(reviewer.post(report_path + "/review/approve", json={})))
                approved = check(executive.get(report_path))
                assert approved["status"] == "APPROVED" and approved["author_id"] != approved["decisions"][-1]["actor"]
                assert_metrics(approved["snapshot"]["period"]["metrics"], fixture.clean_metrics)
                pdf = sample("pdf_export", lambda: executive.get(report_path + "/export/pdf"))
                xlsx = sample("xlsx_export", lambda: executive.get(report_path + "/export/xlsx"))
                assert pdf.status_code == xlsx.status_code == 200 and pdf.content.startswith(b"%PDF")
                book = load_workbook(BytesIO(xlsx.content))
                try:
                    assert all(sheet.sheet_view.rightToLeft for sheet in book.worksheets)
                    assert not any(cell.data_type == "f" for sheet in book for row in sheet for cell in row)
                finally:
                    book.close()
                timings["executive_workflow"].append((perf_counter() - start) * 1000)

            def concurrent(_):
                start = perf_counter()
                response = author.post("/v1/copilot/runs", json=query)
                if response.status_code == 429:
                    return "backpressure_429", 0
                pending = check(response, 202)
                result = check(author.get(f"/v1/copilot/runs/{pending['id']}"))
                assert result["state"] == "SUCCEEDED" and result["evidence"] == "verified"
                return "completed", (perf_counter() - start) * 1000

            with ThreadPoolExecutor(max_workers=4) as pool:
                trial = list(pool.map(concurrent, range(8)))
            for label, elapsed in trial:
                if label == "completed":
                    timings["concurrent_accepted"].append(elapsed)
                else:
                    failures[label] += 1
            backup = root / "backup.sqlite3"
            assert sample("backup", lambda: snapshot(database, backup)) == 4

        started = perf_counter()
        with TestClient(create_app(database, provider=FailingProvider())) as reopened:
            sign_in(reopened, "demo-admin", names["demo-admin"])
            assert check(reopened.get(report_path))["evidence_sha256"] == approved["evidence_sha256"]
            assert check(reopened.get(f"/v1/copilot/runs/{answer['id']}"))["evidence"] == "verified"
            timings["restart_reopen"].append((perf_counter() - started) * 1000)
            def fail_provider():
                pending = check(reopened.post("/v1/copilot/runs",
                    json={**query, "question": "Compare the trend", "language": "en"}), 202)
                return check(reopened.get(f"/v1/copilot/runs/{pending['id']}"))
            fallback = sample("simulated_provider_failure", fail_provider)
            assert fallback["state"] == "ABSTAINED" and fallback["provider_error"] == "provider_unavailable"

        restored = root / "restored.sqlite3"
        assert sample("restore", lambda: snapshot(backup, restored, restore=True)) == 4
        with TestClient(create_app(restored, provider=DeterministicProvider())) as recovered:
            sign_in(recovered, "demo-executive", names["demo-executive"])
            assert recovered.get("/v1/runs").status_code == 403
            assert check(recovered.get(report_path))["evidence_sha256"] == approved["evidence_sha256"]

    return {
        "environment": {"platform": platform.platform(), "python": platform.python_version(),
                        "sqlite": sqlite3.sqlite_version, "logical_cpus": os.cpu_count()},
        "fixture": {"name": fixture.name, "facilities": 3, "expected_facility_days": 12,
                    "dirty_valid_days": 9, "corrected_valid_days": 12},
        "repetitions": repetitions, "checks": {"restart": "passed", "restored_digest": "matched",
            "unauthenticated_run": 401, "executive_raw_run": 403, "author_approval": 403,
            "unsafe_causal_request": "abstained", "simulated_provider_failure": "abstained"},
        "measurements": {key: {"samples": len(values), **measure(values)} for key, values in timings.items()},
        "concurrency": {"offered": 8, "workers": 4, "completed": len(timings.get("concurrent_accepted", ())),
                        **failures, "unexpected_errors": 0},
        "process_cpu_ms": round(1000 * (process_time() - cpu_start), 3),
        "process_peak_rss_bytes": working_set_bytes(),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repetitions", type=int, choices=range(3, 31), default=10, metavar="3..30")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    output = json.dumps(evaluate(args.repetitions), indent=2)
    if args.output:
        with args.output.open("x", encoding="utf-8") as stream:
            stream.write(output + "\n")
    print(output)
