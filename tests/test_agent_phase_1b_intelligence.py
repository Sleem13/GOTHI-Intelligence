"""Phase 1B Institutional Medical Analytical Intelligence & Discrepancy Diagnosis Tests."""

from __future__ import annotations

from pathlib import Path
from secrets import token_urlsafe

import pytest
from fastapi.testclient import TestClient

from backend.gothi.agent_contracts import UnifiedAnalyticalOutputContract
from backend.gothi.agent_provider import (
    DeterministicAgentProvider,
    LLMFindingDraft,
    LLMSynthesisResponse,
    ScriptedMockLLMProvider,
)
from backend.gothi.api import create_app
from backend.gothi.terminology import OBSERVATION_CATEGORIES, find_deprecated_user_facing_terms
from scripts.demo_phase1b_critical_care import run_phase1b_demonstration
from scripts.evaluate_agent_phase1b import _phase1b_scenarios, _seed_phase1b_synthetic_env
from scripts.evaluate_sprint02 import check, sign_in
from tests.test_agent_phase_1a_runtime import _submit_and_get


def test_phase1b_knowledge_t16_t20_cell_evidence_and_discrepancy_diagnosis(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify P1-P11 knowledge retrieval, T16 service non-applicability, T20 NICU, and REC-CC-01 cell diagnosis."""
    admin_pw = token_urlsafe(24)
    monkeypatch.setenv("GOTHI_BOOTSTRAP_ADMIN", "ph1b-admin")
    monkeypatch.setenv("GOTHI_BOOTSTRAP_PASSWORD", admin_pw)

    app = create_app(tmp_path / "phase1b_core.sqlite3", agent_provider=DeterministicAgentProvider())
    with TestClient(app) as admin:
        sign_in(admin, "ph1b-admin", admin_pw)
        seeded = _seed_phase1b_synthetic_env(admin, with_conflict=True)

        # Tool count expanded cleanly from 9 -> 13 closed typed tools
        tools_meta = check(admin.get("/v2/agent/tools"))
        tool_names = {t["name"] for t in tools_meta["tools"]}
        assert len(tools_meta["tools"]) == 13
        assert {
            "retrieve_institutional_knowledge",
            "inspect_cell_evidence",
            "diagnose_discrepancies",
            "propose_discrepancy_resolution",
        }.issubset(tool_names)

        # Compound analytical task pulling knowledge, cells, discrepancy diagnosis, KPIs, and ADR-028 Arabic preview
        out = _submit_and_get(admin, {
            "task": (
                "يرجى استرجاع المعرفة المؤسسية والأولويات وفحص التعارضات وأدلة الخلايا "
                "وحساب مؤشرات الرعاية المركزة والمتوسطة والحضانات لشهر 2026-10 مقارنة بـ 2026-09 "
                "مع توضيح الأحداث التشغيلية واستثناء المنشآت غير المطبّق عليها الخدمة وإعداد الملاحظات العربية."
            ),
            "language": "ar",
            "mode": "synthetic",
        })
        assert out["state"] == "SUCCEEDED", out
        assert out["verification"]["verifier_version"] == "2.2.0"
        assert out["verification"]["status"] == "verified"

        res = out["result"]
        assert res["data_classification"] == "synthetic_demonstration"
        assert len(res["structured_findings"]) >= 4
        assert len(res["discrepancy_register"]) >= 1

        # Verify zero deprecated terminology in terminology response or Arabic report preview
        preview = check(admin.get(f"/v2/agent/tasks/{out['id']}/preview"))
        arabic_preview = preview["arabic_report_preview"]
        assert not find_deprecated_user_facing_terms(arabic_preview)
        assert "الملاحظات الهامة والعاجلة" in arabic_preview
        assert "السجل الداخلي للتعارضات" in arabic_preview
        # T16 non-applicable outpatient institute is explicitly surfaced as excluded from deficiency alerts
        assert "SYN-INST-OUTPATIENT" in arabic_preview or "معهد العيادات التجريبي" in arabic_preview

        # T20 NICU_INCUBATORS finding + BR-009 equipment repair guard (never auto-promoted to achievement)
        findings = check(admin.get(f"/v2/agent/tasks/{out['id']}/findings"))["items"]
        assert any(f.get("specialty_code") == "NICU_INCUBATORS" for f in findings)
        assert any(f.get("facility_id") == seeded["fac_ids"]["SYN-HOSP-CENTRAL-A"] for f in findings)
        for f in findings:
            if f.get("facility_id") == seeded["fac_ids"]["SYN-HOSP-CENTRAL-A"] and f.get("documented_cause_ar"):
                assert f["analytical_classification"] != "potential_achievement"

        # Verify REC-CC-01 cell-level discrepancy diagnosis (competing 248 vs 240 treatment_days)
        disc = [
            d for d in res["discrepancy_register"]
            if d["competing_values"].get("source_a") == 248.0 and d["competing_values"].get("source_b") == 240.0
        ][0]
        assert disc["metric_key"] in {"treatment_days", "treatment_days_total"}
        assert disc["competing_values"]["source_a"] == 248.0
        assert disc["competing_values"]["source_b"] == 240.0
        assert len(disc["cell_references"]) == 2
        assert all(c.get("cell_ref") for c in disc["cell_references"])

        # Verify unified Phase 1C output contract validity
        contract = UnifiedAnalyticalOutputContract.model_validate(preview["output_contract"])
        assert contract.task_id == out["id"]
        assert len(contract.structured_findings) == len(res["structured_findings"])
        assert set(contract.official_arabic_sections.keys()) == {t.code for t in OBSERVATION_CATEGORIES}


def test_phase1b_non_destructive_discrepancy_resolution_and_analyst_corrections(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify confirmation-gated discrepancy resolution and non-destructive versioned analyst corrections."""
    admin_pw = token_urlsafe(24)
    monkeypatch.setenv("GOTHI_BOOTSTRAP_ADMIN", "corr-admin")
    monkeypatch.setenv("GOTHI_BOOTSTRAP_PASSWORD", admin_pw)

    app = create_app(tmp_path / "phase1b_corr.sqlite3", agent_provider=DeterministicAgentProvider())
    with TestClient(app) as admin:
        sign_in(admin, "corr-admin", admin_pw)
        _seed_phase1b_synthetic_env(admin, with_conflict=True)

        # Raw observations before resolution/correction
        task = _submit_and_get(admin, {
            "task": "احسب مؤشرات الرعايات والحضانات لشهر 2026-10 مع المعرفة المؤسسية والملاحظات",
            "language": "ar",
            "mode": "synthetic",
        })
        assert task["state"] == "SUCCEEDED"
        findings = check(admin.get(f"/v2/agent/tasks/{task['id']}/findings"))["items"]
        target = findings[0]
        orig_value = target["verified_value"]

        # Apply non-destructive analyst correction (v1 -> v2); never promotes to global policy
        corr = check(admin.post(f"/v2/agent/findings/{target['id']}/corrections", json={
            "correction_type": "facility_specific_knowledge",
            "corrected_priority": "P1",
            "corrected_input_category": "equipment",
            "corrected_narrative_ar": target["narrative_ar"] + " (مراجعة المكتب الفني الموثقة).",
            "correction_reason": "تحديث تصنيف الملاحظة بناءً على إفادة الوحدة دون تغيير البيانات الخام.",
            "supporting_evidence": list(target["source_evidence_ids"]),
            "policy_reference": "POL-C01-SIG-CHANGE",
        }), 201)
        assert corr["finding_version_no"] == 2
        assert corr["promotes_to_global_policy"] is False
        assert corr["original_finding"]["verified_value"] == orig_value
        assert corr["corrected_finding"]["verified_value"] == orig_value

        history = check(admin.get(f"/v2/agent/findings/{target['id']}/corrections"))["items"]
        assert len(history) == 1
        assert history[0]["id"] == corr["id"]

        # Confirmation-gated REC-CC-01 resolution preserves raw source observations intact
        with app.state.run_store.transaction() as db:
            raw_before = db.execute("SELECT COUNT(*), SUM(COALESCE(numeric_value, 0)) FROM validated_observations").fetchone()

        prop = _submit_and_get(admin, {
            "task": "شخص التعارضات في 2026-10 مع أدلة الخلايا واقترح اعتماد المصدر المرجعي بعد التأكيد.",
            "language": "ar",
            "mode": "synthetic",
        })
        assert prop["state"] == "AWAITING_CONFIRMATION"
        confirmed = check(admin.post(f"/v2/agent/tasks/{prop['id']}/confirm", json={"confirmed": True}))
        assert confirmed["state"] == "SUCCEEDED"

        with app.state.run_store.transaction() as db:
            raw_after = db.execute("SELECT COUNT(*), SUM(COALESCE(numeric_value, 0)) FROM validated_observations").fetchone()
            resolved_cnt = db.execute("SELECT COUNT(*) FROM reconciliation_issues WHERE status = 'RESOLVED'").fetchone()[0]
        assert tuple(raw_before) == tuple(raw_after)
        assert resolved_cnt >= 1


def test_phase1b_verifier_v22_guardrails_reject_negative_pct_and_unsupported_causes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify v2.2.0 blocks negative-% Arabic jargon, unsupported causal claims, and missing mortality guardrails."""
    admin_pw = token_urlsafe(24)
    monkeypatch.setenv("GOTHI_BOOTSTRAP_ADMIN", "ver-admin")
    monkeypatch.setenv("GOTHI_BOOTSTRAP_PASSWORD", admin_pw)

    from backend.gothi.agent_contracts import StructuredAnalyticalFinding
    from backend.gothi.agent_verify import verify_agent_task_result

    bad_neg_pct = ScriptedMockLLMProvider(
        model="mock-bad-arabic",
        synthesize_fn=lambda **_: LLMSynthesisResponse(
            narrative_ar="سجلت الرعاية تغيراً بنسبة -7.8% مع إشغال 79.47% ووفيات 7.8%. ضابط سياق إكلينيكي: وصفية.",
            narrative_en="Occupancy 79.47%, mortality 7.8%. Clinical context guardrail.",
            findings_draft=(),
        ),
    )
    app = create_app(tmp_path / "phase1b_ver.sqlite3", agent_provider=bad_neg_pct)
    with TestClient(app) as admin:
        sign_in(admin, "ver-admin", admin_pw)
        _seed_phase1b_synthetic_env(admin, with_conflict=False)
        res = _submit_and_get(admin, {
            "task": "حلّل مؤشرات الرعايات لشهر 2026-10",
            "language": "ar",
            "mode": "synthetic",
        })
        assert res["state"] == "FAILED"
        assert res["verification"]["status"] == "rejected"
        assert any("negative_percent_sign_prohibited_ar" in m for m in res["verification"]["semantic_mismatches"])

    # Direct Semantic Verifier v2.2.0 guardrail on StructuredAnalyticalFinding: BR-008 & negative-%
    wm = {
        "critical_care_kpis": {
            "active_period": "2026-10",
            "summary": {"weighted_occupancy_pct": 79.47, "mortality_rate_pct": 7.8, "deaths": 11},
            "source_version_ids": ["SRC-SYN-01"],
        },
        "institutional_knowledge": {"operational_context_events": []},
    }
    bad_sf = StructuredAnalyticalFinding(
        finding_id="FND-BAD-1",
        facility_code="NETWORK",
        reporting_period="2026-10",
        medical_service="CRITICAL_CARE",
        metric_id="CC_OCCUPANCY_PCT",
        verified_value="79.47",
        unit="percent",
        finding_category="important_non_urgent_observation",
        analytical_classification="activity_change",
        analytical_significance="moderate",
        institutional_priority="P1",
        relevant_operational_input="equipment",
        source_evidence_ids=("SRC-SYN-01",),
        documented_cause_ar="بسبب نقص التمريض غير الموثق",
        narrative_ar="تغير بنسبة -7.8% بإشغال 79.47% بسبب نقص التمريض.",
        narrative_en="79.47% occupancy.",
    )
    vrep = verify_agent_task_result(
        working_memory=wm,
        narrative_ar="إشغال 79.47% ووفيات 7.8%. ضابط سياق إكلينيكي: وصفية.",
        narrative_en="Occupancy 79.47%, mortality 7.8%. Clinical context guardrail.",
        findings=(),
        structured_findings=(bad_sf,),
    )
    assert vrep.status == "rejected"
    assert any("negative_percent_sign_prohibited_ar" in m for m in vrep.semantic_mismatches)
    assert any("undocumented_finding_cause" in c for c in vrep.causal_violations)


def test_phase1b_end_to_end_15_step_demo_and_12_unseen_scenarios() -> None:
    """Run the 15-step synthetic Phase 1B demonstration cleanly and verify every deliverable invariant."""
    assert len(_phase1b_scenarios()) == 12
    demo = run_phase1b_demonstration()
    assert demo["verification"]["status"] == "verified"
    assert demo["verification"]["verifier_version"] == "2.2.0"
    assert len(demo["structured_findings"]) >= 4
    assert len(demo["discrepancy_register"]) >= 1
    assert demo["analyst_correction"]["finding_version_no"] == 2
    assert demo["analyst_correction"]["promotes_to_global_policy"] is False
    assert demo["discrepancy_resolution_task_state"] == "SUCCEEDED"
    assert demo["sealed_snapshot_task_state"] == "SUCCEEDED"
    assert demo["sealed_output_contract"] is not None
    assert "الملاحظات الهامة والعاجلة" in demo["arabic_report_preview"]
    assert not find_deprecated_user_facing_terms(demo["arabic_report_preview"])
