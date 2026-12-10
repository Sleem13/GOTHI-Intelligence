"""Unit & API tests for non-sensitive Application Build Identity (/v1/version)."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from backend.gothi import build_info
from backend.gothi.agent_provider import DeterministicProvider
from backend.gothi.api import create_app


def test_version_endpoint_returns_non_sensitive_build_identity(tmp_path: Path) -> None:
    app = create_app(tmp_path / "version.sqlite3", provider=DeterministicProvider())
    with TestClient(app) as client:
        resp = client.get("/v1/version")
        assert resp.status_code == 200
        body = resp.json()
        assert body["app_version"] == build_info.APP_VERSION
        assert body["api_contract_version"] == "v1+v2"
        assert body["schema_version"] == 8
        assert body["storage_backend"] == "sqlite"
        assert body["backend_runtime_id"].startswith("gothi-be-")
        assert body["data_classification"] == "synthetic_demonstration"
        assert "git_branch" in body
        assert "git_commit" in body
        assert "build_timestamp" in body
        # Ensure zero sensitive filesystem paths or secrets leak
        serialized = str(body)
        assert "C:\\Users" not in serialized
        assert "/home/" not in serialized
        assert "password" not in serialized.lower()


def test_build_identity_reports_explicit_unavailable_when_git_missing(monkeypatch) -> None:
    build_info._cached_git_metadata.cache_clear()
    monkeypatch.delenv("GOTHI_GIT_BRANCH", raising=False)
    monkeypatch.delenv("GOTHI_GIT_COMMIT", raising=False)
    monkeypatch.setattr(build_info, "_run_git", lambda *args, **kwargs: None)
    try:
        info = build_info.get_build_identity(storage_backend="postgresql")
        assert info["git_branch"] == "unavailable"
        assert info["git_commit"] == "unavailable"
        assert info["git_commit_short"] == "unavailable"
        assert info["git_available"] is False
        assert info["storage_backend"] == "postgresql"
    finally:
        build_info._cached_git_metadata.cache_clear()
