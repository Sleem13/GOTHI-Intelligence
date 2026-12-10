import json
import sqlite3
from secrets import token_urlsafe

import pytest

from backend.gothi.audit_anchor import checkpoint, verify
from backend.gothi.storage import SqliteRuns
from backend.gothi.audit import record


def test_signed_audit_checkpoint_survives_append_and_detects_change(tmp_path):
    store = SqliteRuns(tmp_path / "fixture.sqlite3")
    store.migrate()
    key = token_urlsafe(36).encode()
    with store.transaction(write=True) as conn:
        record(conn, None, "fixture", "exercise.read")
        receipt = checkpoint(conn, key)
        record(conn, None, "fixture", "exercise.read")
        verify(conn, key, receipt)
        with pytest.raises(ValueError):
            verify(conn, b"x"*32, receipt)
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute("DELETE FROM governance_audit")
        # A privileged operator can replace local storage. An externally retained
        # receipt still detects changes to the signed prefix.
        conn.execute("DROP TRIGGER governance_audit_no_update")
        conn.execute("UPDATE governance_audit SET outcome='changed' WHERE id=1")
        with pytest.raises(ValueError):
            verify(conn, key, json.loads(json.dumps(receipt)))


def test_readiness_checks_database(client_factory, tmp_path):
    path = tmp_path / "ready.sqlite3"
    with client_factory(path) as client:
        assert client.get("/ready").json() == {"status":"ready", "mode":"synthetic_only", "schema":7}
        with sqlite3.connect(path) as db:
            db.execute("PRAGMA user_version=2")
        assert client.get("/ready").status_code == 503
