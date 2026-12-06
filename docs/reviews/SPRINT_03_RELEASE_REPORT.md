# Sprint 3 release report

**6 December 2026 addendum.** The recorded 98/98 results are end-to-end regressions, including 76/76 registered-phrase routing cases. See the [independent holdout and limitations](../evaluation/EVALUATION_LIMITATIONS.md).

Sprint 2 was integrated at `9c9da20360a92b345dcb1955ad4dbab4e606cf37` after explicit owner sign-off on `190ffbc5c2712857a23238270d6ec836d1e2be45`. GitHub retained both histories, and both merge-commit CI jobs passed. [Sprint 2 PR](https://github.com/Sleem13/GOTHI-Intelligence/pull/1) · [Integrated CI](https://github.com/Sleem13/GOTHI-Intelligence/actions/runs/47537664648)

Sprint 3 adds five logical agents and 11 registered tools, a bilingual Copilot, an agent control center, explicit draft confirmation and a v3 SQLite migration. The private branch is `feature/sprint-03-agentic-intelligence`. [Feature branch CI](https://github.com/Sleem13/GOTHI-Intelligence/actions?query=branch%3Afeature%2Fsprint-03-agentic-intelligence)

| Local verification | Actual |
| --- | --- |
| `python -m pip check`, `python -m pytest -q` | Dependency consistency passed; 52 backend tests passed |
| `npm --prefix frontend run lint`, `run typecheck`, `test`, `run build` | Lint, type checking and build passed; 10 frontend tests passed |
| `python -m pip_audit -r constraints.txt --no-deps --disable-pip` and `npm --prefix frontend audit --audit-level=low` | Both passed, zero known vulnerabilities |
| `python -m scripts.evaluate_copilot` | 98/98 cases passed; 76/76 supported routing; 38/38 numerical cases; 70/70 evidence cases |
| `python -m scripts.benchmark_copilot` | All independent KPI oracles passed; 9,125-row internal p95 12.124 ms |
| Browser QA | RTL KPI, evidence record, English facility comparison, explicit draft confirmation, draft status and control center |

**Conditional pass for the local synthetic scope.** Remaining limits include the unavailable GitHub branch protection, plaintext SQLite, local operator-editable audit, and lack of an institutional sign-off or live model/participant evaluation. Review and test evidence apply to the local synthetic PoV.

[Functional review](SPRINT_03_FUNCTIONAL_REVIEW.md) · [Security review](SPRINT_03_SECURITY_REVIEW.md) · [Acceptance matrix](SPRINT_03_ACCEPTANCE_MATRIX.md) · [Handover](../HANDOVER.md)
