"""Sign or verify a synthetic audit prefix using a separately managed key file."""
import argparse
import json
import sqlite3
from contextlib import closing
from pathlib import Path

from backend.gothi.audit_anchor import checkpoint, verify


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["sign","verify"])
    parser.add_argument("database", type=Path)
    parser.add_argument("key_file", type=Path)
    parser.add_argument("receipt", type=Path)
    args = parser.parse_args()
    with closing(sqlite3.connect(args.database.resolve().as_uri()+"?mode=ro", uri=True)) as db:
        db.execute("BEGIN")
        key = args.key_file.read_bytes()
        if args.action == "sign":
            data = checkpoint(db,key)
            with args.receipt.open("x", encoding="utf8") as destination:
                json.dump(data,destination)
        else:
            verify(db,key,json.loads(args.receipt.read_text(encoding="utf8")))
    print("Audit prefix verified." if args.action == "verify" else "Audit receipt created.")


if __name__ == "__main__":
    main()
