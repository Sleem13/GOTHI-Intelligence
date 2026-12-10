"""Non-sensitive application build and runtime identity metadata.

Resolves Git branch and commit dynamically from the active runtime repository or explicit
environment overrides, falling back to an explicit ``"unavailable"`` state rather than
hardcoding historical commits. Never exposes filesystem paths, credentials, or secrets.
"""

from __future__ import annotations

import os
import subprocess
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path
from secrets import token_hex
from typing import Any

from .db_adapter import CURRENT_SCHEMA_VERSION

APP_VERSION = "2.0.0-phase-c1"
API_CONTRACT_VERSION = "v1+v2"
UNAVAILABLE = "unavailable"
_REPO_ROOT = Path(__file__).resolve().parents[2]
_PROCESS_STARTED_AT = datetime.now(UTC).isoformat(timespec="seconds")
_PROCESS_RUNTIME_NONCE = token_hex(4)


def _run_git(*args: str, repo_root: Path | None = None) -> str | None:
    try:
        res = subprocess.run(
            ["git", *args],
            cwd=str(repo_root or _REPO_ROOT),
            capture_output=True,
            text=True,
            timeout=2.0,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if res.returncode != 0:
        return None
    value = res.stdout.strip()
    return value or None


@lru_cache(maxsize=1)
def _cached_git_metadata() -> tuple[str, str, str]:
    branch = os.environ.get("GOTHI_GIT_BRANCH") or _run_git("rev-parse", "--abbrev-ref", "HEAD") or UNAVAILABLE
    commit = os.environ.get("GOTHI_GIT_COMMIT") or _run_git("rev-parse", "HEAD") or UNAVAILABLE
    short = commit[:7] if commit != UNAVAILABLE and len(commit) >= 7 else UNAVAILABLE
    return branch, commit, short


def get_build_identity(*, storage_backend: str = "sqlite") -> dict[str, Any]:
    """Return non-sensitive runtime and build identity metadata."""
    branch, commit, short = _cached_git_metadata()
    build_timestamp = os.environ.get("GOTHI_BUILD_TIMESTAMP") or _PROCESS_STARTED_AT
    runtime_id = f"gothi-be-{short if short != UNAVAILABLE else 'nogit'}-{_PROCESS_RUNTIME_NONCE}"
    return {
        "app_version": APP_VERSION,
        "api_contract_version": API_CONTRACT_VERSION,
        "schema_version": CURRENT_SCHEMA_VERSION,
        "storage_backend": storage_backend,
        "git_branch": branch,
        "git_commit": commit,
        "git_commit_short": short,
        "git_available": commit != UNAVAILABLE,
        "build_timestamp": build_timestamp,
        "backend_runtime_id": runtime_id,
        "data_classification": "synthetic_demonstration",
    }
