"""Acceptance tests for deterministic executive performance analytics and scope isolation."""

from secrets import token_urlsafe

from scripts.evaluate_sprint02 import BODY, DIRTY, HEADERS, check, sign_in


def test_performance_scorecards_matrix_and_findings_respect_policy(client_factory, tmp_path):
    path = tmp_path / "perf.db"
    with client_factory(path) as admin:
        run = check(admin.post("/v1/runs/import", headers=HEADERS, content=BODY), 201)
        data = check(admin.get("/v1/command/view", params={"run_id": run["id"]}))
        assert data["data_classification"] == "synthetic_demonstration"
        perf = data["performance"]
        assert perf["occupancy_threshold"] is None
        cards = {item["id"]: item for item in perf["scorecards"]}
        assert set(cards) == {"DEMO-A", "DEMO-B"}
        # DEMO-B: 10/10, 8/10, 8/10, 7/10 -> 33/40 = 82.5% (rank 1)
        # DEMO-A: 50/100, 100/100, 80/100, 70/100 -> 300/400 = 75.0% (rank 2)
        assert cards["DEMO-B"]["rank"] == 1
        assert cards["DEMO-B"]["occupancy_pct"] == 82.5
        assert cards["DEMO-B"]["free_bed_days"] == 7
        assert cards["DEMO-B"]["peak_occupancy_pct"] == 100.0
        assert cards["DEMO-B"]["trough_occupancy_pct"] == 70.0
        assert cards["DEMO-B"]["threshold_breach_days"] is None
        assert cards["DEMO-B"]["volatility_pp"] is not None and cards["DEMO-B"]["volatility_pp"] > 0

        assert cards["DEMO-A"]["rank"] == 2
        assert cards["DEMO-A"]["occupancy_pct"] == 75.0
        assert cards["DEMO-A"]["free_bed_days"] == 100
        assert cards["DEMO-A"]["peak_occupancy_pct"] == 100.0
        assert cards["DEMO-A"]["trough_occupancy_pct"] == 50.0
        assert cards["DEMO-A"]["threshold_breach_days"] is None

        # Matrix covers 4 days x 2 facilities with valid statuses
        matrix = perf["matrix"]
        assert len(matrix["days"]) == 4
        assert [row["id"] for row in matrix["rows"]] == ["DEMO-A", "DEMO-B"]
        assert all(cell["status"] == "valid" for row in matrix["rows"] for cell in row["cells"])

        # Weekday profile has observed days summing to exact portfolio totals
        profile = perf["weekday_profile"]
        assert sum(item["bed_days"] or 0 for item in profile) == 440
        assert sum(item["occupied_bed_days"] or 0 for item in profile) == 333

        # No threshold configured -> no fabricated breach finding, explicit info notice instead
        codes = [item["code"] for item in perf["findings"]]
        assert "threshold_unconfigured" in codes
        assert "occupancy_threshold_exceeded" not in codes
        assert "facility_spread" in codes

        # Configure explicit threshold via governance policy (80%)
        check(admin.put("/v1/governance/policy", json={
            "occupancy_threshold": 80,
            "change_threshold": None,
            "blocking_codes": ["duplicate_unit_day", "occupied_exceeds_capacity"],
        }))
        configured = check(admin.get("/v1/command/view", params={"run_id": run["id"]}))
        perf2 = configured["performance"]
        assert perf2["occupancy_threshold"] == 80.0
        cards2 = {item["id"]: item for item in perf2["scorecards"]}
        # DEMO-A daily rates: 50, 100, 80, 70 -> 2 days >= 80
        # DEMO-B daily rates: 100, 80, 80, 70 -> 3 days >= 80
        assert cards2["DEMO-A"]["threshold_breach_days"] == 2
        assert cards2["DEMO-B"]["threshold_breach_days"] == 3
        finding_codes = [item["code"] for item in perf2["findings"]]
        assert "occupancy_threshold_exceeded" in finding_codes
        assert "threshold_unconfigured" not in finding_codes
        breach = next(item for item in perf2["findings"] if item["code"] == "occupancy_threshold_exceeded")
        assert breach["threshold"] == 80.0
        assert len(breach["source_lines"]) > 0


def test_performance_distinguishes_gaps_and_enforces_facility_isolation(client_factory, tmp_path):
    path = tmp_path / "perf-scope.db"
    with client_factory(path) as admin, client_factory(path, authenticate=False) as analyst:
        run = check(admin.post("/v1/runs/import", headers=HEADERS, content=DIRTY), 201)
        secret = token_urlsafe(22)
        actor = check(admin.post("/v1/governance/users", json={
            "username": "perf-analyst", "role": "analyst", "password": secret}), 201)
        check(admin.put(f"/v1/copilot/facilities/{actor['id']}", json={"facilities": ["DEMO-B"]}))
        sign_in(analyst, "perf-analyst", secret)

        scoped = check(analyst.get("/v1/command/view", params={"run_id": run["id"]}))
        perf = scoped["performance"]
        assert [c["id"] for c in perf["scorecards"]] == ["DEMO-B"]
        assert [r["id"] for r in perf["matrix"]["rows"]] == ["DEMO-B"]
        # DEMO-B has an invalid day on 2026-02-04 in DIRTY fixture -> must NOT become 0%
        feb4 = next(c for c in perf["matrix"]["rows"][0]["cells"] if c["day"] == "2026-02-04")
        assert feb4["status"] == "invalid"
        assert feb4["occupancy_pct"] is None
        assert perf["scorecards"][0]["rank"] is None  # incomplete coverage -> unranked
        assert perf["scorecards"][0]["gap_days"] == 1
        assert all(f["facility_id"] in (None, "DEMO-B") for f in perf["findings"])
        assert "DEMO-A" not in str(perf)
