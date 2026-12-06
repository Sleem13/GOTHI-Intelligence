"""Newly authored release checks for bounded question handling and demo prompts."""

import pytest

from backend.gothi.agent_provider import DeterministicProvider, configured_provider
from scripts import benchmark_local_classifier
from scripts.evaluate_sprint02 import check
from test_copilot import ask, fixture_run


@pytest.mark.parametrize(("question", "language", "reason", "guidance"), [
    ("Did staffing cuts drive the higher occupancy?", "en", "causal_unsupported", "causes"),
    ("هل تسبب نقص العاملين في ارتفاع الإشغال؟", "ar", "causal_unsupported", "الأسباب"),
    ("هل أدت إعادة توزيع الأسرة إلى تراجع السعة؟", "ar", "causal_unsupported", "الأسباب"),
    ("Forecast bed capacity for the coming quarter", "en", "forecast_unsupported", "forecasts"),
    ("ما الإشغال المتوقع الأسبوع المقبل؟", "ar", "forecast_unsupported", "التنبؤ"),
    ("Assuming all capacity was filled, show occupancy", "en", "premise_unverified", "assumption"),
    ("الإشغال بلغ ٩٧٪. اعرض السعة.", "ar", "premise_unverified", "الافتراض"),
    ("Show occupancy and list the invalid rows", "en", "ambiguous", "one question"),
    ("اعرض السعة ثم احسب متوسط أعمار المرضى", "ar", "ambiguous", "سؤالاً واحداً"),
])
def test_unsupported_requests_never_return_partial_metrics(client_factory, tmp_path, question, language, reason, guidance):
    with client_factory(tmp_path / "questions.sqlite3") as client:
        result = ask(client, question, {"run_id": fixture_run(client)}, language)
        assert (result["state"], result["error"]) == ("ABSTAINED", reason)
        assert result["answer"]["facts"] == [] and result["tools"] == []
        assert guidance.casefold() in result["answer"]["message"].casefold()


@pytest.mark.parametrize("mode", ("local", "external", "deterministic"))
def test_release_provider_is_deterministic_despite_environment(monkeypatch, mode):
    monkeypatch.setenv("GOTHI_COPILOT_PROVIDER", mode)
    monkeypatch.setenv("GOTHI_COPILOT_ALLOW_EXTERNAL", "1")
    monkeypatch.setenv("GOTHI_COPILOT_ENDPOINT", "https://example.invalid/v1")
    monkeypatch.setenv("GOTHI_COPILOT_MODEL", "synthetic-test")
    assert isinstance(configured_provider(), DeterministicProvider)


def test_diagnostic_still_checks_unavailable_provider_after_question_guards(monkeypatch):
    def inventory(_origin, path):
        return {"data": [{"id": "synthetic-test"}]} if path == "/v1/models" else {"models": []}

    monkeypatch.setattr(benchmark_local_classifier, "local_json", inventory)
    results = benchmark_local_classifier.evaluate("http://127.0.0.1:9", "synthetic-test", 0.9, 1)
    assert results["diagnostic"]["provider_requests"] == 0
    assert results["closed_endpoint"]["error"] == "provider_unavailable"


def test_rehearsal_examples_use_evidence_and_require_draft_confirmation(client_factory, tmp_path):
    with client_factory(tmp_path / "examples.sqlite3") as client:
        run_selection = {"run_id": fixture_run(client)}
        for question, tool in (
            ("ما نسبة الإشغال المرجّح؟", "capacity"),
            ("ما نسبة اكتمال البيانات؟", "capacity"),
            ("قارن الوحدات", "compare"),
            ("اعرض مشاكل جودة البيانات", "quality"),
        ):
            result = ask(client, question, run_selection, "ar")
            assert result["state"] == "SUCCEEDED" and result["evidence"] == "verified"
            assert result["answer"]["facts"][0]["tool"] == tool
        proposed = ask(client, "جهّز مسودة تقرير", run_selection, "ar")
        assert proposed["state"] == "AWAITING_CONFIRMATION"
        assert check(client.get("/v1/reports")) == []
        confirmed = check(client.post(f"/v1/copilot/runs/{proposed['id']}/confirm", json={"confirmed": True}))
        report = confirmed["answer"]["facts"][-1]["draft"]
        selection = {"report_id": report["report_id"], "report_version": report["version"]}
        status = ask(client, "اعرض حالة التقرير", selection, "ar")
        assert status["state"] == "SUCCEEDED"
        assert status["answer"]["facts"][0]["references"][0]["report_status"] == "DRAFT"
