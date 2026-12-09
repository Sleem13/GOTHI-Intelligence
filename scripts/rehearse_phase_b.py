"""Phase B real-browser bilingual rehearsal capturing synthetic Institutional Data Hub screenshots."""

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
from scripts.rehearse_ui import ROOT, serve
from tests.test_institutional_phase_b import XLSX_MIME, _build_cc_analysis_workbook, _build_master_workbook


def seed_phase_b_synthetic_workspace(db_path: Path, admin_password: str) -> None:
    """Populate a fresh SQLite v5 workspace with purely fictional Phase B synthetic data."""
    env_backup = {k: os.environ.get(k) for k in ("GOTHI_BOOTSTRAP_ADMIN", "GOTHI_BOOTSTRAP_PASSWORD")}
    os.environ["GOTHI_BOOTSTRAP_ADMIN"] = "demo-admin"
    os.environ["GOTHI_BOOTSTRAP_PASSWORD"] = admin_password
    try:
        app = create_app(db_path, provider=DeterministicProvider())
        with TestClient(app) as admin:
            sign_in(admin, "demo-admin", admin_password)
            f1 = check(admin.post("/v2/facilities", json={
                "facility_code": "SYN-HOSP-NORTH",
                "name_ar": "مستشفى الشمال التجريبي",
                "name_en": "Synthetic North Hospital",
                "facility_type": "teaching_hospital",
                "verification_status": "synthetic_fixture",
            }), 201)
            check(admin.post("/v2/facilities", json={
                "facility_code": "SYN-HOSP-DELTA",
                "name_ar": "مستشفى الدلتا التجريبي",
                "name_en": "Synthetic Delta Hospital",
                "facility_type": "branch",
                "parent_facility_id": f1["id"],
                "verification_status": "synthetic_fixture",
            }), 201)
            check(admin.post("/v2/periods", json={"period_key": "2026-10"}), 201)

            wb_master = _build_master_workbook(
                sheets_spec=[{
                    "title": "مستشفى الشمال التجريبي",
                    "anchor_row": 460,
                    "rows": [
                        {"specialty_ar": "رعاية عامة", "icu_active": 10, "icu_inactive": 2, "adm_free": 4, "adm_state": 6, "adm_ins": 2, "adm_cash": 0, "adm_total": 12, "alive_total": 10, "deaths_total": 1, "treatment_days": 248},
                        {"specialty_ar": "رعاية القلب", "icu_active": 8, "icu_inactive": 0, "adm_free": 3, "adm_state": 5, "adm_ins": 2, "adm_cash": 0, "adm_total": 10, "alive_total": 9, "deaths_total": 0, "treatment_days": 210},
                    ],
                }],
                inject_missing_cache_formula=True,
            )
            wb_cc = _build_cc_analysis_workbook([
                ["اكتوبر", 31, "SYN-HOSP-NORTH", "مركزة", "رعاية عامة", 10, 2, 4, 6, 2, 0, 12, 10, 1, 11, 240],
                ["اكتوبر", 31, "SYN-HOSP-NORTH", "مركزة", "رعاية القلب", 8, 0, 3, 5, 2, 0, 10, 9, 0, 9, 210],
                ["اكتوبر", 31, "SYN-HOSP-NORTH", "مركزة", "إجمالي الوحدة", 18, 2, 7, 11, 4, 0, 22, 19, 1, 20, 450],
            ])
            meta_a = json.dumps({"period_key": "2026-10", "logical_key": "2026-10:synthetic_master", "data_classification": "synthetic_demonstration"})
            meta_b = json.dumps({"period_key": "2026-10", "logical_key": "2026-10:synthetic_cc", "data_classification": "synthetic_demonstration"})
            imp_a = check(admin.post("/v2/documents/register", content=wb_master, headers={"Content-Type": XLSX_MIME, "X-Gothi-Institutional-Import": meta_a}), 201)
            imp_b = check(admin.post("/v2/documents/register", content=wb_cc, headers={"Content-Type": XLSX_MIME, "X-Gothi-Institutional-Import": meta_b}), 201)

            recon = check(admin.post("/v2/reconciliation/run", json={
                "period_key": "2026-10",
                "domain_code": "critical_care",
                "source_a_version_id": imp_a["source_version_id"],
                "source_b_version_id": imp_b["source_version_id"],
            }), 201)
            issues = check(admin.get("/v2/reconciliation/issues?period_key=2026-10"))["items"]
            treat_issue = next(i for i in issues if i["metric_key"] == "treatment_days_total" and i["care_type"] == "intensive")
            check(admin.post(f"/v2/reconciliation/issues/{treat_issue['id']}/decide", json={
                "action": "approve",
                "reason": "Synthetic verification: Master Statistical Workbook authoritative per REC-CC-01.",
            }))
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

    with TemporaryDirectory(prefix="gothi-phase-b-") as tmp, ExitStack() as stack:
        root = Path(tmp) / "workspace"
        root.mkdir(parents=True, exist_ok=True)
        db_path = root / "demo.sqlite3"
        seed_phase_b_synthetic_workspace(db_path, admin_password)
        # Create marker expected by executive_demo serve
        (root / "A_scope.json").write_text("{}", encoding="utf-8")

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
            [node, "frontend/qa/phase_b.mjs"],
            cwd=ROOT,
            check=True,
            timeout=180,
            env={
                **env,
                "QA_URL": origin,
                "QA_BROWSER": str(Path(args.browser).resolve()),
                "QA_OUTPUT": str(out),
                "QA_ADMIN": admin_password,
            },
        )
        print(json.dumps({"status": "ok", "output": str(out)}))


if __name__ == "__main__":
    main()
