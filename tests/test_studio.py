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
