# Synthetic proof of value benchmark

Run from the checkout with the locked Python environment.

```powershell
$out = Join-Path ([IO.Path]::GetTempPath()) 'gothi-sprint02-render'
python -m scripts.evaluate_sprint02 --exports-to $out
```

The script uses a temporary database, generated credentials, two fictional units and four days. It first validates a dirty fixture, then runs five clean import → analytics → report → submit → independent review → PDF/XLSX workflows.

| Check | Independent expected value | Actual |
| --- | --- | --- |
| Weighted occupancy | (300 + 33) ÷ (400 + 40) × 100 = 75.68% | 75.68% |
| Completeness | 8 valid unit-days ÷ 8 expected = 100% | 100% |
| Quality | Duplicate lines 4 and 10, overcapacity line 9, unknown unit line 11 | 4 TP, 0 FP, 0 FN |
| Evidence | Eight valid source rows, lines 2–9 | Eight retained |
| Approval | Author denied, separate reviewer approves | Observed on every trial |

| Step | Median wall time (ms) |
| --- | ---: |
| Parse and validate only | 0.64 |
| Analytics only | 0.07 |
| Import, validate, analyze and persist | 21.73 |
| Draft snapshot | 20.11 |
| Independent approval | 20.81 |
| Arabic PDF | 848.27 |
| Excel | 125.97 |

Five workflow repetitions used 4,328.12 ms of process CPU time. The isolated parse-and-compute trace peaked at 28,678 bytes of Python allocations. Execution used Windows, Python 3.12 and an Intel Core i7-6600U (2 cores, 4 threads). The wall-clock values include local API/test transport where applicable. The trace excludes native allocations, browser memory and full-process RSS. These values describe one small synthetic scenario.

## Manual-versus-assisted protocol

1. Build multiple matched synthetic variants with independently scored expected KPIs, source references and marked defects. Give both arms the same task, acceptance rubric and report template.
2. Use a randomized counterbalanced crossover. Each participant completes manual spreadsheet/report work and the assisted flow on different equivalent fixtures, after equal familiarization.
3. Measure active operator time and end-to-end elapsed time separately, including quality investigation, approval waiting, corrections and export. Capture arithmetic and traceability errors and agreement with the expected issue list.
4. Compare paired median times with dispersion and uncertainty. Report any missing sessions and the rubric results alongside time. The proposed 50% reduction is a hypothesis to test, without a measured manual comparator in this sprint.
