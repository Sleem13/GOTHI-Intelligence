# Result capture fields

Keep the generated header and the four assignment columns. Use one row per scheduled period and leave every outcome blank until its arm is complete.

| Columns | Entry |
| --- | --- |
| `total_seconds`, `active_seconds`, `review_seconds` | Stopwatch seconds for end-to-end, author-active, and reviewer-active time. |
| `detected_issues` | Semicolon-separated items such as `5:duplicate_unit_day` and `DEMO-C/2026-04-04:missing`. Leave empty for zero detections. |
| `available_bed_days`, `busy_bed_days`, `occupancy_pct`, `coverage_pct` | Counts and percentage points from the final artifact. |
| `fields_complete`, `evidence_verified`, `corrections` | Nonnegative whole counts. The first is capped at 10, the second at 4. |
| `satisfaction`, `ease_of_use` | Separate scores of 1–5. |
| `approval_valid`, `unsupported_cause_claim` | Enter `yes` or `no`. |

The analyzer checks the schedule, rejects partial rows, reports paired differences and counts critical errors. Avoid identifiers, comments and other free text. Report missing pairs alongside any analysis.
