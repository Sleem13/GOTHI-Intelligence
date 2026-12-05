# Proof of Value specification — v0.1 proposed

## Business case
A daily capacity report is a documented recurring duty in the orientation material. Proposed PoV scope: three fictional units and 90 synthetic days; actual data definitions, approval, infrastructure capacity and baseline remain unconfirmed. No internal source documents belong in this repository.

## End-to-end workflow
Load CSV/XLSX with explicit mapping and file size/row caps → validate types and domain rules → quarantine invalid and duplicate rows → compute deterministic KPIs and completeness → render draft report with provenance → human review → export. No official automated distribution or clinical decisions. Missing/invalid data must not become zero. Reports display denominators, scope, timestamp, quality warnings, version and synthetic watermark. No real identifiers. No arbitrary SQL or shell tool execution.

## Provisional data contract
One aggregate row per fictional unit/day, fields unit, day (ISO date), beds (nonnegative integer), occupied (integer 0..beds). Exact institutional definitions and denominator need approval. Distinguish missing, invalid and reported zero. Quarantine all duplicate unit/date rows pending correction; do not guess correct record. Reject unknown units or dates outside expected scope. Weighted occupancy = sum occupied / sum beds × 100 over valid rows. Period sums represent bed-days, not physical beds. Latest day totals only refer to reporting units. Zero denominator = undefined. Completeness = valid unit-days / expected unit-days; never assume absent units submitted zero. Validate arithmetic against a frozen gold test set.

## UI requirements (future)
Arabic RTL, English toggle if feasible, responsive accessible design. Navy #102737, teal #087F83, gold #D4B46C, restrained healthcare style. Pages: dashboard, imports/quality, run detail, reporting/review; read-only bounded Copilot later. Empty/error/loading states, accessible contrast, no fake metrics, no fabricated patient data, no dummy success buttons. Synthetic mode clearly marked. Approval state durable; demo approval never official approval.

## PoV evaluation
Targets proposed: >=50% lower median report preparation time against manual baseline (paired same-input tasks, timing includes review); exact match on critical KPIs in frozen gold sample; >=95% recall of injected known issues, also report precision and per-rule results. Include test-set sizes, failure cases, invalid records, coverage, latency, CPU/RAM and environment. Synthetic-only tests prove feasibility; real institutional value requires authorized paired pilot. No claimed real impact until measured. Stop/go: no critical arithmetic mismatch, no unauthorized data egress, no report auto-approved. Actual thresholds and pilot units subject to approval.
