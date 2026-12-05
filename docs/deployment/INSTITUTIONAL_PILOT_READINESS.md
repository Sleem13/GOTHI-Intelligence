# Institutional pilot design and gap assessment

**Status: local synthetic evaluation only.** The pilot requires separate institutional approval, infrastructure work, and assurance testing.

| Domain | Current PoV | Required pilot design and acceptance |
| --- | --- | --- |
| Identity | Local accounts, cookies, CSRF, password hashes | Institutional OIDC with MFA, centrally governed lifecycle and short session lifetimes. Test deprovisioning, emergency accounts and revocation. |
| Role and facility access | Staff/executive role boundaries. Facility grants constrain Copilot scopes only. | Server-side facility entitlement enforced across import, read, evidence, jobs, alerts, exports, and every report transition. Enforce reviewer independence within facility boundaries. Prove allowed and denied access with a cross-facility matrix. |
| Concurrency and persistence | Local SQLite, capped local requests, bounded agent work | Migrate to managed PostgreSQL in an approved network. Use additive schemas, least-privilege roles and transactional concurrency guards. Reconcile row counts, report hashes, audit records, scope and timezone semantics during rehearsal. Measure sustained multi-user load and roll back using a verified cutover plan. |
| Encryption and secrets | Plaintext local database with OS controls, loopback HTTP | Terminate TLS at controlled internal ingress. Encrypt databases and backups with managed keys. Centralize, rotate and restrict secrets. Test recovery with key access and key rotation. |
| Recovery | Consistency checks, local snapshot/restore, fresh login | Approve RPO/RTO, automate monitored encrypted backups into a separate trust boundary and rehearse timed point-in-time restore and reconciliation. |
| Audit and retention | Local operator-editable audit, report and evidence digests | Export security and decision audit to a restricted, append-only log on a separate account. Define retention and deletion per data class, including backups and audit. Verify integrity at ingest and review exceptions. |
| Network and models | Native loopback demo; optional classifier disabled | Segment with deny-by-default egress. Default to deterministic analytics and narration. Evaluate an approved isolated local model with a purpose-specific privacy and language benchmark before any enablement. |
| Operations and incidents | Manual local operation | Name service owner, security/data stewards, on-call and report approvers. Monitor health, auth failures, exceptions, queue pressure, export and restore failures. Exercise incident isolation, revocation, preservation of evidence and escalation. |
| Institutional approvals | Synthetic owner acceptance of earlier sprints | Obtain documented sign-off from leadership, data governance, information security, IT operations and KPI/report owners on scope, data access, definitions and production assurance. |

Sequence the pilot in three gates. First approve the bounded workflow and KPI definitions. Then validate identity, facility isolation, database migration and a restore on synthetic users. Accept a time-limited pilot only after review of audit retention, recovery, performance and incident evidence.
