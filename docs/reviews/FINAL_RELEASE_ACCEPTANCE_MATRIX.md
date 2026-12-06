# Final release acceptance matrix

| Gate | rc.2 result | Verification |
| --- | --- | --- |
| Preserve original implementation history and corpus | Passed | Fast-forward candidate from the audited baseline. Original 98-case fixture unchanged. |
| Deterministic evaluation claims | Passed | 98/98 registered-phrase/end-to-end regressions, 76/76 routing, 38/38 numeric cases, and independent historical holdout documented separately. |
| Optional classifier configuration | Passed | Deterministic configuration with legacy local and external settings present. Injected diagnostic provider failures retain safe abstention. |
| Unsupported and mixed requests | Passed for tested inputs | Bilingual regressions for causal wording, forecasting, unsupported assumptions, and separate requests. No partial numerical answer on these cases. |
| Actionable answers and demonstration wording | Passed | Role-aware suggested questions, scoped results, reasons and link to suggestions. |
| Approval, PDF/XLSX, security and recovery | Passed on synthetic fixtures | Separate reviewer, API rules and both exports. Online Windows snapshot and session-clearing restore checked with the browser. |
| Executive demonstration | Pass for scripted Windows demo | All six suggested questions covered by the rehearsed author workflow and automated test; approval uses `A_corrected.csv`. Linux interactive walkthrough pending. |
| Owner intellectual-property decisions | Open | License, rights and notices require owner decision before stable release; sanitized candidate review can proceed. |
| Business value and natural-language generalization | Open | No participant outcomes and no new blind holdout. |
| Institutional pilot and production | NO-GO | Facility isolation, protected audit, identity and operational readiness remain prerequisites. |

[Audit response](FINAL_AUDIT_RESPONSE.md) · [Release evidence](FINAL_RELEASE_REPORT.md)
