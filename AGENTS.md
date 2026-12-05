# GOTHI Intelligence — mandatory coding instructions

This is a proposed institutional decision-support PoV, not an approved production system. Use synthetic data only. Never ingest, commit, upload, log or send patient records, internal reports, credentials or organizational documents. Do not call external AI services by default. Never invent institutional metrics, approvals, results or KPI definitions. Keep source-derived facts separate from proposed definitions.

## Architecture
Python 3.12, FastAPI, typed Python workflows, Pydantic, pandas/openpyxl only when needed; React + TypeScript + Vite for the planned UI; SQLite first, PostgreSQL-ready persistence. CPU-first. No mandatory LLM or GPU. Prefer small tested modules, deterministic analytics, explicit schemas and dependency injection. No unnecessary microservices or agent frameworks.

## Engineering workflow
Read README.md, docs/POV_SPEC.md, docs/DECISIONS.md and docs/PLAN.md before changes. Treat this repo as the only implementation source of truth. Read existing code and tests; do not replace working modules without justification. Use a dedicated feature branch. Write plan and acceptance tests first, implement, test, then review security/data correctness and maintainability independently. Update docs/PLAN.md and decision log. Run python -m pytest -q. Run UI lint, typecheck, tests and build when UI exists. Never claim unexecuted tests passed. Do not push or merge without an explicit user instruction; never force-push. No secrets or real data in Git history, logs, fixtures or screenshots. No public deployment. Avoid arbitrary SQL, shell execution or unrestricted model tool access. Human approval required for official reports.

## Output
Provide changed files, commands executed, actual test results, known limitations and next recommended task. Keep Arabic user-facing text RTL and English technical identifiers stable.
