# Sprint 2 acceptance matrix

| Requirement | Evidence | Result |
| --- | --- | --- |
| Sprint 1 complete CI before Sprint 2 | Baseline `1570acc`, remote backend and frontend green | Pass |
| Private main/develop and default main | Refs verified after fast-forward | Pass |
| Required branch checks enforcement | Current private-repository plan cannot enforce rulesets | Conditional |
| SQLite backwards compatibility | Version-1 synthetic rows and summary retained and readable after version-2 upgrade | Pass |
| KPI definitions and independent numeric results | Registry 1.0.0, 333/440 bed-days, 8/8 coverage, separate per-group expectations | Pass |
| Auth and role separation | API RBAC, CSRF, expiry, revocation and negative tests | Pass |
| Audit and source trace | Actor/correlation, safe rejection, review decisions, export and source rows | Pass |
| Report workflow and blocking policy | Separate reviewer, out-of-order/concurrent decisions, revisions and supersession | Pass |
| Arabic PDF and workbook | Rendered PDF QA, six RTL worksheets, formula-like strings remain text | Pass |
| Alerts | Invalid and missing cases, threshold/pair logic, tested acknowledgment | Pass |
| RTL and responsive UI | Live import, author submission, reviewer approval, executive read-only evidence | Pass |
| Synthetic evaluation and paired protocol | Five reproducible trials, small gold set, protocol specified | Pass |
