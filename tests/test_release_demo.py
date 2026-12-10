"""Sprint 4 acceptance for reproducible synthetic workspaces and SQLite recovery."""

import csv
import json
import sqlite3

import httpx2
import pytest
from openpyxl import load_workbook

from scripts.pov_fixtures import exercise
from scripts.executive_demo import prepare_workspace, snapshot
from scripts.pov_study import ASSIGNMENT, MEASURES, analyze_results, generate_kit, write_csv
from backend.gothi.contracts import ImportMetadata
from backend.gothi.workflow import import_workflow
from scripts.benchmark_copilot import summarize
from scripts.benchmark_local_classifier import local_json


def test_exercise_oracles_and_workbook(tmp_path):
    workspace = tmp_path / "demo"
    prepare_workspace(workspace)
    assert exercise("A").clean_metrics == (480, 343, 71.46, 100.0)
    assert exercise("A").dirty_metrics == (360, 246, 68.33, 75.0)
    assert (workspace / "A_raw.csv").read_bytes() == exercise("A").csv_bytes()
    for name in ("A", "B"):
        item = exercise(name)
        metadata = ImportMetadata.model_validate_json(json.dumps(item.metadata))
        assert summarize(import_workflow(item.csv_bytes(), "csv", metadata).analyze()) == item.dirty_metrics
        assert summarize(import_workflow(item.csv_bytes(corrected=True), "csv", metadata).analyze()) == item.clean_metrics
    assert not (workspace / "demo.sqlite3").exists()
    workbook = load_workbook(workspace / "A_manual.xlsx", read_only=True)
    try:
        assert workbook.sheetnames == ["بيانات اصطناعية", "ورقة العمل"]
        assert workbook.worksheets[0].max_row == 13
    finally:
        workbook.close()


def test_booklet_and_empty_capture_are_counterbalanced(tmp_path):
    kit = tmp_path / "kit"
    arms = generate_kit(kit, 8, 42)
    assert len(arms) == 16
    for phase in (1, 2):
        for arm in ("manual", "assisted"):
            assert sum(row["period"] == phase and row["arm"] == arm for row in arms) == 4
    empty = analyze_results(kit / "results.csv")
    assert empty["completed_pairs"] == 0
    assert empty["status"] == "pending"


def test_staged_source_corrections_reconstruct_both_exercises(tmp_path):
    kit = tmp_path / "kit"
    generate_kit(kit, 4, 42)
    for name in ("A", "B"):
        raw = (kit / "participant" / f"{name}_raw.csv").read_text().splitlines()
        corrections = kit / "facilitator" / f"{name}_source_corrections.csv"
        header, *updates = corrections.read_text().splitlines()
        assert header == raw[0]
        distinct = {tuple(row.split(",")[:2]): row for row in raw[1:]}
        assert len(updates) == 2
        for row in updates:
            distinct[tuple(row.split(",")[:2])] = row
        expected = (kit / "facilitator" / f"{name}_corrected.csv").read_text().splitlines()
        assert set(distinct.values()) == set(expected[1:])
        assert not (kit / "participant" / corrections.name).exists()


def test_backup_restore_preserves_existing_data(tmp_path, client_factory):
    source = tmp_path / "local.sqlite3"
    backup = tmp_path / "backup.sqlite3"
    restored = tmp_path / "restored.sqlite3"
    with client_factory(source) as client:
        saved = client.post("/v1/runs/demo")
        assert saved.status_code == 201
        assert snapshot(source, backup) == 7
        prior_cookie = dict(client.cookies)
    assert snapshot(backup, restored, restore=True) == 7
    with client_factory(restored, authenticate=False) as client:
        client.cookies.update(prior_cookie)
        assert client.get("/v1/runs/" + saved.json()["id"]).status_code == 401
    with client_factory(restored) as client:
        assert client.get("/health").json()["mode"] == "synthetic_only"
        assert client.get("/v1/runs/" + saved.json()["id"]).json()["metrics"] == saved.json()["metrics"]


def test_distinct_backup_path_and_unsupported_databases(tmp_path):
    unknown = tmp_path / "third-party.sqlite3"
    with sqlite3.connect(unknown) as db:
        db.execute("CREATE TABLE arbitrary(id INTEGER PRIMARY KEY)")
        db.execute("PRAGMA user_version=3")
    original = unknown.read_bytes()
    with pytest.raises(ValueError, match="required GOTHI tables"):
        snapshot(unknown, tmp_path / "new.sqlite3")
    assert unknown.read_bytes() == original
    assert not (tmp_path / "new.sqlite3").exists()


def test_labeled_schema_with_missing_table_is_rejected(tmp_path, client_factory):
    source = tmp_path / "incomplete.sqlite3"
    destination = tmp_path / "restored.sqlite3"
    with client_factory(source):
        pass
    with sqlite3.connect(source) as db:
        db.execute("DROP TABLE login_limits")
    with pytest.raises(ValueError, match="required GOTHI tables"):
        snapshot(source, destination, restore=True)
    assert not destination.exists()


@pytest.mark.parametrize("status,headers,body,error", [
    (302, {"Location": "https://example.invalid"}, b"", httpx2.HTTPStatusError),
    (200, {"Content-Encoding": "gzip"}, b"invalid gzip", ValueError),
    (200, {}, b"x" * 65537, ValueError),
])
def test_local_inventory_rejects_unexpected_response(monkeypatch, status, headers, body, error):
    original = httpx2.AsyncClient
    calls = []

    def respond(request):
        calls.append(request.url.host)
        assert request.headers["Accept-Encoding"] == "identity"
        return httpx2.Response(status, headers=headers, stream=httpx2.ByteStream(body))

    def client(**options):
        assert options["trust_env"] is False
        return original(transport=httpx2.MockTransport(respond), **options)

    monkeypatch.setattr(httpx2, "AsyncClient", client)
    with pytest.raises(error):
        local_json("http://127.0.0.1:11434", "/v1/models")
    assert calls == ["127.0.0.1"]


def test_analysis_uses_complete_pairs_and_independent_software_oracle(tmp_path):
    kit = tmp_path / "kit"
    generate_kit(kit, 4, 42)
    with (kit / "results.csv").open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    for row in rows[:2]:
        item = exercise(row["exercise"])
        total = 100 if row["arm"] == "manual" else 80
        row.update(total_seconds=total, active_seconds=60, review_seconds=15,
            detected_issues=f"5:duplicate_unit_day;9:occupied_exceeds_capacity;13:duplicate_unit_day;DEMO-C/{item.end}:missing",
            busy_bed_days=item.clean_metrics[1], available_bed_days=item.clean_metrics[0],
            occupancy_pct=item.clean_metrics[2], coverage_pct=100, fields_complete=10, evidence_verified=4,
            corrections=3, satisfaction=4, ease_of_use=4, approval_valid="yes", unsupported_cause_claim="no")
    write_csv(kit / "results.csv", (*ASSIGNMENT, *MEASURES), rows)
    scored = analyze_results(kit / "results.csv")
    assert scored["completed_pairs"] == 1 and scored["status"] == "partial"
    assert scored["paired_valid_cases"]["median_percent_saved"] == 20.0
    assert scored["arm_medians"]["assisted"]["issue_tp"] == 4
