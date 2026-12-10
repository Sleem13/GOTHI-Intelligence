"""Stream a signed receipt for a SQLite audit prefix to independently retained storage."""
import hashlib
import hmac
import json
import sqlite3


def _receipt(db: sqlite3.Connection, key: bytes, last: int) -> dict:
    if len(key) < 32:
        raise ValueError("Provide at least 32 bytes of independently protected key material.")
    digest = hmac.new(key, b"GOTHI/audit-prefix/v1\x00", hashlib.sha256)
    count = 0
    for row in db.execute("""SELECT id,actor,at,action,object_id,outcome,correlation_id,metadata
                           FROM governance_audit WHERE id<=? ORDER BY id""", (last,)):
        payload = json.dumps(tuple(row), separators=(",", ":"), ensure_ascii=False).encode()
        digest.update(len(payload).to_bytes(8, "big") + payload)
        count += 1
    digest.update(f"{last}/{count}".encode("ascii"))
    return {"format":1, "last":last, "count":count, "signature":digest.hexdigest()}


def checkpoint(db: sqlite3.Connection, key: bytes) -> dict:
    return _receipt(db, key, db.execute("SELECT coalesce(max(id),0) FROM governance_audit").fetchone()[0])


def verify(db: sqlite3.Connection, key: bytes, receipt: dict) -> None:
    if receipt.get("format") != 1 or type(receipt.get("last")) is not int or receipt["last"] < 0:
        raise ValueError("Unsupported audit receipt.")
    expected = _receipt(db, key, receipt["last"])
    if expected["count"] != receipt.get("count") or not hmac.compare_digest(
            expected["signature"], str(receipt.get("signature",""))):
        raise ValueError("Audit prefix verification failed.")
