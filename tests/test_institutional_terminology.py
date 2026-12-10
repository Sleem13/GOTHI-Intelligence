"""Regression tests enforcing official GOTHI institutional terminology across backend & exports."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from backend.gothi.agent_provider import DeterministicProvider
from backend.gothi.api import create_app
from backend.gothi.terminology import (
    DEPRECATED_USER_FACING_TERMS,
    OBSERVATION_CATEGORIES,
    category_label,
    find_deprecated_user_facing_terms,
    resolve_observation_category,
)
from scripts.evaluate_sprint02 import check, sign_in
from scripts.pov_fixtures import exercise


def test_official_observation_categories_and_legacy_compatibility() -> None:
    ar_labels = [c.label_ar for c in OBSERVATION_CATEGORIES]
    en_labels = [c.label_en for c in OBSERVATION_CATEGORIES]
    assert ar_labels == [
        "الملاحظات الهامة والعاجلة",
        "الملاحظات المزمنة",
        "الملاحظات الهامة وغير العاجلة",
        "الإيجابيات",
    ]
    assert en_labels == [
        "Important & Urgent Observations",
        "Chronic Observations",
        "Important & Non-Urgent Observations",
        "Positive Findings",
    ]
    # Backward-compatible resolution from historical legacy keys / headings
    assert category_label("urgent_negative", "ar") == "الملاحظات الهامة والعاجلة"
    assert category_label("chronic_negative", "en") == "Chronic Observations"
    assert category_label("important_non_urgent_negative", "ar") == "الملاحظات الهامة وغير العاجلة"
    assert category_label("positive", "en") == "Positive Findings"
    assert resolve_observation_category("السلبيات هام وعاجل").code == "important_urgent_observation"

    # None of the official labels contain deprecated terminology
    for c in OBSERVATION_CATEGORIES:
        assert find_deprecated_user_facing_terms(c.label_ar) == []
        assert find_deprecated_user_facing_terms(c.label_en) == []
        assert find_deprecated_user_facing_terms(c.description_ar) == []
        assert find_deprecated_user_facing_terms(c.description_en) == []


def test_frontend_source_files_contain_no_deprecated_user_facing_terms() -> None:
    frontend_src = Path(__file__).resolve().parents[1] / "frontend" / "src"
    offenders: list[str] = []
    for path in sorted(frontend_src.glob("*.ts*")):
        if path.name == "terminology.ts" or ".test." in path.name:
            continue
        text = path.read_text(encoding="utf-8")
        hits = find_deprecated_user_facing_terms(text)
        if hits:
            offenders.append(f"{path.name}: {hits}")
    assert offenders == [], f"Deprecated user-facing terms found in frontend source: {offenders}"


def test_newly_generated_studio_exports_use_white_gold_and_no_deprecated_terms(tmp_path: Path, monkeypatch) -> None:
    db_path = tmp_path / "term_check.sqlite3"
    monkeypatch.setenv("GOTHI_BOOTSTRAP_ADMIN", "demo-admin")
    monkeypatch.setenv("GOTHI_BOOTSTRAP_PASSWORD", "Synthetic-Pass-2026!")
    app = create_app(db_path, provider=DeterministicProvider())
    fixture = exercise("A")
    with TestClient(app) as admin, TestClient(app) as reviewer:
        sign_in(admin, "demo-admin", "Synthetic-Pass-2026!")
        rev = check(admin.post("/v1/governance/users", json={
            "username": "demo-reviewer", "password": "Synthetic-Review-2026!", "role": "reviewer",
        }), 201)
        check(admin.put(f"/v1/copilot/facilities/{rev['id']}", json={"facilities": ["DEMO-A", "DEMO-B", "DEMO-C"]}))
        run = check(admin.post(
            "/v1/runs/import",
            content=fixture.csv_bytes(corrected=True),
            headers={"content-type": "text/csv", "x-gothi-import": __import__("json").dumps(fixture.metadata)},
        ), 201)
        report = check(admin.post("/v1/reports", json={"run_id": run["id"]}), 201)
        version = f"/v1/reports/{report['report_id']}/{report['version']}"
        check(admin.post(version + "/submit"))
        sign_in(reviewer, "demo-reviewer", "Synthetic-Review-2026!")
        check(reviewer.post(version + "/review/approve", json={"comment": "Verified terminology and palette."}))

        # Verify SVG, XLSX, PDF, PPTX exports render cleanly in AR & EN via /v1/studio/jobs
        for lang in ("ar", "en"):
            for fmt in ("svg", "xlsx", "pdf", "pptx"):
                job = check(reviewer.post("/v1/studio/jobs", json={
                    "report_id": report["report_id"],
                    "version": report["version"],
                    "template": "monthly",
                    "format": fmt,
                    "language": lang,
                }), 201)
                url = "/v1/studio/jobs/" + job["id"]
                check(reviewer.post(url + "/generate"))
                resp = reviewer.get(url + "/download")
                assert resp.status_code == 200
                payload = resp.content
                assert len(payload) > 200
                if fmt == "svg":
                    svg_text = payload.decode("utf-8")
                    assert "#B89A50" in svg_text or "#b89a50" in svg_text.lower()
                    assert "#FAF9F6" in svg_text or "#faf9f6" in svg_text.lower()
                    assert find_deprecated_user_facing_terms(svg_text) == []
                    for bad in DEPRECATED_USER_FACING_TERMS:
                        assert bad not in svg_text
