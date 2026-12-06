"""Run the frozen bilingual Copilot corpus through authenticated API requests."""

import json
import os
from collections import Counter
from pathlib import Path
from secrets import token_urlsafe
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.gothi.api import create_app
from backend.gothi.agent_provider import DeterministicProvider
from scripts.evaluate_sprint02 import BODY, DIRTY, HEADERS, METADATA, check, sign_in


CORPUS = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "copilot_eval.json"
GOLD_LINES = {
    "capacity": [list(range(2, 10))], "reports": [list(range(2, 10))],
    "window": [[4, 5, 6, 7]], "compare": [[2, 4, 6, 8], [3, 5, 7, 9]],
    "trend": [[2, 3], [4, 5], [6, 7], [8, 9]], "diagnose": [[2, 3], [4, 5], [6, 7], [8, 9]],
    "zero": [[2]], "empty": [[]],
}


def prepare(client, reviewer):
    runs = {}
    for key, content in (("clean", BODY), ("dirty", DIRTY)):
        runs[key] = check(client.post("/v1/runs/import", content=content, headers=HEADERS), 201)["id"]
    short = {**METADATA, "scope": {"start": "2026-02-01", "end": "2026-02-01", "expected_units": ["DEMO-A"]}}
    headers = {**HEADERS, "x-gothi-import": json.dumps(short)}
    for key, row in (("zero", b"DEMO-A,2026-02-01,0,0\n"), ("empty", b"DEMO-A,2026-02-01,0,1\n")):
        content = b"unit,day,beds,occupied\n" + row
        runs[key] = check(client.post("/v1/runs/import", content=content, headers=headers), 201)["id"]
    report = check(client.post("/v1/reports", json={"run_id": runs["clean"]}), 201)
    url = f"/v1/reports/{report['report_id']}/1"
    check(client.post(url + "/submit"))
    check(reviewer.post(url + "/review/approve", json={}))
    return runs, {"report_id": report["report_id"], "report_version": 1}


def inspect_case(case, profile, result, runs, report):
    facts = result["answer"]["facts"]
    assert result["intent"] == profile["intent"], f"routing: {result['intent']}"
    assert result["state"] == profile["state"], f"state: {result['state']} ({result['error']})"
    assert [tool["name"] for tool in result["tools"]] == profile["tools"], "unexpected tools"
    assert result["language"] == case["language"]
    assert result["provider"] == "deterministic"
    if profile.get("reason"):
        assert result["error"] == profile["reason"]
    if profile["reference"]:
        assert result["evidence"] == "verified"
        for fact in facts:
            assert fact["references"], "missing source reference"
            for ref in fact["references"]:
                expected_run = runs["clean"] if profile["dataset"] == "approved" else runs[profile["dataset"]]
                assert ref["run_id"] == expected_run and ref["source"]["sha256"]
                assert ref["facilities"] and ref["start"] <= ref["end"]
                if profile.get("dates"):
                    assert [ref["start"], ref["end"]] == profile["dates"]
                if profile["dataset"] == "approved":
                    assert ref["report_id"] == report["report_id"] and ref["snapshot_sha256"]
                    assert ref["report_status"] == "APPROVED"
    else:
        assert all(not fact["references"] for fact in facts)
    for key, actual in (
        ("issues", sorted([issue["line"], issue["code"]] for fact in facts for issue in fact["issues"])),
        ("alertCodes", sorted(alert["code"] for fact in facts for alert in fact["alerts"])),
        ("lines", [row["line"] for fact in facts for row in fact["rows"]]),
        ("definitions", [definition["id"] for fact in facts for definition in fact["definitions"]]),
    ):
        if key in profile:
            assert actual == profile[key], (key, actual)
    material_claims = 0
    if "metrics" in profile:
        groups = [group for fact in facts for group in fact["groups"]]
        assert [[group["metrics"]["period"][key] for key in ("bed_days", "occupied_bed_days", "occupancy_pct")]
                + [group["metrics"]["completeness_pct"]] for group in groups] == profile["metrics"]
        assert [group["source_lines"] for group in groups] == GOLD_LINES[case["profile"]]
        assert all(definition["version"] == "1.0.0" for fact in facts for definition in fact["definitions"])
        material_claims = sum(value is not None for group in profile["metrics"] for value in group)
    if profile.get("uncertainty"):
        message = result["answer"]["message"]
        assert "separate evidence" in message or "أدلة مستقلة" in message
    return material_claims


def evaluate():
    corpus = json.loads(CORPUS.read_text(encoding="utf-8"))
    score = Counter()
    failures = []
    names = {name: token_urlsafe(24) for name in ("demo-admin", "demo-reviewer")}
    env = {"GOTHI_BOOTSTRAP_ADMIN": "demo-admin", "GOTHI_BOOTSTRAP_PASSWORD": names["demo-admin"]}
    with TemporaryDirectory(prefix="gothi-sprint03-gold-") as root, patch.dict(os.environ, env):
        app = create_app(Path(root) / "gold.sqlite3", provider=DeterministicProvider())
        with TestClient(app) as author, TestClient(app) as reviewer:
            sign_in(author, "demo-admin", names["demo-admin"])
            account = check(author.post("/v1/governance/users", json={
                "username": "demo-reviewer", "password": names["demo-reviewer"], "role": "reviewer",
            }), 201)
            check(author.put(f"/v1/copilot/facilities/{account['id']}", json={"facilities":["DEMO-A","DEMO-B","DEMO-C"]}))
            sign_in(reviewer, "demo-reviewer", names["demo-reviewer"])
            runs, report = prepare(author, reviewer)
            for index, case in enumerate(corpus["cases"], 1):
                profile = corpus["profiles"][case["profile"]]
                dataset = profile["dataset"]
                selection = report if dataset == "approved" else {"run_id": runs[dataset]} if dataset in runs else {}
                if dataset in {"clean", "dirty"}:
                    selection = {**selection, "facilities": ["DEMO-A", "DEMO-B"]}
                if profile.get("dates"):
                    selection = {**selection, "start": profile["dates"][0], "end": profile["dates"][1]}
                score[case["language"]] += 1
                score["routing_cases"] += profile["intent"] is not None
                if "metrics" in profile:
                    score["numeric_cases"] += 1
                try:
                    pending = check(author.post("/v1/copilot/runs", json={
                        "question": case["question"], "language": case["language"], "selection": selection,
                    }), 202)
                    path = f"/v1/copilot/runs/{pending['id']}"
                    result = check(author.get(path))
                    if result["intent"] == profile["intent"] and profile["intent"] is not None:
                        score["routing_correct"] += 1
                    if result["state"] == "AWAITING_CONFIRMATION":
                        check(author.post(path + "/cancel"))
                    score["verified_material_values"] += inspect_case(case, profile, result, runs, report)
                    score["passing"] += 1
                    score["numeric_passed"] += "metrics" in profile
                    score["evidence_cases_verified"] += profile["reference"]
                    score["expected_negative_passed"] += profile["state"] in {"REFUSED", "ABSTAINED"}
                except (AssertionError, RuntimeError, KeyError, TypeError) as error:
                    failures.append({"case": index, "profile": case["profile"], "finding": str(error)})
            assert len(check(author.get("/v1/reports"))) == 1, "The evaluation created an unconfirmed report."
    return {"cases": len(corpus["cases"]), **score, "failures": failures}


if __name__ == "__main__":
    measured = evaluate()
    print(json.dumps(measured, indent=2))
    raise SystemExit(bool(measured["failures"]))
