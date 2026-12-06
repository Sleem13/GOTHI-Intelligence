"""Measure a warm authenticated command projection using an isolated synthetic database."""
import json
import os
from pathlib import Path
from secrets import token_urlsafe
from tempfile import TemporaryDirectory
from time import perf_counter
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.gothi.api import create_app
from scripts.benchmark_copilot import measure as latency_percentiles, working_set_bytes
from scripts.evaluate_sprint02 import check, sign_in
from scripts.pov_fixtures import exercise


def measure(repetitions: int = 100) -> dict:
    fixture = exercise("A")
    password = token_urlsafe(28)
    env = {"GOTHI_BOOTSTRAP_ADMIN": "demo-admin", "GOTHI_BOOTSTRAP_PASSWORD": password}
    with TemporaryDirectory() as folder, patch.dict(os.environ, env):
        with TestClient(create_app(Path(folder) / "visual.sqlite3")) as client:
            sign_in(client, "demo-admin", password)
            imported = check(client.post("/v1/runs/import", content=fixture.csv_bytes(corrected=True),
                                         headers={"content-type": "text/csv",
                                                  "x-gothi-import": json.dumps(fixture.metadata)}), 201)
            params = {"run_id": imported["id"]}
            path = "/v1/command/view"
            expected = fixture.clean_metrics
            def fetch():
                metrics = check(client.get(path, params=params))["metrics"]
                period = metrics["period"]
                assert (period["bed_days"], period["occupied_bed_days"],
                        period["occupancy_pct"], metrics["completeness_pct"]) == expected

            fetch()
            timings = []
            start = perf_counter()
            for _ in range(repetitions):
                tick = perf_counter()
                fetch()
                timings.append((perf_counter() - tick) * 1000)
            elapsed = perf_counter() - start
            return {"scope": "warm serial TestClient, synthetic fixture A, local SQLite, in process",
                    "latency": {"samples": repetitions, **latency_percentiles(timings)}, "elapsed_seconds": round(elapsed, 4),
                    "requests_per_second": round(repetitions / elapsed, 2),
                    "process_peak_rss_bytes": working_set_bytes()}


if __name__ == "__main__":
    print(json.dumps(measure(), indent=2))
