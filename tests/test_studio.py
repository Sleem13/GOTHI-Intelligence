from io import BytesIO
from hashlib import sha256
from secrets import token_urlsafe

from openpyxl import load_workbook
from pptx import Presentation

from scripts.evaluate_sprint02 import BODY, HEADERS, check, sign_in


def approved(admin, reviewer):
    created = check(admin.post("/v1/governance/users", json={"username":"studio-reviewer",
        "password":(password := token_urlsafe(24)), "role":"reviewer"}), 201)
    check(admin.put(f"/v1/copilot/facilities/{created['id']}", json={"facilities":["DEMO-A","DEMO-B"]}))
    sign_in(reviewer, "studio-reviewer", password)
    run = check(admin.post("/v1/runs/import", headers=HEADERS, content=BODY), 201)
    report = check(admin.post("/v1/reports", json={"run_id":run["id"]}), 201)
    path = f"/v1/reports/{report['report_id']}/1"
    check(admin.post(path+"/submit"))
    check(reviewer.post(path+"/review/approve", json={}))
    return report, created


def test_frozen_studio_outputs_and_revocation(client_factory, tmp_path):
    path = tmp_path/"studio.db"
    with client_factory(path) as admin, client_factory(path, authenticate=False) as reviewer:
        report, user = approved(admin, reviewer)
        spec = {"report_id":report["report_id"], "version":1}
        snap = check(reviewer.post("/v1/studio/preview",json=spec))
        assert snap["kpis"]["occupancy"] == 75.68
        assert snap["kpis"]["available"] == 440
        assert snap["kpis"]["occupied"] == 333
        for fmt in ("xlsx","pptx","pdf","svg","png"):
            job=check(reviewer.post("/v1/studio/jobs",json={**spec,"format":fmt}),201)
            url="/v1/studio/jobs/"+job["id"]
            assert job["state"]=="queued"
            done=check(reviewer.post(url+"/generate"))
            response=reviewer.get(url+"/download")
            assert response.status_code==200 and sha256(response.content).hexdigest()==done["sha256"]
            if fmt=="xlsx":
                wb=load_workbook(BytesIO(response.content))
                assert any(75.68 in row for row in wb["KPI Summary"].values)
                assert wb["Executive Dashboard"].sheet_view.rightToLeft
            elif fmt=="pptx":
                slides=Presentation(BytesIO(response.content)).slides
                assert any(s.has_chart for slide in slides for s in slide.shapes)
                assert any("75.68" in s.text for slide in slides for s in slide.shapes if s.has_text_frame)
            elif fmt=="pdf": assert response.content.startswith(b"%PDF")
            elif fmt=="png": assert response.content.startswith(b"\x89PNG")
            else: assert b"<svg" in response.content
        pending=check(reviewer.post("/v1/studio/jobs",json=spec),201)
        assert check(reviewer.post("/v1/studio/jobs/"+pending["id"]+"/cancel"))["state"]=="cancelled"
        check(admin.put(f"/v1/copilot/facilities/{user['id']}",json={"facilities":[]}))
        assert reviewer.get(url+"/download").status_code==404
        assert reviewer.post("/v1/studio/preview",json=spec).status_code==404


def test_bilingual_english_exports_with_performance_and_findings(client_factory, tmp_path):
    path = tmp_path / "studio-en.db"
    with client_factory(path) as admin, client_factory(path, authenticate=False) as reviewer:
        report, _ = approved(admin, reviewer)
        spec = {
            "report_id": report["report_id"],
            "version": 1,
            "template": "comparison",
            "language": "en",
            "sections": ["performance", "geography", "facilities", "trend", "evidence"],
        }
        snap = check(reviewer.post("/v1/studio/preview", json=spec))
        assert snap["title"] == "Facility Performance Comparison"
        assert snap["data_classification"] == "synthetic_demonstration"
        assert len(snap["findings"]) >= 1
        table_keys = [t["key"] for t in snap["tables"]]
        assert "performance" in table_keys and "geography" in table_keys

        for fmt in ("xlsx", "pptx", "pdf", "svg", "png"):
            job = check(reviewer.post("/v1/studio/jobs", json={**spec, "format": fmt}), 201)
            url = "/v1/studio/jobs/" + job["id"]
            done = check(reviewer.post(url + "/generate"))
            resp = reviewer.get(url + "/download")
            assert resp.status_code == 200 and sha256(resp.content).hexdigest() == done["sha256"]
            assert "_EN." in resp.headers["content-disposition"]
            if fmt == "xlsx":
                wb = load_workbook(BytesIO(resp.content))
                assert not wb["Executive Dashboard"].sheet_view.rightToLeft
                assert "Performance Scorecard" in wb.sheetnames
                assert "Geographic Overview" in wb.sheetnames
                assert "Executive Observations" in wb.sheetnames
            elif fmt == "pptx":
                deck = Presentation(BytesIO(resp.content))
                assert len(deck.slides) >= 5
                assert any(shape.has_chart for slide in deck.slides for shape in slide.shapes)
                assert any("Executive KPI Summary" in shape.text for slide in deck.slides for shape in slide.shapes if shape.has_text_frame)
            elif fmt == "pdf":
                assert resp.content.startswith(b"%PDF")
            elif fmt == "svg":
                assert b"Facility Performance Comparison" in resp.content
            elif fmt == "png":
                assert resp.content.startswith(b"\x89PNG")


def test_arabic_shaper_joins_letters_and_preserves_ltr_runs():
    from backend.gothi.arabic_shape import shape_rtl_for_pillow

    shaped = shape_rtl_for_pillow("الإشغال 75.68% | DEMO-A | -12.35")
    assert "75.68%" in shaped
    assert "DEMO-A" in shaped
    assert "-12.35" in shaped
    assert any(0xFE70 <= ord(c) <= 0xFEFF for c in shaped)
    assert shape_rtl_for_pillow("GOTHI Intelligence 2026") == "GOTHI Intelligence 2026"

