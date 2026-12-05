# Copilot tool authorization matrix

| Capability | Tools | Admin | Analyst | Reviewer | Executive Viewer |
| --- | --- | --- | --- | --- | --- |
| KPI dictionary | `kpis` | Read | Read | Read | Read |
| Saved data and arithmetic | `runs`, `capacity`, `compare`, `trend`, `evidence` | Demo scope | Granted slice | Granted slice | — |
| Quality and alerts | `quality`, `alerts` | Whole run | Whole granted run | Whole granted run | — |
| Operational diagnosis | `trend` + `alerts` | Whole run | Whole granted run | Whole granted run | — |
| Approved executive evidence | `reports` | Visible approved report | Visible approved report | Visible approved report | Visible approved report |
| Review status and versions | `report_status` | Existing report roles | Own or released | Existing report roles | Released |
| Prepare a draft proposal | `evidence` | Whole run | Whole granted run | — | — |
| Confirm proposal | `draft` | Own proposal | Own proposal | — | — |
| Approve or supersede | — | Existing human report workflow | — | Existing human report workflow | — |

All report tools require full facility grants for the immutable report scope and the Sprint 2 report visibility rules. Status results expose fields such as version and lifecycle state. Approved numerical summaries use the verified immutable evidence snapshot. If a text question names facilities or dates, the names and dates must match the explicit scope controls. Unknown or out-of-scope identifiers are denied.

Admins inherit all three synthetic units. Other roles begin with zero Copilot facility grants. Admins can assign these grants in the agent control center. They govern Copilot; existing Sprint 2 role behavior remains available in the original screens and endpoints. Staff see their own execution metadata, while admins can view all execution metadata and stop active jobs. Only the creating actor can retrieve execution results or confirm a proposal, and scope is rechecked.
