"""Run all 10 Phase 4.1 regression and real-browser gates sequentially without CPU contention."""

from __future__ import annotations

import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
BROWSER = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
PY = sys.executable
NPM = shutil.which("npm") or "npm"


def main() -> None:
    env = {**os.environ, "NO_PROXY": "127.0.0.1,localhost", "no_proxy": "127.0.0.1,localhost"}
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    steps = [
        ("pip_check", [PY, "-m", "pip", "check"]),
        ("pytest_full", [PY, "-m", "pytest", "-q"]),
        ("copilot_eval", [PY, "-m", "scripts.evaluate_copilot"]),
        ("integrity_audit", [PY, "-m", "scripts.verify_phase41_integrity"]),
        ("frontend_lint", [NPM, "--prefix", "frontend", "run", "lint"]),
        ("frontend_typecheck", [NPM, "--prefix", "frontend", "run", "typecheck"]),
        ("frontend_test", [NPM, "--prefix", "frontend", "test"]),
        ("frontend_build", [NPM, "--prefix", "frontend", "run", "build"]),
        ("rehearse_ui", [PY, "-m", "scripts.rehearse_ui", "--next-generation", "--ui-port", "5173", "--browser", BROWSER, "--screenshots", "docs/demo/ACCEPTANCE/rehearse_ui"]),
        ("rehearse_studio", [PY, "-m", "scripts.rehearse_studio", "--browser", BROWSER, "--output", "docs/demo/ACCEPTANCE/rehearse_studio"]),
        ("rehearse_acceptance", [PY, "-m", "scripts.rehearse_acceptance", "--browser", BROWSER, "--output", "docs/demo/ACCEPTANCE"]),
    ]

    summary = {
        "base_commit": commit,
        "environment": {"os": platform.platform(), "python": platform.python_version()},
        "gates": [],
    }
    failed = False
    for name, cmd in steps:
        t0 = perf_counter()
        proc = subprocess.run(cmd, cwd=ROOT, env=env, capture_output=True, text=True, timeout=600)
        dur = round(perf_counter() - t0, 2)
        tail = "\n".join((proc.stdout + "\n" + proc.stderr).strip().splitlines()[-8:])
        entry = {
            "gate": name,
            "command": " ".join(cmd),
            "exit_code": proc.returncode,
            "duration_s": dur,
            "tail": tail,
        }
        summary["gates"].append(entry)
        print(f"[{name}] exit={proc.returncode} ({dur}s)", flush=True)
        if proc.returncode != 0:
            failed = True
            print(tail, flush=True)
            break

    out = ROOT / "docs/demo/ACCEPTANCE/phase41_regression_summary.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
