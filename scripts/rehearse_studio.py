"""Rebuild the Studio gallery from approved synthetic Exercise A on loopback."""
import argparse
from contextlib import ExitStack
from pathlib import Path
import os
from secrets import token_urlsafe
import shutil
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory

from fastapi.testclient import TestClient
from backend.gothi.api import create_app
from backend.gothi.agent_provider import DeterministicProvider
from scripts.evaluate_sprint02 import check, sign_in
from scripts.rehearse_ui import ROOT, prepare, serve


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--browser", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(exist_ok=True, parents=True)
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 4173))
    accounts = {role: token_urlsafe(28) for role in ("author", "reviewer", "executive")}
    with TemporaryDirectory() as tmp, ExitStack() as stack:
        root = Path(tmp) / "exercise"
        prepare(root, accounts)
        app = create_app(root / "demo.sqlite3", provider=DeterministicProvider())
        with TestClient(app) as client:
            sign_in(client, "demo-author", accounts["author"])
            report = check(client.get("/v1/reports?status=APPROVED"))[0]
            spec = dict(report_id=report["report_id"], version=report["version"], template="custom")
            preview = check(client.post("/v1/studio/preview", json=spec))
            assert preview["kpis"]["occupancy"] == round(343 / 480 * 100, 2)
            assert preview["kpis"]["completeness"] == 100
            names = {"xlsx": "GOTHI_Executive_Performance_Report.xlsx", "pdf": "GOTHI_Executive_Performance_Report_AR.pdf",
                     "pptx": "GOTHI_Executive_Presentation_AR.pptx", "svg": "GOTHI_Executive_Infographic.svg",
                     "png": "GOTHI_Executive_Infographic.png"}
            for fmt, filename in names.items():
                job = check(client.post("/v1/studio/jobs", json={**spec, "format": fmt}), 201)
                url = "/v1/studio/jobs/" + job["id"]
                check(client.post(url + "/generate"))
                response = client.get(url + "/download")
                response.raise_for_status()
                (output / filename).write_bytes(response.content)
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = str(sock.getsockname()[1])
        node = shutil.which("node")
        env = {**os.environ, "GOTHI_API_PORT": port}
        serve(stack, [sys.executable, "-m", "scripts.executive_demo", "serve", str(root), "--port", port],
              env, f"http://127.0.0.1:{port}/health")
        site = Path(tmp) / "site"
        shutil.copytree(ROOT / "frontend/dist", site / "dist")
        marker = token_urlsafe(24) + ".txt"
        (site / "dist" / marker).write_text(marker)
        serve(stack, [node, "frontend/node_modules/vite/bin/vite.js", "preview", str(site), "--config",
                      "frontend/vite.config.ts", "--port", "4173", "--strictPort"], env, "http://127.0.0.1:4173/" + marker)
        from urllib.request import urlopen
        with urlopen("http://127.0.0.1:4173/" + marker, timeout=5) as response:
            assert response.read().decode() == marker
        subprocess.run([node, "frontend/qa/studio.mjs"], check=True, cwd=ROOT, timeout=150,
                       env={**env, "QA_BROWSER": args.browser, "QA_OUTPUT": str(output), "QA_SECRET": accounts["executive"]})


if __name__ == "__main__":
    main()
