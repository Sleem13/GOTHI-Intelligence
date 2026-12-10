"""Prepare, serve, and recover isolated local synthetic demonstrations."""

import argparse
import os
import sqlite3
from contextlib import closing
from pathlib import Path
from time import monotonic

from scripts.pov_fixtures import EXERCISES, write_exercise


DATABASE = "demo.sqlite3"
REQUIRED_TABLES = {
    1: {"runs", "evidence", "audit_events"},
    2: {"users", "sessions", "login_limits", "governance_audit", "policies", "reports",
        "report_versions", "review_decisions", "alerts", "alert_acknowledgments"},
    3: {"agent_executions", "agent_facility_grants"},
    4: {"approval_seals"},
    5: {
        "facilities", "reporting_groups", "reporting_group_members", "facility_aliases",
        "facility_domain_participation", "departments", "medical_services", "medical_specialties",
        "financial_coverage_categories", "reporting_periods", "facility_grants_v2",
        "source_documents", "source_document_versions", "import_batches",
        "raw_observations", "validated_observations", "reconciliation_issues", "reconciliation_decisions",
    },
    6: {
        "kpi_definitions_v2", "calculation_snapshots", "calculated_kpi_results", "institutional_observations",
    },
    7: {
        "agent_tasks", "agent_task_checkpoints", "agent_task_traces", "institutional_policy_versions",
    },
    8: {
        "operational_context_events", "facility_service_applicability", "analytical_findings", "analyst_corrections",
    },
}


def prepare_workspace(root: Path) -> Path:
    root.mkdir(mode=0o700, parents=True, exist_ok=False)
    for item in EXERCISES.values():
        write_exercise(root, item)
    return root / DATABASE


def checked_database(db: sqlite3.Connection) -> int:
    version = db.execute("PRAGMA user_version").fetchone()[0]
    if version not in REQUIRED_TABLES or db.execute("PRAGMA quick_check").fetchall() != [("ok",)]:
        raise ValueError("The SQLite file is damaged or uses an unsupported schema.")
    names = {row[0] for row in db.execute("SELECT name FROM sqlite_schema WHERE type='table'")}
    expected = set().union(*(tables for v, tables in REQUIRED_TABLES.items() if v <= version))
    if not expected <= names:
        raise ValueError("The SQLite file is missing required GOTHI tables.")
    if db.execute("PRAGMA foreign_key_check").fetchone() is not None:
        raise ValueError("The SQLite file contains broken references.")
    return version


def snapshot(source_path: Path, destination: Path, *, restore: bool = False) -> int:
    """Take a consistent backup or restore to a fresh file without overwriting data."""
    uri = source_path.resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True, timeout=5)) as source:
        checked_database(source)
        fd = os.open(destination, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        os.close(fd)
        deadline = monotonic() + 30

        def check_deadline(_status: int, _remaining: int, _total: int) -> None:
            if monotonic() >= deadline:
                raise TimeoutError("The SQLite snapshot exceeded its 30-second copy budget.")

        try:
            with closing(sqlite3.connect(destination, timeout=5)) as target:
                source.backup(target, pages=128, progress=check_deadline, sleep=0.05)
                version = checked_database(target)
                if restore and version >= 2:
                    with target:
                        target.execute("DELETE FROM sessions")
                return version
        except BaseException:
            destination.unlink(missing_ok=True)
            raise


def serve(root: Path, port: int) -> None:
    if not (root / "A_scope.json").is_file():
        raise ValueError("Prepare the synthetic workspace before starting the demo.")
    import uvicorn

    from backend.gothi.agent_provider import DeterministicProvider
    from backend.gothi.api import create_app

    # Authentication is bootstrapped through the standard environment-based workflow.
    app = create_app(root / DATABASE, provider=DeterministicProvider())
    uvicorn.run(app, host="127.0.0.1", port=port, limit_concurrency=16, access_log=False)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    init = commands.add_parser("prepare", help="Create a fresh workspace with synthetic files.")
    init.add_argument("workspace", type=Path)
    start = commands.add_parser("serve", help="Serve the application and isolated database on loopback.")
    start.add_argument("workspace", type=Path)
    start.add_argument("--port", type=int, default=8000, choices=range(1024, 65536), metavar="1024..65535")
    for name in ("backup", "restore"):
        copy = commands.add_parser(name, help="Copy a checked GOTHI SQLite snapshot to a new filename.")
        copy.add_argument("source", type=Path)
        copy.add_argument("destination", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "prepare":
            print(f"Synthetic workspace prepared. Database on first startup: {prepare_workspace(args.workspace)}")
        elif args.command == "serve":
            serve(args.workspace, args.port)
        else:
            version = snapshot(args.source, args.destination, restore=args.command == "restore")
            print(f"Checked SQLite snapshot written with schema v{version}.")
    except (OSError, ValueError, sqlite3.Error) as error:
        parser.exit(2, f"Demo operation failed: {error}\n")


if __name__ == "__main__":
    main()
