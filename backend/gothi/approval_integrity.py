"""Version-bound SHA-256 checks for released synthetic report snapshots."""
import hashlib
import hmac
import sqlite3

from .identity import AccessError


def seal(db: sqlite3.Connection, report_id: str, version: int, raw: str, origin: str) -> None:
    db.execute("INSERT INTO approval_seals(report_id,version,digest,origin) VALUES(?,?,?,?)",
               (report_id, version, hashlib.sha256(raw.encode()).hexdigest(), origin))


def verify_approval(db: sqlite3.Connection, report_id: str, version: int, raw: str) -> str:
    row = db.execute("SELECT digest,origin FROM approval_seals WHERE report_id=? AND version=?",
                     (report_id, version)).fetchone()
    if not row or not hmac.compare_digest(row[0], hashlib.sha256(raw.encode()).hexdigest()):
        raise AccessError(409, "report_integrity_failed", "Report evidence could not be verified.")
    return row[1]
