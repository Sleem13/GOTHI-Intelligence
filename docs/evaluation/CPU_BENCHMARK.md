# Synthetic CPU and load benchmark

Run `python -m scripts.benchmark_copilot` from the repository root. The measured run used 20 sequential iterations per scale and Windows 11 build 26200, Python 3.12.10, SQLite 3.49.1 and an Intel Core i7-6600U with 2 physical cores and 4 logical CPUs. Repetitions are configurable. Timings describe this workstation and fixture.

## Internal analytics

For facility index `i`, the fixture generates `100 + 10i` available and `60 + 4i` occupied beds on each day. An omitted row, a quarantined overcapacity row and a duplicated facility-day remove three valid facility-days. The duplicate and omission offset each other in raw input row count. Expected totals are computed from arithmetic progressions with the three excluded facility-days subtracted. Production intake retains its 3-facility, 90-day, 1,000-row and 1-MiB limits.

| Scale | Expected days / valid days | Available / occupied bed-days | Occupancy / coverage | Routing p50/p95 (ms) | Validation + KPI p50/p95 (ms) | Internal total p50/p95 (ms) |
| --- | --- | --- | --- | --- | --- | --- |
| 3 × 90 | 270 / 267 | 29,370 / 17,088 | 58.18% / 98.89% | 0.090 / 0.303 | 0.200 / 0.692 | 0.291 / 1.001 |
| 25 × 90 | 2,250 / 2,247 | 494,670 / 242,808 | 49.08% / 99.87% | 0.122 / 0.261 | 1.869 / 3.658 | 1.987 / 3.923 |
| 25 × 365 | 9,125 / 9,122 | 2,007,170 / 985,308 | 49.09% / 99.97% | 0.143 / 0.270 | 8.987 / 11.998 | 9.126 / 12.124 |

| Scale | Process CPU across 20 iterations (ms) | Peak traced Python allocations (bytes) | Four-worker internal p50/p95 (ms) |
| --- | ---: | ---: | ---: |
| 3 × 90 | 15.625 | 16,920 | 0.336 / 0.814 |
| 25 × 90 | 46.875 | 129,408 | 1.970 / 6.266 |
| 25 × 365 | 187.500 | 843,512 | 10.356 / 44.510 |

## Supported end-to-end HTTP path

The 3 × 90 fixture was also uploaded through the authenticated CSV endpoint, persisted and queried through the Copilot API. Upload-to-persistence took 26.622 ms in the measured run. From submitting the question through retrieving its verified result, p50/p95 were 80.775/88.024 ms. Tool plus verifier p50/p95 were 16.455/20.040 ms. Execution outside the tool p50/p95 were 15.770/17.680 ms. FastAPI TestClient was the local transport for these measurements.

A burst of eight requests with four workers for one session produced two verified responses and six expected HTTP 429 responses under per-actor admission control. The accepted request latencies were 239.174/273.867 ms at p50/p95 for that two-request sample. Simulated provider failure returned deterministic abstention in 50.721 ms. Whole-process peak resident working set was 157,753,344 bytes across the benchmark, including Python, dependencies, SQLite and HTTP fixtures. Traced allocations describe isolated Python work and omit native allocations.
