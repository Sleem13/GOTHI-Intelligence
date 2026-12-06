# Command workspace authorization

Both command endpoints obtain identity from the authenticated server session and reload the active account and its facility grants. Admin has the existing administrative scope. Other accounts require explicit grants.

| Surface | Boundary |
| --- | --- |
| Catalog and map | Only granted registry entries. The executive catalog lists approved snapshots. |
| Run, directory, drill-down and briefing | Project the intersection of the source and actor grants before computing numerical aggregates. Explicit unavailable facility requests fail closed. |
| Approved versions | Require APPROVED status and permission for the whole snapshot. Reconstruct a filtered view only from the frozen evidence. |
| Audit | Command view reads and denied resource reads produce audit events. Role and grant decisions stay on the server. |

The new endpoints share a read model. The legacy REST modules retain their documented facility-isolation limitations. Local SQLite and audit storage remain operator-editable. Institutional pilot and production remain NO-GO.
