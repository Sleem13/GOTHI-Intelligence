# GOTHI Intelligence | Proof of Value

**Proposed internal analytics and decision-support platform.** This repository contains a synthetic-data-only backend starter, not a production system or an official GOTHI application.

## Run (Python 3.12 recommended)

```sh
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# Linux/macOS: source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pytest -q
python -m uvicorn backend.gothi.api:app --host 127.0.0.1 --port 8000
```
Open http://127.0.0.1:8000/docs and POST `/v1/demo/run` for a deterministic synthetic demonstration. GET `/health` checks service availability. The baseline has no upload endpoint, persistence, UI, authentication or LLM. Do not expose it to a network or use it with real data.

## Next
Read `AGENTS.md`, `docs/POV_SPEC.md`, `docs/DECISIONS.md`, `docs/PLAN.md` and `CODEX_START.md`. Use the Codex prompt to implement Sprint 1 incrementally. A private personal repository is appropriate only for this sanitized prototype if institutional policy permits; production ownership and hosting must be approved separately.

Proposed project credits (subject to institutional approval): د. محمد سليم — إعداد وتطوير المقترح؛ د. محمد جمال — رئيس القسم / الإشراف.
