# Synthetic operational readiness rehearsal

## Facility and evidence controls

The Windows backend suite passed 82 tests in 219.46 seconds. A separate route-scope regression passed in 7.65 seconds. The integrity, command projection and backup tests previously passed 15 tests in 8.86 seconds. Approval evidence, scoped reads and an independently retained audit receipt have separate trust boundaries. See [the operational runbook](../deployment/OPERATIONAL_READINESS.md).

## Repeatable measurements

Run `python -m scripts.benchmark_executive_pov --repetitions 10` and `python -m scripts.benchmark_scoped_reads` from the root. Measurements used Python 3.12.10, SQLite 3.49.1, four logical CPUs on Windows, synthetic data and temporary local databases.

| Operation | Median ms | 95th percentile ms |
|---|---:|---:|
| CSV intake | 29.846 | 42.638 |
| Excel intake | 56.454 | 88.950 |
| Report approval | 25.035 | 39.852 |
| PDF export | 1520.835 | 2185.915 |
| Excel export | 252.973 | 420.819 |
| Executive workflow | 2461.279 | 3134.528 |
| Scoped dashboard read | 85.65 | 253.68 |

The executive workflow used 12 facility-days at three synthetic facilities. Of eight concurrent Copilot submissions with four workers, three completed and five returned the configured HTTP 429 response. Backup took 28.785 ms and restore took 33.378 ms. The restored digest matched. Peak process RSS was 171,900,928 bytes. The separate dashboard test validated 75.68% weighted occupancy across 40 reads with four workers, measured 33.92 requests/second, and recorded peak RSS of 151,617,536 bytes.

## Recovery and release limits

The PostgreSQL CI job exercises a fresh local server, transactional import, integrity validation, rollback and dump/restore. Consult the run for the exact commit to establish its result. The application still serves SQLite. The Windows machine lacked a running PostgreSQL service or container engine. These small synthetic workloads establish development-machine baselines. Institutional identity integration, independently administered encrypted archives and key management, representative operating loads, disaster recovery approval and institutional authorization remain pending. Institutional pilot and production remain **NO-GO**.
