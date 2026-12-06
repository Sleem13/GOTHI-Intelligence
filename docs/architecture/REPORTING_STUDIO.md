# Reporting Studio

## Acceptance contract

An authenticated user selects an approved, frozen version and a facility/date slice. Verify 333 occupied and 440 available bed-days for the independent two-facility fixture, or 75.68% weighted occupancy. Generate editable Office files, an Arabic PDF and local figures from the same projection. Check file contents, visual rendering, scope revocation, job cancellation and absence of external references. Institutional rollout requires separate operational and governance gates.

## Generation lifecycle

Each application process permits two concurrent renderer children. A child receives the frozen synthetic projection through standard input and emits at most 12 MiB on standard output. `GOTHI_STUDIO_RENDER_TIMEOUT_SECONDS` defaults to 60 and accepts integers from 1 through 120. The parent terminates and waits for an overdue child. After an interrupted generation, history or a subsequent job request marks an abandoned claim failed after the deadline plus five seconds. Create a new job to retry. Cancellation prevents artifact publication, including when a child is already rendering. A running child can occupy its slot until completion or its deadline.

Retention defaults to 60 minutes, configurable via `GOTHI_STUDIO_RETENTION_MINUTES` from 1 through 1440. Expired items immediately become inaccessible. History, job creation and generation clean up expired rows. Physical recovery from SQLite pages or backups is outside this synthetic retention policy.
