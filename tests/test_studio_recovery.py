"""Recovery and bounded generation with synthetic actor and report fixtures."""
import sqlite3
import time

import pytest

from backend.gothi import studio_api
from backend.gothi.studio_contract import StudioSnapshot
from backend.gothi.studio_worker import GenerationFailed, generate_artifact
from scripts.evaluate_sprint02 import check
from test_studio import approved


def test_render_timeout_and_recovery(client_factory, tmp_path, monkeypatch):
    path = tmp_path / "studio-recovery.db"
    with client_factory(path) as admin, client_factory(path, authenticate=False) as reviewer:
        report, _ = approved(admin, reviewer)
        spec = {"report_id": report["report_id"], "version": 1}
        snap = check(reviewer.post("/v1/studio/preview", json=spec))
        # A near-zero deadline exercises the real child termination and wait path.
        with pytest.raises(GenerationFailed):
            generate_artifact(StudioSnapshot.model_validate(snap), 0.001)
        base = "/v1/studio/jobs"
        def enqueue():
            return check(reviewer.post(base, json=spec), 201)["id"]
        old, current, failed = enqueue(), enqueue(), enqueue()
        with sqlite3.connect(path) as db:
            db.execute("UPDATE studio_jobs_v1 SET state='generating', started_at=0 WHERE id=?", (old,))
            db.execute("UPDATE studio_jobs_v1 SET state='generating', started_at=? WHERE id=?",
                       (int(time.time()), current))
        states = {row["id"]: row["state"] for row in check(reviewer.get(base))}
        assert states[old] == "failed"
        assert states[current] == "generating"
        def fail(snapshot, timeout):
            raise GenerationFailed()
        monkeypatch.setattr(studio_api, "generate_artifact", fail)
        reply = reviewer.post(f"{base}/{failed}/generate")
        assert reply.status_code == 503
        assert reviewer.get(f"{base}/{failed}/download").status_code == 409
        assert {row["id"]: row["state"] for row in check(reviewer.get(base))}[failed] == "failed"
