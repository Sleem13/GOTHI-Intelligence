from fastapi import FastAPI
from .core import analyze, synthetic_rows

app = FastAPI(title="GOTHI Intelligence — synthetic PoV starter", version="0.0.1")

@app.get("/health")
def health():
    return {"status": "ok", "mode": "synthetic_only"}

@app.post("/v1/demo/run")
def demo_run():
    rows, units, start, end = synthetic_rows()
    return analyze(rows, expected_units=units, start=start, end=end)
