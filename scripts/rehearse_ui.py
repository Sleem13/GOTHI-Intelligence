"""Rehearse the built UI on loopback with fresh synthetic actors and Exercise A."""

import argparse
from contextlib import ExitStack
import json
import os
from pathlib import Path
from secrets import token_urlsafe
import shutil
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from unittest.mock import patch
from urllib.error import URLError
from urllib.request import ProxyHandler, build_opener

from fastapi.testclient import TestClient

from backend.gothi.agent_provider import DeterministicProvider
from backend.gothi.api import create_app
from scripts.evaluate_sprint02 import check, sign_in
from scripts.executive_demo import prepare_workspace
from scripts.pov_fixtures import exercise


ROOT = Path(__file__).resolve().parents[1]


def prepare(root: Path, accounts: dict[str, str]) -> None:
    database = prepare_workspace(root)
    fixture = exercise("A")
    with patch.dict(os.environ, {"GOTHI_BOOTSTRAP_ADMIN": "demo-author", "GOTHI_BOOTSTRAP_PASSWORD": accounts["author"]}):
        app = create_app(database, provider=DeterministicProvider())
        with TestClient(app) as author, TestClient(app) as reviewer:
            sign_in(author, "demo-author", accounts["author"])
            for role in ("reviewer", "executive"):
                account = check(author.post("/v1/governance/users", json={
                    "username": "demo-" + role, "password": accounts[role], "role": role,
                }), 201)
                check(author.put(f"/v1/copilot/facilities/{account['id']}", json={
                    "facilities": ["DEMO-A", "DEMO-B", "DEMO-C"],
                }))
            run = check(author.post("/v1/runs/import", content=fixture.csv_bytes(corrected=True),
                                    headers={"content-type": "text/csv", "x-gothi-import": json.dumps(fixture.metadata)}), 201)
            report = check(author.post("/v1/reports", json={"run_id": run["id"]}), 201)
            version = f"/v1/reports/{report['report_id']}/{report['version']}"
            check(author.post(version + "/submit"))
            sign_in(reviewer, "demo-reviewer", accounts["reviewer"])
            check(reviewer.post(version + "/review/approve", json={"comment": ""}))


def stop(process: subprocess.Popen) -> None:
    process.terminate()
    try:
        process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()


def serve(stack: ExitStack, command: list[str], env: dict[str, str], check_url: str) -> None:
    process = subprocess.Popen(command, cwd=ROOT, env=env)
    stack.callback(stop, process)
    opener = build_opener(ProxyHandler({}))
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError("Rehearsal server exited during startup.")
        try:
            with opener.open(check_url, timeout=1) as response:
                if response.status == 200:
                    return
        except (URLError, TimeoutError, OSError):
            time.sleep(0.2)
    raise RuntimeError("Rehearsal server failed its readiness check.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--browser", default=shutil.which("google-chrome") or shutil.which("chromium"),
                        help="Installed Chromium-family executable, e.g. msedge.exe on Windows.")
    parser.add_argument("--screenshots", type=Path, help="Save validated synthetic screen captures to this directory.")
    parser.add_argument("--next-generation", action="store_true",
                        help="Also exercise the command center and capture its twelve-screen gallery.")
    parser.add_argument("--ui-port", type=int, choices=(4173,5173), default=5173)
    parser.add_argument("--visual", action="store_true", help="Exercise the specialized analytical dashboards and presentation controls.")
    args = parser.parse_args()
    ui_url = f"http://127.0.0.1:{args.ui_port}"
    node = shutil.which("node")
    if not args.browser or not Path(args.browser).is_file() or not node:
        parser.error("Supply --browser with a local browser executable and install Node.js.")
    if not (ROOT / "frontend/dist/index.html").is_file():
        parser.error("Build the frontend first using npm run build.")
    # Refuse occupied ports before submitting any generated credentials.
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", args.ui_port))
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        api_port = str(sock.getsockname()[1])
    accounts = {role: token_urlsafe(28) for role in ("author", "reviewer", "executive")}
    with TemporaryDirectory(prefix="gothi-ui-") as tmp, ExitStack() as stack:
        root = Path(tmp) / "exercise"
        prepare(root, accounts)
        env = {**os.environ, "GOTHI_API_PORT": api_port}
        serve(stack, [sys.executable, "-m", "scripts.executive_demo", "serve", str(root), "--port", api_port],
              env, f"http://127.0.0.1:{api_port}/health")
        site = Path(tmp) / "site"
        shutil.copytree(ROOT / "frontend/dist", site / "dist")
        serve(stack, [node, "frontend/node_modules/vite/bin/vite.js", "preview", str(site), "--config",
                      "frontend/vite.config.ts", "--port", str(args.ui_port), "--strictPort"], env, ui_url)
        browser_env = {**env, **{"QA_" + k: v for k, v in accounts.items()}, "QA_URL": ui_url,
                       "QA_FIXTURE": str(root), "QA_BROWSER": str(Path(args.browser).resolve())}
        browser_env["QA_NEXT_GENERATION"] = "1" if args.next_generation or args.visual else "0"
        browser_env["QA_VISUAL"] = "1" if args.visual else "0"
        if args.screenshots:
            browser_env["QA_SCREENSHOTS"] = str(args.screenshots.resolve())
        subprocess.run([node, "frontend/qa/executive.mjs"], cwd=ROOT, env=browser_env, check=True, timeout=600)


if __name__ == "__main__":
    main()
