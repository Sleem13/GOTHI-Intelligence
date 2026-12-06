# Operational readiness and recovery

The application serves synthetic data from SQLite. Check `GET /health` for process liveness and `GET /ready` for readable schema v4 and the approval integrity table. Both endpoints return bounded responses. Monitor readiness status and serve duration from the private network edge. Keep audit values, cookies, passwords, free-text questions and full request bodies out of monitoring systems.

## Evidence integrity and audit

Approval records the SHA-256 of the exact frozen JSON in the same transaction as the decision. Authorized reads compare that hash before rendering or exporting. A v3-to-v4 upgrade captures a migration baseline for historical releases. That baseline cannot establish what bytes an earlier reviewer saw. SQLite triggers reject update and delete on governance audit events. A database administrator can still replace the file or remove triggers.

Use `python -m scripts.audit_receipt sign DB KEY_FILE RECEIPT` from an independent capture process. Supply at least 32 random bytes from a managed key file restricted to that process. Each signed receipt covers the complete ordered prefix of audit fields and its length. Store the receipt in separately administered write-once storage. Use `verify` with the same arguments to compare restored storage to the preserved receipt. Later appends do not invalidate older receipts. The deployment owner must specify retention, trust separation, rotation/retirement and acceptable capture latency. Events after the last independently retained receipt lack external protection.

## PostgreSQL staging rehearsal

Use a disposable local PostgreSQL database and a trusted synthetic SQLite v4 snapshot taken with the [native backup workflow](LOCAL_DEPLOYMENT.md). Install `requirements-postgres.txt` only in the migration environment. Configure PostgreSQL credentials using an operator-controlled service account and password file. The migration accepts loopback or Unix socket connections only.

```sh
python -m pip install -r requirements-dev.txt -r requirements-postgres.txt
python -m scripts.migrate_postgres /private/synthetic.sqlite3 --database gothi_rehearsal --synthetic-only
```

The fixed target schema `gothi_rehearsal_v1` must be new. A single PostgreSQL transaction creates constrained relational tables, foreign keys, indexes, an append-only audit trigger and the schema marker. Data uses the driver's typed COPY interface. The consistent source read and row-count checks stream rows in bounded memory. Sessions, throttle counters and in-flight jobs do not move. Accounts become inactive, and password verifiers are replaced with an inactive marker. Snapshots and approval digests remain exact. The serving API still uses SQLite and SQLite-specific queries. PostgreSQL reads, writes, locking and operational failover for a live API require a subsequent persistence adapter and concurrency qualification.

CI runs the migration twice to verify repeat refusal, restores a custom-format pg_dump into a fresh empty database, checks per-table counts, 75.68% weighted occupancy, approval digest and disabled accounts, and induces a target text-encoding failure to verify rollback. The job starts a private temporary PostgreSQL server using a local Unix socket and peer authentication. On rollback, discard the unsuccessful staging transaction. On recovery, create a fresh database and use `pg_restore --exit-on-error --single-transaction` with a verified private backup. Preserve the original SQLite snapshot throughout.

## Institutional owner decisions

Supply private network topology, approved TLS certificates, encrypted disks and backup keys, tested recovery objectives, an independent audit destination, review ownership and data-processing authorization. The institutional identity boundary requires a chosen provider, stable subject identifiers, issuer/audience verification, provider-enforced MFA, explicit role mapping, default-denied facility grants, deactivation and session revocation. Local credentials cannot establish federated identity. No live provider or institutional connection was configured. Institutional pilot and production remain NO-GO.

See the [identity lifecycle handoff](../security/INSTITUTIONAL_IDENTITY_HANDOFF.md) for joiner, mover, leaver and outage rehearsals.
