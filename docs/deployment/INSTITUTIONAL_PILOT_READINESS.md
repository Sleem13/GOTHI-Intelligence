# Institutional pilot design and gap assessment

**Institutional pilot: NO-GO.** The release runs as an isolated synthetic evaluation. Supported API transitions protect approved versions from ordinary edits. Privileged database operators can still modify the approved snapshot and the local audit log.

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

## Future acceptance specifications

1. Resolve the authenticated principal, role, active facility grants and requested resource in one server-side authorization dependency. Apply it before data selection and before report mutations and exports. Require all facilities of a frozen report to be authorized, or create a new authorized version with separate review. Include background Copilot work and grant changes during execution.
2. Build a route-matrix test for runs and intake, row and issue evidence, alerts, report list and detail, every transition, exports and Copilot. Exercise each role with no, single and multiple grants. Include composite reports, direct ID access, absent/deactivated identities and changed grants. Check both response identifiers and side effects.
3. At approval, canonicalize the snapshot and store its digest transactionally with version, actor, scope, definition versions and approval event. Verify the stored digest on reads and exports. A mismatch prevents distribution and raises a protected integrity alert. Test edits of metric, source, scope and approval fields.
4. Write decision and security events to protected append-only storage administered outside the database boundary. Anchor event sequencing or signed checkpoints there and verify reconciliation. Test modification, deletion, reordering and loss of events. Database triggers can supplement operational controls. External anchors are required to detect edits by a privileged database operator.
5. Rehearse additive PostgreSQL migration in an approved network with role separation and transaction/locking tests, compare row counts and approval digests, exercise encrypted backup and restore, then run controlled cutover and rollback drills. Set and test approved recovery objectives.

[Proposed institutional data mapping](INSTITUTIONAL_DATA_DOMAIN_MAPPING.md)
