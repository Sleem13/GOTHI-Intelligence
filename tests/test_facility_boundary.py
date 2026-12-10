"""Legacy whole-resource endpoints require the full source facility grant."""
from secrets import token_urlsafe

from scripts.evaluate_sprint02 import BODY, DIRTY, HEADERS, check, sign_in


def test_full_resource_routes_follow_current_grants(client_factory, tmp_path):
    with client_factory(tmp_path / "scope.db") as admin, client_factory(tmp_path / "scope.db", authenticate=False) as staff:
        passwd = token_urlsafe(24)
        member = check(admin.post("/v1/governance/users", json={"username":"scope-analyst","password":passwd,"role":"analyst"}), 201)
        sign_in(staff, "scope-analyst", passwd)
        grant = "/v1/copilot/facilities/" + member["id"]
        run = check(admin.post("/v1/runs/import", headers=HEADERS, content=BODY), 201)
        run_path = "/v1/runs/" + run["id"]
        check(admin.put(grant, json={"facilities":["DEMO-A","DEMO-B"]}))
        report = check(staff.post("/v1/reports", json={"run_id":run["id"]}), 201)
        report_path = "/v1/reports/" + report["report_id"] + "/1"
        assert check(staff.get("/v1/runs"))["total"] == 1
        check(staff.get(report_path))
        check(admin.put(grant, json={"facilities":["DEMO-A"]}))
        assert check(staff.get("/v1/runs"))["total"] == 0
        assert check(staff.get("/v1/reports")) == []
        for path in (run_path, run_path+"/rows", run_path+"/issues", run_path+"/gaps", report_path,
                     report_path+"/export/pdf", report_path+"/export/xlsx"):
            assert staff.get(path).status_code == 404, path
        for path, args in ((report_path+"/submit",{}), (report_path+"/revise",{"json":{"run_id":run["id"]}}),
                           ("/v1/reports", {"json":{"run_id":run["id"]}})):
            assert staff.post(path, **args).status_code == 404, path
        for path in ("/v1/runs/import","/v1/imports/preview"):
            assert staff.post(path, headers=HEADERS, content=BODY).status_code == 403
        for path in ("/v1/demo/run","/v1/runs/demo"):
            assert staff.post(path).status_code == 403
        check(admin.post("/v1/runs/import", headers=HEADERS, content=DIRTY), 201)
        alert = check(admin.get("/v1/alerts"))[0]
        assert check(staff.get("/v1/alerts")) == []
        assert staff.post("/v1/alerts/"+alert["id"]+"/acknowledge").status_code == 404
        check(admin.put(grant, json={"facilities":["DEMO-A","DEMO-B"]}))
        assert staff.post("/v1/alerts/"+alert["id"]+"/acknowledge").status_code == 204
