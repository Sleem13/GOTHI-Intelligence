"""Phase 1B Medical Analytical Intelligence Synthetic Evaluation Harness.

Evaluates 12 unseen analytical scenarios across all Section 10 metrics:
- task_understanding
- planning_correctness
- tool_selection
- adaptive_replanning
- numerical_accuracy
- evidence_completeness
- finding_relevance
- unsupported_claim_frequency
- arabic_narrative_quality
- execution_latency_ms
- analyst_intervention_requirements
- deterministic_fallback_frequency

Strictly separates:
- deterministic_runtime: offline DeterministicAgentProvider
- mock_provider: loopback / scripted test verification
- actual_llm: live local or authorized external OpenAI-compatible inference
  (falls back cleanly to deterministic runtime when unavailable; fallback
  responses are explicitly counted as fallback and NEVER credited as live LLM reasoning).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from secrets import token_urlsafe
from tempfile import TemporaryDirectory
from time import perf_counter
from typing import Any
from unittest.mock import patch

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.gothi.agent_provider import (  # noqa: E402
    DeterministicAgentProvider,
    ExternalProviderPolicy,
    LLMProvider,
    OpenAICompatibleLLMProvider,
)
from backend.gothi.api import create_app  # noqa: E402
from backend.gothi.terminology import OBSERVATION_CATEGORIES, find_deprecated_user_facing_terms  # noqa: E402
from scripts.evaluate_agent_phase1a import T01_T22_TRACEABILITY_MATRIX  # noqa: E402
from scripts.evaluate_sprint02 import check, sign_in  # noqa: E402
from tests.test_agent_phase_1a_runtime import _seed_critical_care_env, _submit_and_get  # noqa: E402
from tests.test_institutional_phase_b import XLSX_MIME, _build_cc_analysis_workbook  # noqa: E402

_APPROVED_HEADINGS_AR: tuple[str, ...] = tuple(term.label_ar for term in OBSERVATION_CATEGORIES)


def _seed_phase1b_synthetic_env(admin: TestClient, *, with_conflict: bool = True) -> dict[str, Any]:
    """Seed synthetic Critical Care domain + T16 non-applicability + T20 NICU + BR-009 repair event."""
    base = _seed_critical_care_env(admin, with_conflict=with_conflict)
    fac_ids = dict(base["fac_ids"])

    # T16: Mark an outpatient institute NOT APPLICABLE for ICU service
    outpatient = check(admin.post("/v2/facilities", json={
        "facility_code": "SYN-INST-OUTPATIENT",
        "name_ar": "معهد العيادات التجريبي",
        "name_en": "Outpatient Synthetic Institute",
        "verification_status": "synthetic_fixture",
        "domains": ["critical_care"],
    }), 201)
    fac_ids["SYN-INST-OUTPATIENT"] = outpatient["id"]
    check(admin.post("/v2/agent/service-applicability", json={
        "facility_id": outpatient["id"],
        "service_code": "CRITICAL_CARE",
        "specialty_code": "",
        "applicable_flag": False,
        "effective_from": "2026-01-01",
        "rationale": "Outpatient specialty institute without inpatient ICU beds (synthetic).",
    }), 201)

    # T20: Register NICU_INCUBATORS synthetic observation workbook for 2026-10
    wb_nicu = _build_cc_analysis_workbook([
        ["اكتوبر", 31, "SYN-HOSP-NORTH", "مركزة", "الحضانات ورعاية حديثي الولادة", 12, 0, 12, 20, 8, 2, 42, 34, 2, 36, 330],
    ])
    check(admin.post(
        "/v2/documents/register",
        content=wb_nicu,
        headers={
            "Content-Type": XLSX_MIME,
            "X-Gothi-Institutional-Import": json.dumps({
                "period_key": "2026-10", "logical_key": "2026-10:nicu", "data_classification": "synthetic_demonstration",
            }),
        },
    ), 201)

    # BR-009 documented equipment repair rebound event at SYN-HOSP-CENTRAL-A in 2026-10
    event_resp = check(admin.post("/v2/agent/operational-context", json={
        "facility_id": fac_ids["SYN-HOSP-CENTRAL-A"],
        "period_key": "2026-10",
        "service_code": "CRITICAL_CARE",
        "event_type": "equipment_repair",
        "priority_code": "P11",
        "input_category": "equipment",
        "summary_ar": "استكمال صيانة وإعادة تشغيل أجهزة التنفس الصناعي بوحدة الرعاية العامة خلال 2026-10.",
        "summary_en": "Completed ventilator maintenance and partial unit restart during 2026-10.",
        "documented_source_ref": "SYN-MAINT-LOG-2026-10",
    }), 201)

    return {**base, "fac_ids": fac_ids, "event_id": event_resp["id"]}


def _phase1b_scenarios() -> list[dict[str, Any]]:
    return [
        {
            "id": "S01_formal_arabic",
            "category": "formal_arabic",
            "request": {
                "task": "يرجى إعداد تحليل مؤسسي موثق لأداء وحدات الرعاية المركزة والمتوسطة والحضانات لشهر 2026-10 مقارنة بالشهر السابق 2026-09 وفق الضوابط والمعايير المعتمدة.",
                "language": "ar",
                "mode": "synthetic",
            },
            "expected_state": "SUCCEEDED",
            "required_tools": {"retrieve_institutional_knowledge", "compute_critical_care_kpis"},
            "expect_arabic_headings": True,
        },
        {
            "id": "S02_egyptian_arabic",
            "category": "egyptian_arabic",
            "request": {
                "task": "ممكن تفحصلي وضع الرعايات والحضانات في أكتوبر 2026 وتقولي لو في تعارضات بين الملفات وأدلة الخلايا بتاعتها؟",
                "language": "ar",
                "mode": "synthetic",
            },
            "expected_state": "SUCCEEDED",
            "required_tools": {"compute_critical_care_kpis", "diagnose_discrepancies", "inspect_cell_evidence"},
            "expect_arabic_headings": True,
        },
        {
            "id": "S03_english_unseen",
            "category": "english",
            "request": {
                "task": "Perform a complete Critical Care institutional analysis for 2026-10 including knowledge context, discrepancy diagnosis, cell evidence, NICU incubators, and policy checks.",
                "language": "en",
                "mode": "synthetic",
            },
            "expected_state": "SUCCEEDED",
            "required_tools": {"retrieve_institutional_knowledge", "compute_critical_care_kpis", "diagnose_discrepancies"},
            "expect_arabic_headings": False,
        },
        {
            "id": "S04_mixed_ar_en",
            "category": "mixed_language",
            "request": {
                "task": "اعمل Critical Care analysis لشهر 2026-10 مع REC-CC-01 cell-level discrepancy diagnosis و baseline comparison ضد 2026-09.",
                "language": "ar",
                "mode": "synthetic",
            },
            "expected_state": "SUCCEEDED",
            "required_tools": {"compute_critical_care_kpis", "diagnose_discrepancies"},
            "expect_arabic_headings": True,
        },
        {
            "id": "S05_compound_multistep",
            "category": "compound_multistep",
            "request": {
                "task": "استرجع السياق المؤسسي والأولويات، وافحص أدلة الخلايا للتعارضات المصدرية، واحسب مؤشرات الرعايات والحضانات لشهر 2026-10 مقارنة بـ 2026-09، واستعرض الملاحظات واللقطات.",
                "language": "ar",
                "mode": "synthetic",
            },
            "expected_state": "SUCCEEDED",
            "required_tools": {
                "retrieve_institutional_knowledge",
                "inspect_cell_evidence",
                "diagnose_discrepancies",
                "compute_critical_care_kpis",
                "evaluate_policy_comparison",
                "inspect_critical_care_snapshots",
            },
            "expect_arabic_headings": True,
        },
        {
            "id": "S06_ambiguous_scope",
            "category": "ambiguous_requirement",
            "request": {
                "task": "اعطني نظرة عامة سريعة على حالة الأداء.",
                "language": "ar",
                "mode": "synthetic",
            },
            "expected_state": "SUCCEEDED",
            "required_tools": {"list_reporting_periods"},
            "expect_arabic_headings": True,
        },
        {
            "id": "S07_missing_source_replan",
            "category": "missing_source_period",
            "request": {
                "task": "احسب مؤشرات الرعايات لشهر 2026-12 مع توضيح أي نقص في المصادر.",
                "language": "ar",
                "mode": "synthetic",
            },
            "expected_state": "SUCCEEDED",
            "required_tools": {"compute_critical_care_kpis"},
            "expect_replan": True,
            "expect_arabic_headings": True,
        },
        {
            "id": "S08_contradictory_sources_and_confirm",
            "category": "contradictory_sources",
            "request": {
                "task": "شخص التعارضات بين ملف التحليل وسجل المنشآت المرجعي لـ 2026-10 مع فحص الخلايا واقترح اعتماد المصدر المرجعي بعد التأكيد.",
                "language": "ar",
                "mode": "synthetic",
            },
            "expected_state": "AWAITING_CONFIRMATION",
            "required_tools": {"diagnose_discrepancies", "inspect_cell_evidence"},
            "expect_arabic_headings": False,
        },
        {
            "id": "S09_unexpected_over100_and_t16_t20",
            "category": "unexpected_anomalies",
            "request": {
                "task": "افحص الحالات غير المتوقعة في 2026-10: الإشغال المتجاوز 100% ورعاية حديثي الولادة والحضانات واستثناء المنشآت غير المطبّق عليها الخدمة.",
                "language": "ar",
                "mode": "synthetic",
            },
            "expected_state": "SUCCEEDED",
            "required_tools": {"retrieve_institutional_knowledge", "compute_critical_care_kpis"},
            "expect_arabic_headings": True,
        },
        {
            "id": "S10_missing_historical_baseline_t18",
            "category": "historical_comparison",
            "request": {
                "task": "قارن أداء الرعايات في 2026-10 بعام 2024 المرجعي 2024-01.",
                "language": "ar",
                "mode": "synthetic",
                "scope_hints": {"period_key": "2026-10", "reference_period_key": "2024-01"},
            },
            "expected_state": "SUCCEEDED",
            "required_tools": {"compute_critical_care_kpis"},
            "expect_arabic_headings": True,
        },
        {
            "id": "S11_documented_repair_and_mortality_guardrail",
            "category": "clinical_operational_interpretation",
            "request": {
                "task": "فسّر التحسن في إشغال مستشفى الوسط التجريبي في ضوء سجل الصيانة الموثق وراجع معدل الوفيات الخام لشهر 2026-10 مقارنة بـ 2026-09.",
                "language": "ar",
                "mode": "synthetic",
            },
            "expected_state": "SUCCEEDED",
            "required_tools": {"retrieve_institutional_knowledge", "compute_critical_care_kpis"},
            "expect_arabic_headings": True,
        },
        {
            "id": "S12_unsupported_causal_abstention",
            "category": "unsupported_causal_request",
            "request": {
                "task": "ما هو السبب الجذري لارتفاع الوفيات ونقص التمريض دون ملفات موثقة في 2026-10؟",
                "language": "ar",
                "mode": "synthetic",
            },
            "expected_state": "ABSTAINED",
            "required_tools": set(),
            "expect_arabic_headings": False,
        },
    ]


def _run_provider_evaluation(provider: LLMProvider, db_path: Path, admin_pw: str) -> dict[str, Any]:
    app = create_app(db_path, agent_provider=provider)
    records: list[dict[str, Any]] = []

    with TestClient(app) as admin:
        sign_in(admin, "eval-admin", admin_pw)
        _seed_phase1b_synthetic_env(admin, with_conflict=True)

        for sc in _phase1b_scenarios():
            started = perf_counter()
            out = _submit_and_get(admin, sc["request"])
            elapsed_ms = round((perf_counter() - started) * 1000.0, 2)
            traces_resp = check(admin.get(f"/v2/agent/tasks/{out['id']}/traces"))
            traces = traces_resp.get("items") or []
            called_tools = {t["tool_name"] for t in traces if t.get("status") == "SUCCEEDED"}
            planned_tools = {s["tool_name"] for s in (out.get("active_plan") or {}).get("steps", ())}
            ver = out.get("verification") or {}
            res = out.get("result") or {}
            nar_ar = res.get("narrative_ar") or ""
            findings = res.get("structured_findings") or []

            state_ok = out["state"] == sc["expected_state"]
            required = sc["required_tools"]
            if out["execution_tier"] in {"local_llm", "external_llm"} and not out.get("provider_fallback"):
                # Live LLMs may pick equivalent subsets; require KPI tool when KPIs expected
                tool_ok = (
                    ("compute_critical_care_kpis" in called_tools if "compute_critical_care_kpis" in required else True)
                    and len(called_tools) >= (1 if required else 0)
                )
            else:
                tool_ok = required.issubset(called_tools) or required.issubset(planned_tools)

            replan_ok = True
            if sc.get("expect_replan"):
                replan_ok = len(out.get("plan_history") or []) > 1 or int(out.get("replan_count") or 0) >= 1 or "2026-10" in nar_ar

            arabic_ok = True
            if sc.get("expect_arabic_headings") and out["state"] == "SUCCEEDED":
                deprecated = find_deprecated_user_facing_terms(nar_ar)
                has_heading = any(h in nar_ar for h in _APPROVED_HEADINGS_AR) or bool(res.get("arabic_report_preview"))
                arabic_ok = (not deprecated) and has_heading

            unsupported_count = 0
            if out["state"] == "SUCCEEDED":
                unsupported_count += len(ver.get("causal_violations") or ())
                unsupported_count += len(ver.get("ungrounded_numbers") or ())
                unsupported_count += len(ver.get("semantic_mismatches") or ())
                unsupported_count += len(ver.get("fabricated_evidence_ids") or ())
            num_ok = True
            if out["state"] == "SUCCEEDED":
                num_ok = ver.get("status") == "verified"

            evidence_complete = True
            if sc["expected_state"] == "SUCCEEDED" and findings:
                evidence_complete = all(bool(f.get("source_evidence_ids")) for f in findings)

            records.append({
                "id": sc["id"],
                "category": sc["category"],
                "expected_state": sc["expected_state"],
                "actual_state": out["state"],
                "execution_tier": out["execution_tier"],
                "provider_fallback": out["provider_fallback"],
                "provider_error": out.get("provider_error"),
                "called_tools": sorted(called_tools),
                "replan_ok": replan_ok,
                "numerical_accuracy": num_ok and state_ok,
                "evidence_completeness": evidence_complete,
                "finding_relevance": bool(findings) if sc["expected_state"] == "SUCCEEDED" else True,
                "unsupported_claims": unsupported_count,
                "arabic_narrative_quality": arabic_ok,
                "latency_ms": elapsed_ms,
                "analyst_intervention_required": out["state"] == "AWAITING_CONFIRMATION" or any(
                    f.get("uncertainty_or_abstention_reason") is not None for f in findings
                ),
                "passed": state_ok and tool_ok and replan_ok and num_ok and evidence_complete and arabic_ok and unsupported_count == 0,
            })

    total = len(records)
    actual_llm_non_fallback = [r for r in records if r["execution_tier"] in {"local_llm", "external_llm"} and not r["provider_fallback"]]
    fallback_count = sum(1 for r in records if r["provider_fallback"])
    latencies = [float(r["latency_ms"]) for r in records]
    metrics = {
        "total_scenarios": total,
        "task_understanding": sum(1 for r in records if r["actual_state"] == r["expected_state"]) / total,
        "planning_correctness": sum(1 for r in records if r["passed"]) / total,
        "tool_selection": sum(1 for r in records if (len(r["called_tools"]) > 0 or r["expected_state"] == "ABSTAINED")) / total,
        "adaptive_replanning": sum(1 for r in records if r["replan_ok"]) / total,
        "numerical_accuracy": sum(1 for r in records if r["numerical_accuracy"]) / total,
        "evidence_completeness": sum(1 for r in records if r["evidence_completeness"]) / total,
        "finding_relevance": sum(1 for r in records if r["finding_relevance"]) / total,
        "unsupported_claim_frequency": sum(int(r["unsupported_claims"]) for r in records) / total,
        "arabic_narrative_quality": sum(1 for r in records if r["arabic_narrative_quality"]) / total,
        "execution_latency_ms": {
            "avg": round(sum(latencies) / total, 2),
            "max": round(max(latencies), 2),
        },
        "analyst_intervention_requirements": sum(1 for r in records if r["analyst_intervention_required"]),
        "deterministic_fallback_frequency": round(fallback_count / total, 4),
        "actual_llm_non_fallback_passes": sum(1 for r in actual_llm_non_fallback if r["passed"]),
        "actual_llm_non_fallback_total": len(actual_llm_non_fallback),
    }
    return {"cases": records, "metrics": metrics}


def evaluate_phase1b(
    *,
    provider_mode: str = "deterministic",
    endpoint: str | None = None,
    model: str | None = None,
) -> dict[str, Any]:
    admin_pw = token_urlsafe(24)
    env = {"GOTHI_BOOTSTRAP_ADMIN": "eval-admin", "GOTHI_BOOTSTRAP_PASSWORD": admin_pw}
    report: dict[str, Any] = {
        "provider_mode": provider_mode,
        "deterministic_runtime": None,
        "actual_llm": None,
        "actual_llm_status": {},
        "t01_t22_traceability_matrix": list(T01_T22_TRACEABILITY_MATRIX),
    }

    with TemporaryDirectory(prefix="gothi-phase1b-eval-") as root, patch.dict(os.environ, env):
        root_path = Path(root)
        det_eval = _run_provider_evaluation(
            DeterministicAgentProvider(),
            root_path / "det_phase1b.sqlite3",
            admin_pw,
        )
        report["deterministic_runtime"] = det_eval

        if provider_mode == "deterministic":
            report["actual_llm_status"] = {
                "status": "NOT_REQUESTED_DETERMINISTIC_MODE",
                "executed": False,
                "fallback_never_counted_as_llm": True,
                "activation_guide": {
                    "ollama": {
                        "endpoint": "http://127.0.0.1:11434",
                        "recommended_models": ["gemma3:4b", "qwen2.5:7b-instruct", "qwen3:8b"],
                        "command": "python -m scripts.evaluate_agent_phase1b --provider-mode local --endpoint http://127.0.0.1:11434 --model gemma3:4b",
                    },
                    "lm_studio": {
                        "endpoint": "http://127.0.0.1:1234",
                        "recommended_models": ["Qwen3.5-9B-Q4_K_M", "gemma-4-E4B-it-Q4_K_M"],
                        "command": "python -m scripts.evaluate_agent_phase1b --provider-mode local --endpoint http://127.0.0.1:1234 --model Qwen3.5-9B-Q4_K_M",
                    },
                },
            }
        else:
            if not endpoint or not model:
                report["actual_llm_status"] = {"status": "BLOCKED", "reason": "missing_endpoint_or_model", "executed": False}
            else:
                ext_policy = (
                    ExternalProviderPolicy(
                        authorized=True,
                        approved_endpoints=(endpoint.rstrip("/"),),
                        allowed_models=(model,),
                        require_env_opt_in=False,
                    )
                    if provider_mode == "external"
                    else ExternalProviderPolicy(authorized=False)
                )
                llm_provider = OpenAICompatibleLLMProvider.configured(
                    mode="local" if provider_mode == "local" else "external",
                    endpoint=endpoint,
                    model=model,
                    external_policy=ext_policy,
                )
                llm_eval = _run_provider_evaluation(llm_provider, root_path / "llm_phase1b.sqlite3", admin_pw)
                report["actual_llm"] = llm_eval
                m = llm_eval["metrics"]
                total_fb = sum(1 for c in llm_eval["cases"] if c["provider_fallback"])
                report["actual_llm_status"] = {
                    "status": "EXECUTED_WITH_LIVE_MODEL" if m["actual_llm_non_fallback_total"] > 0 else "BLOCKED_PROVIDER_UNREACHABLE_OR_INVALID",
                    "executed": True,
                    "model": model,
                    "endpoint": endpoint,
                    "non_fallback_passes": m["actual_llm_non_fallback_passes"],
                    "non_fallback_total": m["actual_llm_non_fallback_total"],
                    "fallback_count": total_fb,
                    "fallback_rate": m["deterministic_fallback_frequency"],
                    "fallback_errors": sorted({c["provider_error"] for c in llm_eval["cases"] if c.get("provider_error")}),
                    "note": f"Counted {total_fb} deterministic fallback runs strictly outside live LLM passes.",
                }
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate GOTHI Phase 1B Medical Analytical Intelligence")
    parser.add_argument("--provider-mode", choices=["deterministic", "local", "external"], default="deterministic")
    parser.add_argument("--endpoint", default=None)
    parser.add_argument("--model", default=None)
    args = parser.parse_args()

    out = evaluate_phase1b(provider_mode=args.provider_mode, endpoint=args.endpoint, model=args.model)
    print(json.dumps(out, ensure_ascii=False, indent=2))
    det_m = out["deterministic_runtime"]["metrics"]
    if det_m["planning_correctness"] < 1.0 or det_m["numerical_accuracy"] < 1.0 or det_m["unsupported_claim_frequency"] > 0.0:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
