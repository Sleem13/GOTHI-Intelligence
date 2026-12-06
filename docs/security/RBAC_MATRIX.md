# Local demonstration access

| Operation | Admin | Analyst | Reviewer | Executive Viewer |
| --- | --- | --- | --- | --- |
| Read KPI registry and active provisional thresholds | Yes | Yes | Yes | Yes |
| Read saved runs and quality evidence | Yes | Yes | Yes | Released report snapshots |
| Preview, import or generate persisted runs | Yes | Yes | — | — |
| Create a report, submit or revise own versions | Yes | Yes | — | — |
| Read all report versions and export visible evidence | Yes | Own or released | Yes | Approved or superseded |
| Review queue, request changes, approve | Other author | — | Other author | — |
| Read and acknowledge alerts | Yes | Yes | Yes | — |
| Read application audit and manage local users or policy | Yes | — | — | — |

The local Host guard and write-Origin allowlist apply before routing. Health, the offline API reference and login are public on loopback. Other versioned operations require a valid session, an explicit role and, for state changes, a session-bound CSRF header. Resource checks run server-side. A caller without access to an individual report receives 404.

Passwords use Argon2id. Bootstrap is environment-based and is applied only to an empty users table. Session cookies are HttpOnly and SameSite=Strict, with Secure enabled on HTTPS. The server stores a SHA-256 digest of the opaque random session token. Sessions expire after eight hours. Logout and deactivation revoke sessions. Failed login budgets are six per username and 40 across the app per five-minute window. Actor IDs, correlation IDs and non-sensitive outcome metadata are stored in SQLite.

This access model is for synthetic data on loopback. Institutional use requires an identity provider, MFA and recovery, TLS, facility-level permissions, retention and protected audit outside the operator's control. A local administrator or filesystem owner remains privileged.
