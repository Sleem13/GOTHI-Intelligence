"""Reproducible CPU measurements for internal scale and supported HTTP uploads."""

import argparse
import ctypes
import json
import os
import platform
import sqlite3
import tracemalloc
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import date, timedelta
from math import ceil
from pathlib import Path
from secrets import token_urlsafe
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter, process_time
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.gothi.agent_provider import DeterministicProvider, ProviderError
from backend.gothi.agent_routing import route, validated_plan
from backend.gothi.api import create_app
from backend.gothi.core import CapacityRow, compute_metrics, validate
from scripts.evaluate_sprint02 import check, sign_in


START = date(2026, 1, 1)
SCALES = ((3, 90), (25, 90), (25, 365))


@dataclass(frozen=True)
class Fixture:
    names: tuple[str, ...]
    days: int
    end: date
    rows: tuple[CapacityRow, ...]
    expected: tuple[int, int, float, float]


def fixture(facilities: int, days: int) -> Fixture:
    if (facilities, days) not in SCALES:
        raise ValueError("Unregistered benchmark scale.")
    names = tuple(f"DEMO-{chr(65 + idx)}" for idx in range(facilities))
    rows = []
    for offset in range(days):
        for idx, name in enumerate(names):
            if (offset, idx) == (0, 0):
                continue
            beds = 100 + idx * 10
            occupied = beds + 1 if (offset, idx) == (1, 1) else 60 + idx * 4
            row = CapacityRow(unit=name, day=START + timedelta(days=offset), beds=beds, occupied=occupied)
            rows.append(row)
            if (offset, idx) == (2, 2):
                rows.append(row)
    progression = facilities * (facilities - 1) // 2
    beds = days * (100 * facilities + 10 * progression) - 330
    occupied = days * (60 * facilities + 4 * progression) - 192
    expected = beds, occupied, round(100 * occupied / beds, 2), round(100 * (facilities * days - 3) / (facilities * days), 2)
    return Fixture(names, days, START + timedelta(days=days - 1), tuple(rows), expected)


def summarize(metrics):
    period = metrics.period
    return period.bed_days, period.occupied_bed_days, period.occupancy_pct, metrics.completeness_pct


def measure(samples):
    return {"p50_ms": round(median(samples), 3), "p95_ms": round(sorted(samples)[ceil(0.95 * len(samples)) - 1], 3)}


def working_set_bytes() -> int:
    if os.name == "nt":
        class ProcessMemory(ctypes.Structure):
            _fields_ = [("size", ctypes.c_ulong), ("faults", ctypes.c_ulong)] + [
                (item, ctypes.c_size_t) for item in ("peak", "working", "quota_peak_paged", "quota_paged",
                    "quota_peak_nonpaged", "quota_nonpaged", "pagefile", "peak_pagefile")
            ]
        data = ProcessMemory()
        data.size = ctypes.sizeof(data)
        kernel = ctypes.WinDLL("kernel32")
        kernel.GetCurrentProcess.restype = ctypes.c_void_p
        psapi = ctypes.WinDLL("psapi")
        psapi.GetProcessMemoryInfo.argtypes = (ctypes.c_void_p, ctypes.POINTER(ProcessMemory), ctypes.c_ulong)
        if not psapi.GetProcessMemoryInfo(kernel.GetCurrentProcess(), ctypes.byref(data), data.size):
            raise OSError("Could not sample process memory.")
        return data.peak
    import resource

    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return peak if platform.system() == "Darwin" else peak * 1024


def internal(fixt: Fixture, repetitions: int):
    expected_days = len(fixt.names) * fixt.days

    def once():
        before = perf_counter()
        choice = route("What is the weighted occupancy?")
        assert validated_plan(choice.candidates[0]).tools == ("capacity",)
        planned = perf_counter()
        valid, issues = validate(fixt.rows)
        metrics = compute_metrics(valid, expected=expected_days, end=fixt.end)
        calculated = perf_counter()
        assert summarize(metrics) == fixt.expected and len(valid) == expected_days - 3 and len(issues) == 3
        return (planned - before) * 1000, (calculated - planned) * 1000, (perf_counter() - before) * 1000

    cpu = process_time()
    observations = [once() for _ in range(repetitions)]
    cpu_ms = (process_time() - cpu) * 1000
    tracemalloc.start()
    once()
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    with ThreadPoolExecutor(max_workers=4) as executor:
        concurrent = list(executor.map(lambda _: once()[-1], range(repetitions)))
    return {"facilities": len(fixt.names), "days": fixt.days, "expected_facility_days": expected_days,
            "input_rows": len(fixt.rows), "valid_rows": expected_days - 3, "kpis": fixt.expected,
            "routing": measure([row[0] for row in observations]), "validate_and_compute": measure([row[1] for row in observations]),
            "internal_total": measure([row[2] for row in observations]), "process_cpu_ms": round(cpu_ms, 3),
            "python_trace_peak_bytes": peak, "concurrent_4": measure(concurrent)}


class FailingProvider:
    mode = "local"
    model = "simulated-unavailable"

    def classify(self, signals, language, seconds):
        raise ProviderError("provider_unavailable")


def http_measure(repetitions: int):
    fixt = fixture(3, 90)
    metadata = {"synthetic_only": True, "scope": {"start": START.isoformat(), "end": fixt.end.isoformat(),
                                                 "expected_units": fixt.names},
                "mapping": {"unit": "unit", "day": "day", "beds": "beds", "occupied": "occupied"}}
    content = "unit,day,beds,occupied\n" + "".join(
        f"{row.unit},{row.day},{row.beds},{row.occupied}\n" for row in fixt.rows)
    admin_secret = token_urlsafe(24)
    env = {"GOTHI_BOOTSTRAP_ADMIN": "demo-admin", "GOTHI_BOOTSTRAP_PASSWORD": admin_secret}
    with TemporaryDirectory(prefix="gothi-sprint03-scale-") as root, patch.dict(os.environ, env):
        db = Path(root) / "scale.sqlite3"
        with TestClient(create_app(db, provider=DeterministicProvider())) as client:
            sign_in(client, "demo-admin", admin_secret)
            before = perf_counter()
            imported = check(client.post("/v1/runs/import", content=content, headers={
                "content-type": "text/csv", "x-gothi-import": json.dumps(metadata),
            }), 201)
            import_ms = (perf_counter() - before) * 1000
            payload = {"question": "What is the weighted occupancy?", "language": "en",
                       "selection": {"run_id": imported["id"], "facilities": fixt.names}}

            def once(_):
                start = perf_counter()
                job = client.post("/v1/copilot/runs", json=payload)
                if job.status_code == 429:
                    return None
                value = check(client.get(f"/v1/copilot/runs/{check(job, 202)['id']}"))
                assert value["state"] == "SUCCEEDED" and value["evidence"] == "verified"
                metrics = value["answer"]["facts"][0]["groups"][0]["metrics"]
                period = metrics["period"]
                assert (period["bed_days"], period["occupied_bed_days"],
                        period["occupancy_pct"], metrics["completeness_pct"]) == fixt.expected
                return (perf_counter() - start) * 1000, value["tools"][0]["duration_ms"], value["duration_ms"]

            observations = [once(index) for index in range(repetitions)]
            with ThreadPoolExecutor(max_workers=4) as pool:
                batch = list(pool.map(once, range(8)))
            completed = [row[0] for row in batch if row]
        with TestClient(create_app(db, provider=FailingProvider())) as client:
            sign_in(client, "demo-admin", admin_secret)
            ambiguous = {**payload, "question": "Compare the trend"}
            started = perf_counter()
            job = check(client.post("/v1/copilot/runs", json=ambiguous), 202)
            fallback = check(client.get(f"/v1/copilot/runs/{job['id']}"))
            failure_ms = (perf_counter() - started) * 1000
        assert fallback["state"] == "ABSTAINED" and fallback["provider_error"] == "provider_unavailable"
    return {"observations": repetitions, "upload_to_persist_ms": round(import_ms, 3),
            "http_execution": measure([row[0] for row in observations]),
            "tool_and_verifier": measure([row[1] for row in observations]),
            "execution_outside_tool": measure([max(0, row[2] - row[1]) for row in observations]),
            "concurrent_4": {"offered": len(batch), "completed": len(completed), "http_429": len(batch) - len(completed),
                             **measure(completed)},
            "mock_provider_failure_ms": round(failure_ms, 3), "mock_provider_failure_state": fallback["state"]}


def evaluate(repetitions: int):
    return {"conditions": {"platform": platform.platform(), "python": platform.python_version(),
                           "sqlite": sqlite3.sqlite_version, "logical_cpus": os.cpu_count()},
            "internal_scale_trials": [internal(fixture(facilities, days), repetitions) for facilities, days in SCALES],
            "http_with_session": http_measure(repetitions), "process_peak_rss_bytes": working_set_bytes()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--repetitions", type=int, default=20, choices=range(5, 101), metavar="5..100")
    print(json.dumps(evaluate(parser.parse_args().repetitions), indent=2))
