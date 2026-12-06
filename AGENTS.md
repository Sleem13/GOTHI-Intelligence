# GOTHI Intelligence — mandatory coding instructions

This is a proposed institutional decision-support PoV, not an approved production system. Use synthetic data only. Never ingest, commit, upload, log or send patient records, internal reports, credentials or organizational documents. Do not call external AI services by default. Never invent institutional metrics, approvals, results or KPI definitions. Keep source-derived facts separate from proposed definitions.

## Architecture
Python 3.12, FastAPI, typed Python workflows, Pydantic, pandas/openpyxl only when needed; React + TypeScript + Vite for the planned UI; SQLite first, PostgreSQL-ready persistence. CPU-first. No mandatory LLM or GPU. Prefer small tested modules, deterministic analytics, explicit schemas and dependency injection. No unnecessary microservices or agent frameworks.

## Engineering workflow
Read README.md, docs/POV_SPEC.md, docs/DECISIONS.md and docs/PLAN.md before changes. Treat this repo as the implementation source of truth. Read existing code and tests, use a dedicated feature branch, and preserve working components. Plan and write acceptance tests before implementation. Review correctness, security and maintainability independently. Update docs/PLAN.md and the decision log. Run `python -m pytest -q` and the frontend lint, typecheck, tests and build. Report only executed checks. Avoid arbitrary SQL, shell execution or unrestricted model tool access. Human approval is required for official reports.

## Standing owner authorization

The owner manages visibility for `Sleem13/GOTHI-Intelligence`; the publication audit applies under either setting. Verify current visibility, repository identity, authenticated account and destination before writes. Routine in-scope changes, tests, commits, branch synchronization, pushes to authorized feature branches, draft pull requests, GitHub Actions and CI fixes are authorized. Audit tracked files, reachable history, commit metadata, fixtures, screenshots, configuration and reports before publication. Publish sanitized synthetic evidence only and report actual security findings privately. Do not force-push, change visibility, publicly deploy the application, or publish institutional material, real data or secrets.

Classify blockers by the activity affected. Identify and attempt safe remediation, continue independent work, and document limitations and unresolved risks. Escalate genuine security or confidentiality risks, missing permissions, destructive changes, expenses, or material scope changes. Final stable release, tags, and integration into `main` require separate owner acceptance and review. Sprint 4 is the final implementation sprint for this PoV. Keep the feature freeze and use `v0.1.0-rc.2` as the proposed candidate.

## Output
Provide changed files, commands executed, actual test results, known limitations and next recommended task. Keep Arabic user-facing text RTL and English technical identifiers stable.
