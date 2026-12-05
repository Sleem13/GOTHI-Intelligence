# Architecture decisions
- ADR-001: Modular monolith; explicit interfaces for intake, quality, analytics and reporting. No microservices or orchestrator framework until measured need.
- ADR-002: CPU-first, deterministic KPI engine; no model dependency in critical path. Future optional read-only LLM gateway, disabled by default; bounded tools, source-backed narratives, no external data transfer without approval.
- ADR-003: Synthetic-only development. Private repository, no institutional files or secrets, no public deployment. Local demo bound to localhost. Institutional ownership, access policies, data classification and audit approvals pending.
- ADR-004: SQLite with migrations for local persistence in Sprint 1/2; PostgreSQL for future multi-user deployment. FastAPI and React/TypeScript/Vite. No live integrations in first sprint.
- ADR-005: Feature branches, PR review and CI; no automatic merges. Add protected main if available under account plan. Release tag v0.1.0 only after PoV acceptance.
