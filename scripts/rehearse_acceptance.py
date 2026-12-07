"""Phase 4 bilingual multi-viewport browser rehearsal & bilingual executive export acceptance harness."""

import argparse
from contextlib import ExitStack
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
from secrets import token_urlsafe
import shutil
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory

from fastapi.testclient import TestClient
from openpyxl import load_workbook
from pptx import Presentation

from backend.gothi.agent_provider import DeterministicProvider
from backend.gothi.api import create_app
from scripts.evaluate_sprint02 import check, sign_in
from scripts.rehearse_ui import ROOT, prepare, serve


def verify_exports(app, author_password: str, export_dir: Path) -> dict:
    export_dir.mkdir(parents=True, exist_ok=True)
    report_summary: dict = {"expected_occupancy_pct": round(343 / 480 * 100, 2), "expected_bed_days": 480, "expected_occupied": 343, "artifacts": []}

    with TestClient(app) as client:
        sign_in(client, "demo-author", author_password)
        report = check(client.get("/v1/reports?status=APPROVED"))[0]
        base_spec = {
            "report_id": report["report_id"],
            "version": report["version"],
            "template": "custom",
            "sections": ["performance", "geography", "facilities", "trend", "quality", "approvals", "evidence", "dictionary", "comparison", "source"],
        }
        for lang in ("ar", "en"):
            tag = lang.upper()
            preview = check(client.post("/v1/studio/preview", json={**base_spec, "language": lang}))
            assert preview["kpis"]["occupancy"] == 71.46
            assert preview["kpis"]["available"] == 480
            assert preview["kpis"]["occupied"] == 343
            assert preview["kpis"]["completeness"] == 100.0

            files = {
                "xlsx": f"GOTHI_Executive_Performance_Report_{tag}.xlsx",
                "pdf": f"GOTHI_Executive_Performance_Report_{tag}.pdf",
                "pptx": f"GOTHI_Executive_Presentation_{tag}.pptx",
                "svg": f"GOTHI_Executive_Infographic_{tag}.svg",
                "png": f"GOTHI_Executive_Infographic_{tag}.png",
            }
            for fmt, filename in files.items():
                job = check(client.post("/v1/studio/jobs", json={**base_spec, "language": lang, "format": fmt}), 201)
                url = "/v1/studio/jobs/" + job["id"]
                done = check(client.post(url + "/generate"))
                resp = client.get(url + "/download")
                resp.raise_for_status()
                assert sha256(resp.content).hexdigest() == done["sha256"]
                out_path = export_dir / filename
                out_path.write_bytes(resp.content)

                entry = {"language": lang, "format": fmt, "file": filename, "bytes": len(resp.content), "sha256": done["sha256"]}
                if fmt == "xlsx":
                    wb = load_workbook(BytesIO(resp.content))
                    entry["sheets"] = wb.sheetnames
                    entry["rtl"] = bool(wb["Executive Dashboard"].sheet_view.rightToLeft)
                    entry["charts_on_dashboard"] = len(wb["Executive Dashboard"]._charts)
                    assert entry["rtl"] == (lang == "ar")
                    assert any(71.46 in row for row in wb["KPI Summary"].values)
                    assert "Performance Scorecard" in wb.sheetnames
                elif fmt == "pptx":
                    deck = Presentation(BytesIO(resp.content))
                    entry["slides"] = len(deck.slides)
                    entry["charts"] = sum(1 for sl in deck.slides for sh in sl.shapes if sh.has_chart)
                    entry["tables"] = sum(1 for sl in deck.slides for sh in sl.shapes if sh.has_table)
                    entry["notes_count"] = sum(1 for sl in deck.slides if sl.has_notes_slide and sl.notes_slide.notes_text_frame.text.strip())
                    assert entry["charts"] >= 1
                    assert entry["notes_count"] == entry["slides"]
                elif fmt == "pdf":
                    assert resp.content.startswith(b"%PDF")
                elif fmt == "svg":
                    assert b"<svg" in resp.content
                elif fmt == "png":
                    assert resp.content.startswith(b"\x89PNG")
                report_summary["artifacts"].append(entry)

    (export_dir / "export_acceptance_report.json").write_text(json.dumps(report_summary, indent=2), encoding="utf-8")
    return report_summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--browser", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    accounts = {role: token_urlsafe(28) for role in ("author", "reviewer", "executive")}

    with TemporaryDirectory(prefix="gothi-accept-") as tmp, ExitStack() as stack:
        root = Path(tmp) / "exercise"
        prepare(root, accounts)
        app = create_app(root / "demo.sqlite3", provider=DeterministicProvider())
        export_summary = verify_exports(app, accounts["author"], out / "exports")

        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            api_port = str(sock.getsockname()[1])

        web_port = None
        for candidate in (4173, 5173, 8011):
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
        serve(stack, [sys.executable, "-m", "scripts.executive_demo", "serve", str(root), "--port", api_port],
              env, f"http://127.0.0.1:{api_port}/health")
        site = Path(tmp) / "site"
        shutil.copytree(ROOT / "frontend/dist", site / "dist")
        origin = f"http://127.0.0.1:{web_port}"
        serve(stack, [node, "frontend/node_modules/vite/bin/vite.js", "preview", str(site), "--config",
                      "frontend/vite.config.ts", "--port", web_port, "--strictPort"], env, origin)

        subprocess.run(
            [node, "frontend/qa/acceptance.mjs"],
            cwd=ROOT,
            check=True,
            timeout=300,
            env={
                **env,
                "QA_URL": origin,
                "QA_BROWSER": str(Path(args.browser).resolve()),
                "QA_OUTPUT": str(out / "screenshots"),
                "QA_EXECUTIVE": accounts["executive"],
                "QA_AUTHOR": accounts["author"],
            },
        )
        print(json.dumps({"exports_verified": len(export_summary["artifacts"]), "output": str(out)}))


if __name__ == "__main__":
    main()
