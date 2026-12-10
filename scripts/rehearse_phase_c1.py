"""Phase C1 Critical Care vertical slice real-browser 4-viewport acceptance harness (synthetic data only)."""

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
from tests.test_critical_care_phase_c1 import GOLDEN_PATH, _build_master_from_golden
from tests.test_institutional_phase_b import XLSX_MIME, _build_cc_analysis_workbook


def seed_phase_c1_workspace(
    db_path: Path,
    admin_password: str,
    analyst_password: str,
    reviewer_password: str,
    executive_password: str,
) -> dict[str, object]:
    """Seed a complete Phase C1 synthetic Critical Care workflow with golden oracle parity."""
    golden = json.loads(GOLDEN_PATH.read_text(encoding="utf-8"))
    env_backup = {k: os.environ.get(k) for k in ("GOTHI_BOOTSTRAP_ADMIN", "GOTHI_BOOTSTRAP_PASSWORD")}
    os.environ["GOTHI_BOOTSTRAP_ADMIN"] = "demo-admin"
    os.environ["GOTHI_BOOTSTRAP_PASSWORD"] = admin_password
    try:
        app = create_app(db_path, provider=DeterministicProvider())
        with TestClient(app) as admin, TestClient(app) as analyst, TestClient(app) as reviewer:
            sign_in(admin, "demo-admin", admin_password)

            users: dict[str, dict] = {}
            for role, secret in (
                ("analyst", analyst_password),
                ("reviewer", reviewer_password),
                ("executive", executive_password),
            ):
                users[role] = check(
                    admin.post(
                        "/v1/governance/users",
                        json={"username": f"demo-{role}", "password": secret, "role": role},
                    ),
                    201,
                )

            fac_ids: dict[str, str] = {}
            for fac in golden["synthetic_facilities"]:
                created = check(
                    admin.post(
                        "/v2/facilities",
                        json={
                            "facility_code": fac["facility_code"],
                            "name_ar": fac["name_ar"][:31],
                            "name_en": fac["name_en"],
                            "facility_type": "teaching_hospital",
                            "verification_status": "synthetic_fixture",
                        },
                    ),
                    201,
                )
                fac_ids[fac["facility_code"]] = created["id"]

            all_fids = list(fac_ids.values())
            for u in users.values():
                check(admin.put(f"/v2/grants/{u['id']}", json={"facility_ids": all_fids}), 200)

            check(admin.post("/v2/periods", json={"period_key": "2026-09"}), 201)
            check(admin.post("/v2/periods", json={"period_key": "2026-10"}), 201)

            sign_in(analyst, "demo-analyst", analyst_password)
            sign_in(reviewer, "demo-reviewer", reviewer_password)

            wb_sep = _build_master_from_golden(golden, scale_treatment_days=0.90)
            wb_oct = _build_master_from_golden(golden, scale_treatment_days=1.0)
            wb_cc_conflict = _build_cc_analysis_workbook(
                [
                    ["اكتوبر", 31, "SYN-HOSP-NORTH", "مركزة", "رعاية عامة", 10, 2, 12, 20, 8, 0, 40, 30, 5, 35, 240],
                    ["اكتوبر", 31, "SYN-HOSP-NORTH", "مركزة", "رعاية قسطرة القلب", 6, 0, 8, 16, 4, 3, 31, 25, 3, 28, 190],
                    ["اكتوبر", 31, "SYN-HOSP-NORTH", "مركزة", "إجمالي الوحدة", 16, 2, 20, 36, 12, 3, 71, 55, 8, 63, 430],
                ]
            )

            check(
                analyst.post(
                    "/v2/documents/register",
                    content=wb_sep,
                    headers={
                        "Content-Type": XLSX_MIME,
                        "X-Gothi-Institutional-Import": json.dumps(
                            {
                                "period_key": "2026-09",
                                "logical_key": "2026-09:master",
                                "data_classification": "synthetic_demonstration",
                            }
                        ),
                    },
                ),
                201,
            )
            imp_oct_master = check(
                analyst.post(
                    "/v2/documents/register",
                    content=wb_oct,
                    headers={
                        "Content-Type": XLSX_MIME,
                        "X-Gothi-Institutional-Import": json.dumps(
                            {
                                "period_key": "2026-10",
                                "logical_key": "2026-10:master",
                                "data_classification": "synthetic_demonstration",
                            }
                        ),
                    },
                ),
                201,
            )
            imp_oct_cc = check(
                analyst.post(
                    "/v2/documents/register",
                    content=wb_cc_conflict,
                    headers={
                        "Content-Type": XLSX_MIME,
                        "X-Gothi-Institutional-Import": json.dumps(
                            {
                                "period_key": "2026-10",
                                "logical_key": "2026-10:cc_analysis",
                                "data_classification": "synthetic_demonstration",
                            }
                        ),
                    },
                ),
                201,
            )

            check(
                analyst.post(
                    "/v2/reconciliation/run",
                    json={
                        "period_key": "2026-10",
                        "domain_code": "critical_care",
                        "source_a_version_id": imp_oct_master["source_version_id"],
                        "source_b_version_id": imp_oct_cc["source_version_id"],
                    },
                ),
                201,
            )

            issues = check(analyst.get("/v2/reconciliation/issues?period_key=2026-10"), 200)["items"]
            for iss in issues:
                if iss["status"] not in ("RESOLVED", "SUPERSEDED"):
                    check(
                        reviewer.post(
                            f"/v2/reconciliation/issues/{iss['id']}/decide",
                            json={
                                "action": "approve",
                                "reason": "Master Statistical Workbook confirmed authoritative under REC-CC-01.",
                            },
                        ),
                        200,
                    )

            obs_urgent = check(
                analyst.post(
                    "/v2/critical-care/observations",
                    json={
                        "period_key": "2026-10",
                        "facility_id": fac_ids["SYN-HOSP-NORTH"],
                        "care_type": "intensive",
                        "specialty_code": "ICU_CARDIAC_CATH",
                        "kpi_code": "CC_OCCUPANCY_PCT",
                        "category_code": "important_urgent_observation",
                        "observed_value": 103.23,
                        "reference_value": 100.0,
                        "title_ar": "تجاوز إشغال رعاية قسطرة القلب ١٠٠٪ (١٠٣٫٢٣٪)",
                        "title_en": "Cardiac Cath ICU occupancy exceeded 100% (103.23%)",
                        "analyst_interpretation": "تتطلب القيمة الموثقة (١٩٢ يوم علاج مقابل ١٨٦ يوم سرير متاح) مراجعة سجل الإقامة المؤقتة بالمستشفى دون تقريب.",
                        "follow_up_action": "مراجعة دفتر الدخول والخروج وتحديث الطاقة المفعلة بالتنسيق مع المكتب الفني",
                        "responsible_party": "إدارة الرعايات المركزة بالمعهد",
                    },
                ),
                201,
            )
            obs_pos = check(
                analyst.post(
                    "/v2/critical-care/observations",
                    json={
                        "period_key": "2026-10",
                        "facility_id": fac_ids["SYN-HOSP-CENTRAL-A"],
                        "care_type": "intermediate",
                        "specialty_code": "IMCU_GENERAL",
                        "kpi_code": "CC_OCCUPANCY_PCT",
                        "category_code": "positive_finding",
                        "observed_value": 75.0,
                        "reference_value": 67.5,
                        "title_ar": "استقرار إشغال الرعاية المتوسطة عند ٧٥٪ مع مطابقة مكتملة",
                        "title_en": "Intermediate Care occupancy stabilized at 75.0% with full reconciliation",
                        "analyst_interpretation": "يعكس انتظام الإبلاغ واستقرار التشغيل بالرعاية المتوسطة مع إغلاق كافة فروق المطابقة REC-CC-01.",
                    },
                ),
                201,
            )
            for obs in (obs_urgent, obs_pos):
                check(
                    reviewer.post(
                        f"/v2/critical-care/observations/{obs['id']}/approve",
                        json={"comment": "Approved evidence-linked Critical Care observation."},
                    ),
                    200,
                )

            snap = check(
                analyst.post(
                    "/v2/critical-care/snapshots",
                    json={"period_key": "2026-10", "reference_period_key": "2026-09"},
                ),
                201,
            )
            approved = check(
                reviewer.post(
                    f"/v2/critical-care/snapshots/{snap['id']}/approve",
                    json={"comment": "Approved golden synthetic Phase C1 Critical Care snapshot."},
                ),
                200,
            )
            return {"snapshot_id": approved["id"], "snapshot_sha256": approved["snapshot_sha256"]}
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
    analyst_password = token_urlsafe(24)
    reviewer_password = token_urlsafe(24)
    executive_password = token_urlsafe(24)

    with TemporaryDirectory(prefix="gothi-c1-") as tmp, ExitStack() as stack:
        root = Path(tmp) / "workspace"
        root.mkdir(parents=True, exist_ok=True)
        db_path = root / "demo.sqlite3"
        meta = seed_phase_c1_workspace(
            db_path, admin_password, analyst_password, reviewer_password, executive_password
        )
        (root / "A_scope.json").write_text(json.dumps({"synthetic_only": True, **meta}), encoding="utf-8")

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
            [
                node,
                "frontend/node_modules/vite/bin/vite.js",
                "preview",
                str(site),
                "--config",
                "frontend/vite.config.ts",
                "--port",
                web_port,
                "--strictPort",
            ],
            env,
            origin,
        )

        subprocess.run(
            [node, "frontend/qa/phase_c1.mjs"],
            cwd=ROOT,
            check=True,
            timeout=240,
            env={
                **env,
                "QA_URL": origin,
                "QA_BROWSER": str(Path(args.browser).resolve()),
                "QA_OUTPUT": str(out),
                "QA_EXECUTIVE": executive_password,
                "QA_ANALYST": analyst_password,
            },
        )


if __name__ == "__main__":
    main()
