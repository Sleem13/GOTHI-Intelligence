# GOTHI Intelligence — Institutional Infrastructure Transition Plan

**Date:** 2026-12-07
**Branch:** `feature/institutional-production-readiness`
**Scope:** Implementation-ready transition architecture separating **Track A (Safe Local/Synthetic Engineering)** from **Track B (Institutional IT, InfoSec & Owner Decisions Required)**. No live HIS/EHR connections or fabricated institutional endpoints are included.

---

## Track A vs Track B Responsibility Split

### Track A — Safe Engineering Work Buildable in Local Synthetic Environments
1. **Serving PostgreSQL Persistence Adapter:**
   - Introduce a repository protocol (`RunRepository`, `ReportRepository`, `AuditRepository`, `StudioJobRepository`) behind dependency injection in `backend/gothi/storage.py`.
   - Implement a PostgreSQL adapter (`psycopg` v3 + `psycopg_pool.ConnectionPool`) using parameterized queries (`%s`), `JSONB` for snapshots/evidence, `TIMESTAMPTZ`, and transactional `SELECT ... FOR UPDATE` for report review state transitions.
   - Retain SQLite adapter for single-workstation synthetic demos and CI fast unit tests; add a PostgreSQL CI integration job using ephemeral synthetic containers.
2. **Database Migrations:**
   - Adopt versioned forward-only SQL migrations (`alembic` or numbered transactional `.sql` scripts matching `scripts/rehearse_postgres.py`) with startup schema-version verification in `/ready`.
3. **Structured Observability:**
   - Emit structured JSON application logs with `request_id` (`X-Request-ID`), actor ID (never passwords/tokens/raw PII), route, status, and latency.
   - Add optional OpenTelemetry / Prometheus `/metrics` instrumentation (disabled by default until configured).
4. **Decoupled Studio Worker Queue:**
   - Replace in-process `BoundedSemaphore(2)` with a PostgreSQL `SKIP LOCKED` job table so multiple API replicas can enqueue exports while bounded isolated worker processes render artifacts with strict memory/CPU cgroup limits.
5. **Data Ingestion Schema Registry:**
   - Generalize `DEMO_UNITS` in `contracts.py` behind a versioned database-backed Facility & Department Registry (`facility_registry_v2`) validated at intake, keeping synthetic mode locked to `DEMO-A/B/C` unless explicitly running in an authorized institutional profile.

---

### Track B — Work Blocked by Institutional IT, InfoSec & Governance Decisions

| Area | Target Institutional Design | Decision / Dependency Required from GOTHI |
| --- | --- | --- |
| **Identity Provider (IdP / SSO & MFA)** | OIDC / SAML 2.0 integration (e.g., institutional Azure AD / Keycloak / ADFS) with mandatory MFA for privileged roles, short-lived sessions, and automated deprovisioning | Approved IdP metadata, claim-to-role mapping, and MFA policy |
| **RBAC & Facility-Level Data Isolation** | Enforce facility and department grants at both API middleware and PostgreSQL Row-Level Security (RLS) layers | Ratified institutional role matrix (Executive, Technical Office, Hospital Director, Analyst, Reviewer, Auditor) and org hierarchy |
| **External Append-Only Audit Logging** | Stream signed audit events (`governance_audit` + `audit_anchor` receipts) to institutional SIEM / WORM storage | Approved SIEM endpoint, retention period (e.g., 5–7 years), and tamper-evidence verification schedule |
| **Backup, Recovery & DR** | Automated encrypted PostgreSQL base backups + continuous WAL archiving (`pgBackRest`), offsite replication, tested RPO/RTO drills | Approved RPO/RTO targets, backup storage location, and encryption key custodian |
| **TLS, Reverse Proxy & Network Segmentation** | Internal HTTPS-only reverse proxy (Nginx / IIS / Traefik) enforcing TLS 1.3, HSTS, strict CSP, rate limiting, and loopback/private-subnet binding | Institutional PKI certificates, DNS hostnames, firewall rules, and WAF policy |
| **Secrets Management** | External secret store (Vault / OS KMS / HSM) injecting DB credentials, signing keys, and IdP secrets at runtime; zero secrets in `.env` or Git | Approved enterprise secret manager and key rotation schedule |
| **Private AI Deployment (Optional Copilot)** | Default remains deterministic CPU-only routing (zero LLM required); any future LLM must be self-hosted inside the institutional boundary with zero external internet egress and strict prompt/data redaction | Formal InfoSec approval for on-premise model hosting and data-egress prohibition |
| **Institutional Data Ingestion** | Validated batch CSV/XLSX or governed staging-view ingestion with mandatory quality quarantine, never direct write access to clinical HIS/EHR databases | Approved institutional KPI dictionary, source data stewards, and shadow-mode parallel pilot sign-off |
