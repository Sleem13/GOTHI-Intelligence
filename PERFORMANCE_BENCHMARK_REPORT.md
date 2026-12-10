# GOTHI Intelligence — Synthetic Scale & Performance Benchmark Report (Phase 4.1)

**Date:** 2026-12-07
**Branch:** `feature/institutional-production-readiness`
**Benchmark Script:** `scripts/benchmark_scale.py`
**Raw Machine Output:** `docs/demo/ACCEPTANCE/performance_benchmark.json`

> **Scope Disclaimer:** All measurements below were collected on a local workstation using generated synthetic datasets and temporary SQLite databases. These figures are **not** institutional production SLAs, confirmed hospital counts, or capacity certification.

---

## 1. Measurement Environment

- **OS:** Windows 11 (`Windows-11-10.0.26200-SP0`)
- **CPU:** Intel64 Family 6 Model 78 Stepping 3 (2 physical cores / 4 logical threads)
- **Python:** `3.12.10` (`.venv` with pinned `constraints.txt`)
- **SQLite:** `3.49.1`

---

## 2. Deterministic Analytics Scale (90 Days per Facility)

Measured `compute_metrics` + `build_performance` (scorecards, facility × day matrix, day-of-week profile, and policy-driven findings) across 5 iterations per scenario:

| Synthetic Scenario | Unit-Day Rows | Median Latency (ms) | p95 Latency (ms)* | Peak Traced Python Memory (KiB) |
| --- | ---: | ---: | ---: | ---: |
| **10 facilities × 90 days** | 900 | 7.10 | 82.90 | 495.9 |
| **25 facilities × 90 days** | 2,250 | 12.20 | 111.14 | 1,090.7 |
| **50 facilities × 90 days** | 4,500 | 55.98 | 311.96 | 2,151.7 |
| **100 facilities × 90 days (stress)** | 9,000 | 115.33 | 1,789.65 | 4,384.1 |

*\*Iteration 0 runs under `tracemalloc` instrumentation to capture peak allocations, which dominates p95; uninstrumented warm median scales linearly (~1.15 ms per facility for 90 days, ~44 KiB per facility).*

---

## 3. API Projection & SQLite Concurrency (`/v1/command/view`)

| Workload | Requests | Errors | Median (ms) | p95 (ms) |
| --- | ---: | ---: | ---: | ---: |
| Sequential warm `/v1/command/view` | 20 | 0 | 17.97 | 30.20 |
| Concurrent `/v1/command/view` (8 threads × 3 requests) | 24 | 0 | 45.49 | 1,071.63 |

**Observed Bottleneck:** Under 8 concurrent threads, all 24 requests succeeded (`0` errors), but p95 jumped from `30.20 ms` to `1,071.63 ms`. Root cause: `GET /v1/command/view` opens a write transaction (`store.transaction(write=True)`) to append a `command.view` audit row to SQLite, serializing concurrent readers behind SQLite's single-writer lock.

---

## 4. Bilingual Executive Export Render Timings

Warm in-process rendering times via `backend/gothi/studio_render.render()` on approved Exercise A (all 10 sections enabled):

| Format | Arabic (RTL) Render (ms) | Arabic Size (bytes) | English (LTR) Render (ms) | English Size (bytes) |
| --- | ---: | ---: | ---: | ---: |
| **Excel (`.xlsx`)** | 478.20 | 358,466 | 239.29 | 357,100 |
| **PDF (`.pdf`, 12 pages)** | 1,070.62 | 472,809 | 986.69 | 434,740 |
| **PowerPoint (`.pptx`, 12 slides)** | 448.97 | 410,620 | 480.91 | 408,960 |
| **SVG Infographic** | 0.12 | 2,960 | 0.06 | 2,871 |
| **PNG Infographic (1800×1080)** | 159.61 | 119,458 | 83.98 | 119,749 |

---

## 5. Evidence-Based Optimization Recommendations

1. **Migrate Serving Persistence to PostgreSQL (P0):** Eliminates SQLite single-writer lock contention observed at 8 concurrent threads (`1,071 ms` p95).
2. **Decouple Read-Audit Writes (P1):** Keep `/v1/command/view` reads on read-only DB connections and flush read-access audit entries via a dedicated non-blocking audit channel or PostgreSQL concurrent insert.
3. **Pagination / Windowing for Large Facility Matrices (P1):** For 50–100+ facilities in the browser UI, cap default matrix rendering to top-N or selected governorate/region with virtualized/paginated rows so DOM size stays bounded.
4. **Dedicated Worker Pool for Studio Exports (P2):** Under multi-user institutional load, move the current 2-worker `BoundedSemaphore` subprocess pool to an asynchronous job queue backed by PostgreSQL `SKIP LOCKED` workers.
