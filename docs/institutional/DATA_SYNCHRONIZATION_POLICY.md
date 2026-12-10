# Institutional Data Synchronization & Versioning Policy

**Status:** Active Policy (Enforced in `backend/gothi/source_providers.py` and `backend/gothi/institutional_intake.py`)

---

## 1. Core Governance Principles

1. **No Automatic Whole-Archive Ingestion:** GOTHI Intelligence NEVER recursively downloads or ingests the entire Google Drive archive. Every import requires explicit operator selection of reporting period, allowlisted folder, and document version.
2. **No Unapproved Scheduled Live Sync:** Background or cron-based live synchronization is disabled by policy (`scheduled_sync_enabled: false`) until separate institutional authorization and security controls are ratified.
3. **Human-in-the-Loop Manual Approval:** Every Drive document MUST support read-only template recognition preview (`POST /v2/sources/drive/preview`) prior to manual import approval (`POST /v2/sources/drive/import`).
4. **Immutable Version History:** When a previously imported Drive document changes (same `logical_key`, new SHA-256 content hash), GOTHI registers a **new** `source_document_versions` record (`version_no = N + 1`), marks prior unapproved extraction superseded where appropriate, and NEVER deletes or silently overwrites historical observations or already-`APPROVED` `calculation_snapshots`.

---

## 2. Standardized Connection & Document Sync States

### Provider Connection States
- `not_configured` — Credentials or folder allowlist not configured locally.
- `mock_connected` — Sandboxed synthetic fixture mode (`live_authenticated = false`).
- `connected` — Authenticated and verified (Local Upload; Live Drive only after formal OAuth/API verification).
- `access_unavailable` — Institutional authorization flag disabled, folder denied, or credentials file inaccessible.
- `auth_expired` — OAuth token expired; operator must re-authenticate.

### Per-Document Sync States (`resolve_document_sync_state`)
- `new_document` — No `source_documents` entry exists for this `logical_key`.
- `updated_version` — Document exists, but remote SHA-256 differs from the latest imported version.
- `previously_imported` — Exact SHA-256 already imported and completed without open conflicts.
- `awaiting_review` — Imported, with open `REC-CC-01` reconciliation conflicts awaiting analyst/reviewer decision.
- `quarantined` — Imported batch contains quarantined rows requiring data-quality review.
- `approved` — Exact imported version is sealed inside an `APPROVED` `calculation_snapshots` record.

---

## 3. Recoverable Failure Handling

- Network timeouts, expired tokens, corrupted exports, or OOXML safety violations leave existing database state intact inside transactional rollback boundaries (`RunStore.transaction(write=True)`), return structured error codes, and record an audit event without corrupting prior approved snapshots.
