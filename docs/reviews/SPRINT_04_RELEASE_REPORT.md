# Sprint 4 release candidate v0.1.0-rc.1

**6 December 2026 addendum.** The original test counts below describe registered-phrase and end-to-end regression. The Gemma measurement describes an experimental transport call without the question, and supports no language classification conclusion. The [rc.2 report](FINAL_RELEASE_REPORT.md) records the independent holdout and remediations.

**Local synthetic PoV: PASS. Institutional pilot: NO-GO.** Recommend the proposed candidate for draft review and a facilitated local synthetic study. Stable release requires final owner acceptance and independent audit review.

## Integration

Owner sign-off recorded in [Sprint 3 PR #2](https://github.com/Sleem13/GOTHI-Intelligence/pull/2) for exact approved head `f1e6957b4f2b052c9f001d4217d01f4037082521`. The history-preserving merge into develop produced `9c444e96e57808846f53067cf159ff0ebb36e622`. Its tree matches the approved head and integrated checks passed. [Integrated Sprint 3 CI](https://github.com/Sleem13/GOTHI-Intelligence/actions/runs/47541469914)

The owner confirmed intentional public visibility and authorized sanitized Sprint 4 publication under the standing policy. The candidate uses `feature/sprint-04-executive-pov` and targets `develop` for draft review. Consult the commit and GitHub checks on that branch for the exact published head. The default branch remains `main` at `1570acc8da5793a6e9fca977d8cdfd64e7e497f0`. [Candidate branch](https://github.com/Sleem13/GOTHI-Intelligence/tree/feature/sprint-04-executive-pov) · [Candidate CI](https://github.com/Sleem13/GOTHI-Intelligence/actions?query=branch%3Afeature%2Fsprint-04-executive-pov) · [Owner policy](../../AGENTS.md)

The public preflight reviewed reachable file history, commit metadata, the synthetic evaluation corpus and generators, generated-evidence exclusions, and nine application screenshots. The three unpublished implementation commits were recreated with the GitHub no-reply identity and their original trees. Earlier remote history was preserved. The workflow runs checks and dependency audits using read-only permissions.

## Local evidence

| Command or check | Result |
| --- | --- |
| `python -m pip check`; `python -m pytest -q` | Environment consistent; 62 passed, 0 failed. |
| `npm --prefix frontend run lint`; `npm --prefix frontend run typecheck` | Passed. |
| `npm --prefix frontend run test`; `npm --prefix frontend run build` | 11 passed across four files; production build passed. |
| `python -m pip_audit -r constraints.txt --no-deps --disable-pip`; `npm --prefix frontend audit --audit-level=low` | Zero known vulnerabilities reported. |
| `python -m scripts.evaluate_copilot` | 98/98, including 38/38 numeric checks, 70/70 evidence-bearing cases, 24/24 expected negatives. |
| `python -m scripts.pov_study generate <dir> --participants 8 --seed 42`; `python -m scripts.pov_study analyze <dir>/results.csv` | 16 arms, 8 planned pairs, 0 completions. No human outcomes. |
| Browser walkthrough (Windows) | Raw and corrected imports, approved Arabic dashboard, PDF download, Copilot grounding and abstention, separate approval, role-scoped history and mobile evidence layout. |
| `python -m scripts.benchmark_executive_pov --repetitions 10` | Passed supported authenticated API workflow and restore oracle. |

Raw A has 9/12 valid unit-days, weighted occupancy 246/360=68.33% and completeness 75%. Corrected A has 12/12, 343/480=71.46%, completeness 100%. Raw B has 279/450=62% and completeness 75%; corrected B has 379/600=63.17% and completeness 100%.

## Performance and recovery

Windows 11 (build 26200), Intel i7-6600U with four logical threads, Python 3.12.10, SQLite 3.49.1. FastAPI TestClient uses the actual app and SQLite in-process. The fixture spans three facilities and four dates (12 expected observations). The timings exclude network, browser and human approval delay. `executive_workflow` times the corrected import through verified Copilot, report approval and both exports. Total process CPU was 16.625 seconds and peak working set was 174,612,480 bytes (166.5 MiB). These are process figures, including setup and exports. They do not establish capacity for production.

| Step | Samples | p50 ms | p95 ms |
| --- | ---: | ---: | ---: |
| Parse and validate | 10 | 0.908 | 5.103 |
| Compute analytics | 10 | 0.066 | 0.209 |
| Authenticated preview | 10 | 22.185 | 27.523 |
| Authenticated CSV store | 10 | 23.445 | 28.957 |
| Authenticated XLSX store | 10 | 46.553 | 57.947 |
| Copilot plus verification | 10 | 119.064 | 178.580 |
| Report proposal | 10 | 107.414 | 142.116 |
| Report snapshot | 10 | 24.508 | 53.087 |
| Reviewer approval | 10 | 22.229 | 24.097 |
| PDF export | 10 | 840.624 | 1,181.107 |
| XLSX export | 10 | 156.346 | 274.398 |
| Executive workflow | 10 | 1,543.143 | 2,076.942 |
| Accepted concurrent requests | 4 | 181.930 | 318.761 |

Eight requests offered across four workers produced four completed responses and four expected HTTP 429s, with zero unexpected errors. Concurrent completions vary with scheduling. One observation each measured online backup at 14.497 ms, reopened app check at 312.495 ms, simulated unavailable provider at 60.192 ms and restore at 23.137 ms. The restored approved report matched its evidence hash. Unauthenticated reads returned 401, executive raw reads and self-approval returned 403, and causal and simulated provider failures abstained. Separate native Windows processes verified persisted access after restart and restored fresh workspaces.

The three-facility, 90-day intake contract remains in force. The [larger Sprint 3 CPU fixtures](../evaluation/CPU_BENCHMARK.md) are internal analytics tests.

## Architecture and handover

Executive styling and interactions extend the existing React modules. Deterministic metrics, auth, governance and agent API behavior stay in FastAPI. The local release adds CLI tooling for fixtures, recovery, evaluation and study analysis. Native Windows startup was verified. Linux CI covers backend and frontend, and full interactive Linux rehearsal remains pending.

[Functional review](SPRINT_04_FUNCTIONAL_REVIEW.md) · [Security review](SPRINT_04_SECURITY_REVIEW.md) · [Acceptance matrix](SPRINT_04_ACCEPTANCE_MATRIX.md) · [Live model evaluation](../evaluation/LOCAL_LLM_BENCHMARK.md) · [Study kit](../evaluation/BUSINESS_POV_STUDY_KIT/README.md) · [Startup](../deployment/LOCAL_DEPLOYMENT.md) · [Arabic demo](../demo/EXECUTIVE_DEMO_SCRIPT_AR.md) · [Executive brief](../demo/EXECUTIVE_BRIEF_AR.md) · [Pilot readiness](../deployment/INSTITUTIONAL_PILOT_READINESS.md)
