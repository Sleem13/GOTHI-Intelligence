# Sprint 4 independent security review

A separate read-only reviewer examined the local launcher, recovery, study tool, role boundaries, provider egress and GitHub workflow. The focused post-remediation run passed 20/20 using `python -m pytest -q tests/test_release_demo.py tests/test_copilot_security.py`. The reviewer also checked real loopback model inventory and rejected redirects, compressed payloads and oversized payloads in three synthetic transport checks. The final suite includes regressions for those three inventory cases.

| Finding | Disposition |
| --- | --- |
| SQLite recovery could accept missing governance tables and reactivate old sessions | Validate required tables by schema version, consistency and foreign keys; cap backup copying; clear copied sessions on restore. Regressions reject incomplete schema and show an old cookie receives 401 while fresh login can retrieve persisted data. |
| Optional diagnostic inventory lacked a wall-clock and raw-body guard | Inventory is loopback, bounded to two seconds and 64 KiB, accepts identity encoding, and rejects redirects. No raw questions or narrative data are sent to the model classifier. |
| Ambient provider settings could change the demo privacy profile | Native demo explicitly instantiates the deterministic provider. |
| Malformed numeric capture could echo arbitrary text | Analyzer errors identify the field without printing submitted text. |
| Supply chain and branch | Python and npm audits reported zero known vulnerabilities at the local review. CI has read-only repository contents permission, disables persisted checkout credentials, and has no deploy or artifact-upload steps. The standing owner policy authorizes sanitized public source publication with a separate publication audit. |

No unresolved material security defect was found for the isolated synthetic demo. The operator attests synthetic provenance. Existing facility grants govern Copilot; cross-module tenant isolation is pending. Plaintext SQLite snapshots and local audit must be protected by local OS access controls. Restored user roles and active status reflect the backup date. Institutional review and independent tamper-resistant audit remain required. [Pilot design](../deployment/INSTITUTIONAL_PILOT_READINESS.md)
