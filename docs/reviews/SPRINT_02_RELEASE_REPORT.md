# Sprint 2 release report

Sprint 1 finalization passed on `1570acc8da5793a6e9fca977d8cdfd64e7e497f0`. Both jobs completed on the private review branch, including both dependency audits. The private `main` and `develop` refs were fast-forwarded to that SHA and `main` is the default. Branch rules cannot be enforced on this private repository under its current plan. [Sprint 1 finalization CI](https://github.com/Sleem13/GOTHI-Intelligence/actions/runs/47532455750)

## Sprint 2 scope

The feature branch `feature/sprint-02-reporting-governance` adds a bilingual, versioned KPI registry, local session and role enforcement, audit, approval-gated Arabic evidence reports, PDF/XLSX export and local alerts. SQLite v2 adds governance tables and preserves the original runs and evidence. [Feature branch CI](https://github.com/Sleem13/GOTHI-Intelligence/actions?query=branch%3Afeature%2Fsprint-02-reporting-governance)

## Local verification

| Command / check | Actual |
| --- | --- |
| `python -m pytest -q` | 33 passed |
| `python -m pip check` | Passed |
| `python -m pip_audit -r constraints.txt --no-deps --disable-pip` in the audit environment | No known vulnerabilities |
| `npm --prefix frontend run lint`, `npm --prefix frontend run typecheck` | Passed |
| `npm --prefix frontend test` | 8 passed in 3 files |
| `npm --prefix frontend run build` | Passed |
| `npm --prefix frontend audit --audit-level=low` | No known vulnerabilities |
| `python -m scripts.evaluate_sprint02 --exports-to <temporary directory>` | Five successful workflows |
| Vite and FastAPI browser QA, role handoff, rendered PDF and reopened XLSX | Passed for the exercised synthetic flow |

[Functional review](SPRINT_02_FUNCTIONAL_REVIEW.md) · [Security review](SPRINT_02_SECURITY_REVIEW.md) · [Acceptance matrix](SPRINT_02_ACCEPTANCE_MATRIX.md) · [Benchmark](../evaluation/POV_BENCHMARK.md)

The release remains conditional on human review of the draft and manual enforcement of green checks under the current private GitHub plan. A future institutional release needs its own authorization, approved KPI definitions, privacy and security review and an authorized data policy.
