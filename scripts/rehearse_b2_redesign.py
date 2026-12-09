"""Checkpoint B2 real-browser 4-viewport visual acceptance harness (synthetic data only)."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import socket
import subprocess
import sys
from contextlib import ExitStack
from pathlib import Path
from secrets import token_urlsafe
from tempfile import TemporaryDirectory

from fastapi.testclient import TestClient

from backend.gothi.agent_provider import DeterministicProvider
from backend.gothi.api import create_app
from scripts.evaluate_sprint02 import check, sign_in
from scripts.pov_fixtures import exercise
from scripts.rehearse_phase_b import seed_phase_b_synthetic_workspace
from scripts.rehearse_ui import ROOT, serve


def seed_b2_workspace(db_path: Path, admin_password: str, executive_password: str, reviewer_password: str) -> None:
    """Seed both Phase B v2 institutional synthetic data and an approved v1 synthetic report."""
    seed_phase_b_synthetic_workspace(db_path, admin_password)
    fixture = exercise("A")
    env_backup = {k: os.environ.get(k) for k in ("GOTHI_BOOTSTRAP_ADMIN", "GOTHI_BOOTSTRAP_PASSWORD")}
    os.environ["GOTHI_BOOTSTRAP_ADMIN"] = "demo-admin"
    os.environ["GOTHI_BOOTSTRAP_PASSWORD"] = admin_password
    try:
        app = create_app(db_path, provider=DeterministicProvider())
        with TestClient(app) as admin, TestClient(app) as reviewer:
            sign_in(admin, "demo-admin", admin_password)
            for role, secret in (("reviewer", reviewer_password), ("executive", executive_password)):
                account = check(admin.post("/v1/governance/users", json={
                    "username": f"demo-{role}",
                    "password": secret,
                    "role": role,
                }), 201)
                check(admin.put(f"/v1/copilot/facilities/{account['id']}", json={
                    "facilities": ["DEMO-A", "DEMO-B", "DEMO-C"],
                }))
            run = check(admin.post(
                "/v1/runs/import",
                content=fixture.csv_bytes(corrected=True),
                headers={"content-type": "text/csv", "x-gothi-import": json.dumps(fixture.metadata)},
            ), 201)
            report = check(admin.post("/v1/reports", json={"run_id": run["id"]}), 201)
            version = f"/v1/reports/{report['report_id']}/{report['version']}"
            check(admin.post(version + "/submit"))
            sign_in(reviewer, "demo-reviewer", reviewer_password)
            check(reviewer.post(version + "/review/approve", json={"comment": "Approved synthetic B2 acceptance report."}))
    finally:
        for k, v in env_backup.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--browser", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    admin_password = token_urlsafe(24)
    executive_password = token_urlsafe(24)
    reviewer_password = token_urlsafe(24)

    with TemporaryDirectory(prefix="gothi-b2-") as tmp, ExitStack() as stack:
        root = Path(tmp) / "workspace"
        root.mkdir(parents=True, exist_ok=True)
        db_path = root / "demo.sqlite3"
        seed_b2_workspace(db_path, admin_password, executive_password, reviewer_password)
        (root / "A_scope.json").write_text(json.dumps({"synthetic_only": True}), encoding="utf-8")

        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            api_port = str(sock.getsockname()[1])

        web_port = None
        for candidate in (4173, 5173):
            try:
                with socket.socket() as probe:
                    probe.bind(("127.0.0.1", candidate))
                web_port = str(candidate)
                break
            except OSError:
                continue
        if web_port is None:
            raise RuntimeError("No permitted local rehearsal port available.")

        node = shutil.which("node")
        env = {**os.environ, "GOTHI_API_PORT": api_port}
        serve(
            stack,
            [sys.executable, "-m", "scripts.executive_demo", "serve", str(root), "--port", api_port],
            env,
            f"http://127.0.0.1:{api_port}/health",
        )
        site = Path(tmp) / "site"
        shutil.copytree(ROOT / "frontend/dist", site / "dist")
        origin = f"http://127.0.0.1:{web_port}"
        serve(
            stack,
            [node, "frontend/node_modules/vite/bin/vite.js", "preview", str(site), "--config",
             "frontend/vite.config.ts", "--port", web_port, "--strictPort"],
            env,
            origin,
        )

        subprocess.run(
            [node, "frontend/qa/b2_redesign.mjs"],
            cwd=ROOT,
            check=True,
            timeout=240,
            env={
                **env,
                "QA_URL": origin,
                "QA_BROWSER": str(Path(args.browser).resolve()),
                "QA_OUTPUT": str(out),
                "QA_ADMIN": admin_password,
                "QA_EXECUTIVE": executive_password,
            },
        )


if __name__ == "__main__":
    main()
