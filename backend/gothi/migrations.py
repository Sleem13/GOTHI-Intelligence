"""Additive SQLite migrations for Sprint 2 governance."""

MIGRATION_2 = (
    """CREATE TABLE users (
        id TEXT PRIMARY KEY, username TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL,
        role TEXT NOT NULL CHECK(role IN ('admin','analyst','reviewer','executive')),
        active INTEGER NOT NULL CHECK(active IN (0,1))
    )""",
    """CREATE TABLE sessions (
        digest TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(id),
        expires INTEGER NOT NULL
    )""",
    "CREATE INDEX session_expiry ON sessions(expires)",
    """CREATE TABLE login_limits (
        bucket TEXT PRIMARY KEY, window_start INTEGER NOT NULL, attempts INTEGER NOT NULL
    )""",
    """CREATE TABLE governance_audit (
        id INTEGER PRIMARY KEY, actor TEXT REFERENCES users(id), at TEXT NOT NULL,
        action TEXT NOT NULL, object_id TEXT, outcome TEXT NOT NULL,
        correlation_id TEXT NOT NULL, metadata TEXT NOT NULL
    )""",
    """CREATE TABLE policies (
        singleton INTEGER PRIMARY KEY CHECK(singleton = 1), settings TEXT NOT NULL
    )""",
    """CREATE TABLE reports (
        id TEXT PRIMARY KEY, owner_id TEXT NOT NULL REFERENCES users(id)
    )""",
    """CREATE TABLE report_versions (
        report_id TEXT NOT NULL REFERENCES reports(id), version INTEGER NOT NULL,
        author_id TEXT NOT NULL REFERENCES users(id), run_id TEXT NOT NULL REFERENCES runs(id),
        created_at TEXT NOT NULL, status TEXT NOT NULL
            CHECK(status IN ('DRAFT','SUBMITTED','CHANGES_REQUESTED','APPROVED','SUPERSEDED')),
        snapshot TEXT NOT NULL, PRIMARY KEY(report_id,version)
    )""",
    """CREATE TABLE review_decisions (
        id INTEGER PRIMARY KEY, report_id TEXT NOT NULL, version INTEGER NOT NULL,
        actor TEXT NOT NULL REFERENCES users(id), at TEXT NOT NULL, status TEXT NOT NULL, comment TEXT,
        FOREIGN KEY(report_id,version) REFERENCES report_versions(report_id,version)
    )""",
    """CREATE TABLE alerts (
        id TEXT PRIMARY KEY, run_id TEXT NOT NULL REFERENCES runs(id),
        code TEXT NOT NULL, severity TEXT NOT NULL, created_at TEXT NOT NULL, evidence TEXT NOT NULL
    )""",
    """CREATE TABLE alert_acknowledgments (
        alert_id TEXT PRIMARY KEY REFERENCES alerts(id), actor TEXT NOT NULL REFERENCES users(id), at TEXT NOT NULL
    )""",
    "PRAGMA user_version = 2",
)

MIGRATION_3 = (
    """CREATE TABLE agent_facility_grants (
        actor TEXT NOT NULL REFERENCES users(id),
        facility TEXT NOT NULL CHECK(facility IN ('DEMO-A','DEMO-B','DEMO-C')),
        PRIMARY KEY(actor,facility)
    )""",
    """CREATE TABLE agent_executions (
        id TEXT PRIMARY KEY, actor TEXT NOT NULL REFERENCES users(id), expires REAL NOT NULL,
        state TEXT NOT NULL, selection TEXT NOT NULL, payload TEXT NOT NULL,
        worker_active INTEGER NOT NULL DEFAULT 0 CHECK(worker_active IN (0,1))
    )""",
    "CREATE INDEX agent_execution_actor ON agent_executions(actor)",
    "CREATE INDEX agent_execution_active ON agent_executions(state,expires)",
    "CREATE INDEX agent_execution_workers ON agent_executions(worker_active,expires)",
    "PRAGMA user_version = 3",
)

MIGRATION_4 = (
    """CREATE TABLE approval_seals (
        report_id TEXT NOT NULL, version INTEGER NOT NULL, digest TEXT NOT NULL CHECK(length(digest)=64),
        origin TEXT NOT NULL CHECK(origin IN ('approval','migration_baseline')),
        PRIMARY KEY(report_id,version),
        FOREIGN KEY(report_id,version) REFERENCES report_versions(report_id,version)
    )""",
    """CREATE TRIGGER governance_audit_no_update BEFORE UPDATE ON governance_audit
       BEGIN SELECT RAISE(ABORT,'audit records are append only'); END""",
    """CREATE TRIGGER governance_audit_no_delete BEFORE DELETE ON governance_audit
       BEGIN SELECT RAISE(ABORT,'audit records are append only'); END""",
    "CREATE INDEX report_version_run ON report_versions(run_id)",
    "CREATE INDEX alert_run ON alerts(run_id,created_at DESC)",
    "PRAGMA user_version = 4",
)
