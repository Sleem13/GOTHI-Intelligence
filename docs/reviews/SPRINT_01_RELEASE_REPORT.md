# Sprint 1 release report

- **Decision** CONDITIONAL PASS.
- **Review date** December 5, 2026, Africa/Cairo.
- **Branch** `codex/sprint-01-release-review`.
- **Application commit verified** `50edc15d7c3b3536d9e889b08424b37552c85db7`.

## Decision and conditions

The local synthetic PoV passed its functional and security checks after remediation. The qualifying conditions for private remote handoff are owner authorization to push, a green GitHub Actions run, and a repository review before merging. The empty remote has no branch head or remote CI result. The evidence provides no approval for shared or institutional use.

## Evidence and changes

- [Functional review](SPRINT_01_FUNCTIONAL_REVIEW.md) records independent KPI arithmetic, live CSV and XLSX checks, runtime behavior, exact test commands and browser screenshots.
- [Security review](SPRINT_01_SECURITY_REVIEW.md) records dependency checks, Git and ignore inspection, the live CORS and upload-deadline probes, data-retention tests and residual risks.
- [Acceptance matrix](SPRINT_01_ACCEPTANCE_MATRIX.md) maps verified and deferred areas against the original implementation instructions.
- [Handover](../HANDOVER.md) records local startup, endpoints, repository structure and the Sprint 2 backlog.

There were 24 backend and 3 frontend tests at baseline. The completed review runs passed 27 backend and 6 frontend tests, with frontend lint, type checking and production build green. The live browser completed the seeded demo, CSV/XLSX preview and save, reload, and source evidence. The independent weighted occupancy checks matched 74.63%, 62.50% and 54.55%, respectively.

Commit `50edc15` fixes XLSX error-cell handling, misleading header feedback, cross-origin sharing in Vite and ignore coverage for workbook and database sidecar files. It preserves the FastAPI contracts, KPI definitions, deterministic execution and SQLite schema.

## GitHub and status

The authenticated account was `Sleem13`. The connector returned 404 for repository metadata. The signed-in GitHub page subsequently displayed `Sleem13/GOTHI-Intelligence`, a **Private** badge and the empty-repository quick setup. General Settings confirmed the repository was private. `git ls-remote --symref origin` succeeded and listed no refs. The remote URL is `https://github.com/Sleem13/GOTHI-Intelligence.git`.

The review branch was created from `422308c`. The initial checkout was clean, and the pre-review branches were preserved. The application commit above precedes the evidence-only commit. Use `git rev-parse HEAD` to obtain the evidence commit when checking out the completed branch. No push, merge, release tag or deployment was performed. Sprint 2 remains pending.
