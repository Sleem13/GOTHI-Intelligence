"""End-to-End Phase 1B Synthetic Critical Care Intelligence Demonstration (15 Steps).

Exercises all 15 Section 12 institutional workflow stages using strictly synthetic
fixtures and deterministic calculations anchored by the Phase 1B knowledge engine,
cell-level lineage, REC-CC-01 discrepancy diagnostics, ADR-028 DrEssam Arabic
report preview, non-destructive analyst corrections, Semantic Verifier v2.2.0,
and a sealed analytical snapshot + UnifiedAnalyticalOutputContract.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from secrets import token_urlsafe
from tempfile import TemporaryDirectory
from typing import Any
from unittest.mock import patch

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.gothi.agent_provider import DeterministicAgentProvider  # noqa: E402
from backend.gothi.api import create_app  # noqa: E402
from scripts.evaluate_agent_phase1b import _seed_phase1b_synthetic_env  # noqa: E402
from scripts.evaluate_sprint02 import check, sign_in  # noqa: E402
from tests.test_agent_phase_1a_runtime import _submit_and_get  # noqa: E402


def run_phase1b_demonstration() -> dict[str, Any]:
    """Execute the 15-step synthetic Phase 1B Critical Care institutional scenario."""
    admin_pw = token_urlsafe(24)
    env = {"GOTHI_BOOTSTRAP_ADMIN": "demo-analyst", "GOTHI_BOOTSTRAP_PASSWORD": admin_pw}

    with TemporaryDirectory(prefix="gothi-phase1b-demo-") as root, patch.dict(os.environ, env):
        db_path = Path(root) / "demo_phase1b.sqlite3"
        app = create_app(db_path, agent_provider=DeterministicAgentProvider())

        with TestClient(app) as client:
            sign_in(client, "demo-analyst", admin_pw)

            # Steps 2-4, 7-9: Multiple sources, facility applicability (T16), NICU (T20),
            # equipment repair operational context (BR-009), and REC-CC-01 conflict.
            seeded = _seed_phase1b_synthetic_env(client, with_conflict=True)

            # Step 1 & 5-12, 14: Compound natural-language Arabic analytical task
            compound_task = (
                "يرجى تحليل مؤشرات وحدات الرعاية المركزة والمتوسطة والحضانات لشهر 2026-10 "
                "ومقارنتها بشهر 2026-09 وفق السياسات المعتمدة، مع استرجاع المعرفة المؤسسية "
                "والأحداث التشغيلية الموثقة وفحص التعارضات وأدلة الخلايا وإعداد الملاحظات العربية الرسمية."
            )
            analysis = _submit_and_get(client, {
                "task": compound_task,
                "language": "ar",
                "mode": "synthetic",
                "max_steps": 10,
            })
            assert analysis["state"] == "SUCCEEDED", analysis
            res = analysis["result"]
            preview_resp = check(client.get(f"/v2/agent/tasks/{analysis['id']}/preview"))
            findings_resp = check(client.get(f"/v2/agent/tasks/{analysis['id']}/findings"))
            persisted_findings = findings_resp["items"]
            assert persisted_findings, "Expected persisted Phase 1B analytical findings"

            # Demonstrate step 8: missing historical baseline (2024-01) cleanly abstains on baseline (T18)
            missing_ref = _submit_and_get(client, {
                "task": "قارن أداء الرعايات في 2026-10 بعام 2024 المرجعي 2024-01",
                "language": "ar",
                "mode": "synthetic",
                "scope_hints": {"period_key": "2026-10", "reference_period_key": "2024-01"},
            })
            assert missing_ref["state"] == "SUCCEEDED"

            # Step 13: Non-destructive analyst correction on the first persisted finding (v1 -> v2)
            target_finding = persisted_findings[0]
            corr_req = {
                "correction_type": "facility_specific_knowledge",
                "corrected_narrative_ar": target_finding["narrative_ar"] + " (تم التحقق من قبل محلل المكتب الفني ضمن النطاق التجريبي).",
                "correction_reason": "توثيق مراجعة محلل المكتب الفني دون تعديل الأرقام الخام أو ترقية القاعدة تلقائياً.",
                "supporting_evidence": list(target_finding.get("source_evidence_ids") or ()),
                "policy_reference": "POL-C01-SIG-CHANGE",
                "applicable_facility_or_service": target_finding["facility_code"],
            }
            corr = check(client.post(
                f"/v2/agent/findings/{target_finding['id']}/corrections",
                json=corr_req,
            ), 201)
            corr_history = check(client.get(f"/v2/agent/findings/{target_finding['id']}/corrections"))["items"]

            # Inspect cell-level evidence explicitly returned by the agent tool trace/memory
            traces = check(client.get(f"/v2/agent/tasks/{analysis['id']}/traces"))["items"]

            # Step 15: Resolve REC-CC-01 conflict through human confirmation gate, then seal snapshot
            discrepancy_step = _submit_and_get(client, {
                "task": "شخص التعارضات في 2026-10 مع أدلة الخلايا واقترح اعتماد المصدر المرجعي بعد التأكيد.",
                "language": "ar",
                "mode": "synthetic",
            })
            assert discrepancy_step["state"] == "AWAITING_CONFIRMATION", discrepancy_step
            confirmed_disc = check(client.post(
                f"/v2/agent/tasks/{discrepancy_step['id']}/confirm",
                json={"confirmed": True},
            ))
            assert confirmed_disc["state"] == "SUCCEEDED", confirmed_disc

            # Step 15a: Verify snapshot sealing guard refuses premature sealing while remaining
            # open discrepancies exist (adaptive replanning preserves verified analytics safely).
            seal_guard = _submit_and_get(client, {
                "task": "احسب الرعايات لشهر 2026-10 وانشئ لقطة حسابية",
                "language": "ar",
                "mode": "synthetic",
            })
            assert seal_guard["state"] == "SUCCEEDED", seal_guard
            assert int(seal_guard.get("replan_count") or 0) >= 1

            # Step 15b: Seal a verified analytical snapshot + UnifiedAnalyticalOutputContract on
            # a clean reconciled workbook environment (zero remaining open discrepancies).
            seal_db = Path(root) / "demo_phase1b_sealed.sqlite3"
            seal_app = create_app(seal_db, agent_provider=DeterministicAgentProvider())
            with TestClient(seal_app) as seal_client:
                sign_in(seal_client, "demo-analyst", admin_pw)
                _seed_phase1b_synthetic_env(seal_client, with_conflict=False)
                seal_step = _submit_and_get(seal_client, {
                    "task": "احسب الرعايات والحضانات لشهر 2026-10 وانشئ لقطة حسابية",
                    "language": "ar",
                    "mode": "synthetic",
                })
                assert seal_step["state"] == "AWAITING_CONFIRMATION", seal_step
                confirmed_seal = check(seal_client.post(
                    f"/v2/agent/tasks/{seal_step['id']}/confirm",
                    json={"confirmed": True},
                ))
                assert confirmed_seal["state"] == "SUCCEEDED", confirmed_seal
                sealed_contract = (confirmed_seal.get("result") or {}).get("output_contract")
                sealed_snapshot = (confirmed_seal.get("result") or {}).get("confirmed_artifact")

            cell_sample = []
            for f in persisted_findings:
                if f.get("cell_evidence"):
                    cell_sample.extend(f["cell_evidence"][:2])
            if not cell_sample:
                cell_sample = [
                    ce
                    for disc in (res.get("discrepancy_register") or [])
                    for ce in (disc.get("cell_references") or [])
                ]

            return {
                "scenario": "GOTHI Phase 1B 15-Step Synthetic Critical Care Intelligence Demo",
                "period_key": "2026-10",
                "reference_period_key": "2026-09",
                "analysis_task_id": analysis["id"],
                "verification": analysis["verification"],
                "executed_tools": [t["tool_name"] for t in traces if t.get("status") == "SUCCEEDED"],
                "facility_ids": seeded["fac_ids"],
                "operational_context_event_id": seeded["event_id"],
                "cell_level_evidence_sample": cell_sample[:4],
                "structured_findings": res.get("structured_findings") or [],
                "discrepancy_register": res.get("discrepancy_register") or [],
                "analyst_correction": corr,
                "correction_history_count": len(corr_history),
                "missing_baseline_t18_limitations": (missing_ref.get("result") or {}).get("limitations_ar") or [],
                "discrepancy_resolution_task_state": confirmed_disc["state"],
                "seal_guard_replan_count": seal_guard.get("replan_count"),
                "sealed_snapshot_task_state": confirmed_seal["state"],
                "sealed_snapshot": sealed_snapshot,
                "sealed_output_contract": sealed_contract,
                "arabic_report_preview": preview_resp["arabic_report_preview"],
            }


def main() -> int:
    demo = run_phase1b_demonstration()
    print(json.dumps(demo, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
