# GOTHI Intelligence — mandatory coding instructions

This is a proposed institutional decision-support PoV, not an approved production system. Use synthetic data only. Never ingest, commit, upload, log or send patient records, internal reports, credentials or organizational documents. Do not call external AI services by default. Never invent institutional metrics, approvals, results or KPI definitions. Keep source-derived facts separate from proposed definitions.

## Architecture
Python 3.12, FastAPI, typed Python workflows, Pydantic, pandas/openpyxl only when needed; React + TypeScript + Vite for the UI; shared `RunStore` protocol (`backend/gothi/db_adapter.py`) backed by SQLite default development persistence and optional env-configured pooled PostgreSQL serving adapter (`backend/gothi/postgres_store.py`) with explicit dialect-specific SQL migrations (`v5` Institutional Data Foundation & `v6` Critical Care Vertical Slice under `backend/gothi/sql/{sqlite,postgres}/`), isolated hardened institutional Excel intake (`institutional_intake.py`), modular read-only source-provider abstraction (`source_providers.py`, local upload + sandboxed mocked Google Drive + gated live Drive API v3 stub), database-backed Facility Registry & grants (`institutional_registry.py`), governed REC-CC-01 reconciliation (`institutional_reconciliation.py`), deterministic Critical Care KPI engine & single-snapshot White & Gold exports (`critical_care_kpis.py`, `critical_care_export.py`), non-sensitive build identity (`build_info.py`, `GET /v1/version`), and safe Windows local launcher (`START_GOTHI.bat`, `scripts/start_local.ps1`). CPU-first. No mandatory LLM or GPU. Prefer small tested modules, deterministic analytics, explicit schemas and dependency injection. No unnecessary microservices or agent frameworks.

## Engineering workflow
Read README.md, docs/POV_SPEC.md, docs/DECISIONS.md and docs/PLAN.md before changes. Treat this repo as the implementation source of truth. Read existing code and tests, use a dedicated feature branch, and preserve working components. Plan and write acceptance tests before implementation. Review correctness, security and maintainability independently. Update docs/PLAN.md and the decision log. Run `python -m pytest -q` and the frontend lint, typecheck, tests and build. Report only executed checks. Avoid arbitrary SQL, shell execution or unrestricted model tool access. Human approval is required for official reports.

## Standing owner authorization

The owner manages visibility for `Sleem13/GOTHI-Intelligence`; the publication audit applies under either setting. Verify current visibility, repository identity, authenticated account and destination before writes. Routine in-scope changes, tests, commits, branch synchronization, pushes to authorized feature branches, draft pull requests, GitHub Actions and CI fixes are authorized. Audit tracked files, reachable history, commit metadata, fixtures, screenshots, configuration and reports before publication. Publish sanitized synthetic evidence only and report actual security findings privately. Do not force-push, change visibility, publicly deploy the application, or publish institutional material, real data or secrets.

Classify blockers by the activity affected. Identify and attempt safe remediation, continue independent work, and document limitations and unresolved risks. Escalate genuine security or confidentiality risks, missing permissions, destructive changes, expenses, or material scope changes. Final stable release, tags, and integration into `main` require separate owner acceptance and review. Sprint 4 is the final implementation sprint for this PoV. Keep the feature freeze and use `v0.1.0-rc.2` as the proposed candidate.

## Multi-agent collaboration & GitHub continuity
- Treat GitHub (`Sleem13/GOTHI-Intelligence`) as the shared source of truth for all reviewed and published work across Gemini, Codex, Claude, and other authorized coding agents.
- Before starting or pushing work, inspect `git status`, `git branch -vv`, `git worktree list --porcelain`, and fetch remote refs (`git -c http.sslBackend=openssl fetch --all --tags --prune` on Windows proxy environments).
- Never overwrite, reset, clean, auto-stash, or discard uncommitted work in another agent's worktree or branch. Record cross-worktree work in `WORKTREE_RECONCILIATION_REPORT.md` and `HANDOFF.md`.
- Keep `HANDOFF.md` updated at every verified checkpoint with exact branch, commit SHA, executed checks, Draft PR / issue references, and open owner decisions.
- Never merge into `develop` or `main`, force-push, delete branches/worktrees, or bypass branch protection. Publish only verified commits to dedicated feature branches and route integration through Draft PRs targeting `develop`.

## Output
Provide changed files, commands executed, actual test results, known limitations and next recommended task. Keep Arabic user-facing text RTL and English technical identifiers stable.
