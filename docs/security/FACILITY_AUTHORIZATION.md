# Facility authorization

A local session supplies the actor identity. Server-side grants come from the active account and the administrator-managed facility assignments. Admins have the three synthetic facilities. A new non-admin account starts with an empty scope. Existing explicit grants are reused. An operator must assign the intended scope before using previously role-only workflows.

## Route matrix

| Surface | Required facility coverage | Enforcement |
| --- | --- | --- |
| Run history | Entire source | Filter before ordering, pagination and total counts. |
| Run details, valid rows, quality issues and missing days | Entire source | Check grants in the database read transaction before returning persisted totals or counting evidence. |
| Preview, file import and seeded run | Entire declared source | Check scope before parsing and analysis. Recheck at preview or persistence. |
| Alerts and acknowledgments | Entire originating source | Filter before pagination. Check within the acknowledgment transaction. This also covers alerts with no individual facility. |
| Report listing and direct version access | Entire frozen snapshot | Filter by role, status, ownership and snapshot scope before pagination or rendering. |
| Draft and revision | Entire new source and revision parent | Check source before aggregation and parent before revision. |
| Review, submission and supersession | Entire affected version | Check in the transition transaction. Author/reviewer separation and quality gates still apply. |
| PDF and XLSX downloads | Entire frozen snapshot | Read authorized version and revalidate grants and status when recording a completed export. |
| Command runs, comparisons, maps and briefing | Selected authorized facilities | Intersect server grants with source before aggregation. Approved snapshot selection also requires coverage of the entire report. |
| Copilot answers and confirmation | Tool-specific role and authorized scope | Enforce current account grants for evidence, retrieval and draft confirmation. |
| Identity administration, policy and global governance audit | Existing administrative roles | Global administration remains separate from facility analytics. KPI definitions are shared metadata. |

The command workspace provides filtered views of mixed-source runs. Legacy whole-resource representations require complete coverage because totals, unattributed issues and report decisions can describe multiple facilities. Unavailable or unknown resource IDs return the same resource-level error. Use the local administration screen to grant facilities to analysts, reviewers and executives before a demonstration.

## Evidence and remaining decisions

The route regression in `tests/test_facility_boundary.py` exercises grant changes through authenticated HTTP clients. Existing tests exercise immutable reports, command projections, Copilot scope, role checks and CSRF controls. These are synthetic local checks. Institutional role mapping, external identity provisioning, protected infrastructure and pilot approval remain separate prerequisites.
