# Report approval and evidence

| From | To | Actor and condition |
| --- | --- | --- |
| New report | DRAFT | Admin or analyst selects a persisted analyzed run |
| DRAFT | SUBMITTED | Author submits the version |
| SUBMITTED | CHANGES_REQUESTED | Separate reviewer or admin submits a nonblank comment |
| SUBMITTED | APPROVED | Separate reviewer or admin approves after the active quality rules pass |
| APPROVED | SUPERSEDED | System marks the old version when a successor is approved in the same transaction |

Authors can create a successor from CHANGES_REQUESTED or APPROVED using the selected analyzed run. The successor begins as DRAFT. A published version remains visible while its successor is being reviewed. Earlier versions retain their evidence digests and review decisions. Self-review and out-of-order state transitions fail. Competing approval requests serialize on SQLite, and the stale decision receives HTTP 409.

The report holds the synthetic run and original source digest when available, explicit period and coverage, KPI definitions, results at period/facility/day level, valid source lines, issues, gaps, alerts and limitations. The snapshot digest identifies the stored evidence. Approval uses the current blocking policy and records its rule codes in the approval audit event. To resolve blocked quality, import corrected synthetic data and create a new version. An alert acknowledgment records review of the alert.

PDF and XLSX project the same snapshot and identify the report, version, current lifecycle status and report generation time. Unapproved output is marked as draft or under review, and superseded output is identified as historical. Authorization applies to both export endpoints. All approvals are demonstration decisions.
