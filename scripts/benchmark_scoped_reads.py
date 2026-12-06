"""Measure the in-process synthetic command projection under a fixed request count."""
import argparse
import json
import os
from concurrent.futures import ThreadPoolExecutor
from math import ceil
from pathlib import Path
from secrets import token_urlsafe
from tempfile import TemporaryDirectory
from time import perf_counter
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.gothi.api import create_app
from scripts.benchmark_copilot import working_set_bytes
from scripts.evaluate_sprint02 import BODY, HEADERS, check, sign_in


def measure(requests: int, workers: int) -> dict:
    secret = token_urlsafe(24)
    with TemporaryDirectory() as folder, patch.dict(os.environ, {
        "GOTHI_BOOTSTRAP_ADMIN":"exercise-admin", "GOTHI_BOOTSTRAP_PASSWORD":secret,
    }):
        with TestClient(create_app(Path(folder)/"load.sqlite3")) as client:
            sign_in(client,"exercise-admin",secret)
            run = check(client.post("/v1/runs/import",headers=HEADERS,content=BODY),201)
            def read(_):
                start = perf_counter()
                result = check(client.get("/v1/command/view",params={"run_id":run["id"]}))
                assert result["metrics"]["period"]["occupancy_pct"] == 75.68
                return 1000*(perf_counter()-start)
            read(0)
            started = perf_counter()
            with ThreadPoolExecutor(max_workers=workers) as pool:
                samples = sorted(pool.map(read,range(requests)))
            elapsed = perf_counter()-started
            return {"requests":requests,"workers":workers,"requests_per_second":round(requests/elapsed,2),
                    "p50_ms":round(samples[ceil(requests*.50)-1],2),"p95_ms":round(samples[ceil(requests*.95)-1],2),
                    "peak_process_rss_bytes":working_set_bytes(),"validated_occupancy_pct":75.68}


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--requests",type=int,choices=range(10,501),default=40,metavar="10..500")
    parser.add_argument("--workers",type=int,choices=range(1,9),default=4)
    args=parser.parse_args()
    print(json.dumps(measure(args.requests,args.workers)))
