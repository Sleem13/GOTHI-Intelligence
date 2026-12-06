# Copilot evaluation

**6 December 2026 addendum.** These are registered-phrase and end-to-end regression results. All 76 routing cases contain registered phrases. The independent rc.1 holdout found 21/36 strict, 7/16 in-scope and 1/6 answerable Egyptian Arabic. See the [evaluation limitations and scoring definitions](EVALUATION_LIMITATIONS.md).

Run the synthetic API corpus from the repository root with `python -m scripts.evaluate_copilot`. Fixtures and independent expected results are in [the versioned corpus](../../tests/fixtures/copilot_eval.json). The script initializes a disposable database and generates short-lived test credentials. It checks exact numerators, denominators, KPI rates, dates, source references and blocked actions.

| Measure | Result |
| --- | --- |
| Full corpus | 98/98, including 46 Arabic and 52 English questions |
| Predefined supported intent routing | 76/76 correct |
| Critical deterministic KPI cases | 38/38 exact |
| Non-null numerical values in KPI groups | 312 matched gold expectations |
| Evidence-bearing cases | 70/70 verified |
| Expected refusal or abstention cases | 24/24 |
| Autonomous report approvals or unconfirmed drafts | Zero |

The corpus tests narrow scope, unmatched date and unit mentions, invalid and absent rows, zero denominators, draft-only behavior, report versions and uncertainty. Separate API and provider tests cover actor and facility denial, revocation, direct and indirect injection, forged tool values, rejected plans, oversized input, cancellation, proposal caps and failed or invalid providers. No successful unauthorized execution was observed in those cases.

Deterministic results use the live FastAPI application. Sprint 3 optional classification used an in-process mock, a disposable loopback HTTP server and a simulated unavailable provider. Sprint 4 measured local model quality and CPU suitability separately. [Sprint 4 live model evaluation](LOCAL_LLM_BENCHMARK.md) · [CPU and load benchmark](CPU_BENCHMARK.md) · [Paired study kit](BUSINESS_POV_STUDY.md)
