# Sprint 1 security review

- **Review date** December 5, 2026, Africa/Cairo.
- **Verified application commit** `50edc15`.
- **Boundary** Single workstation, loopback, synthetic aggregates.

This pass reviewed Git objects and configuration, HTTP and workbook intake, validation and SQLite boundaries, browser traffic and external dependencies independently of the KPI review. It used synthetic fixtures only.

## Findings and remediation

| Finding | Evidence on starting implementation | Remediation and verification |
| --- | --- | --- |
| S-01, Vite allowed unrelated loopback origins to read API responses | A GET through development Vite with `Origin: http://localhost:9999` returned that value in `Access-Control-Allow-Origin`. The direct backend rejected a foreign write Origin with 403. | Disabled CORS explicitly on both Vite server types. A config regression tests both. The same live cross-origin probes on dev and preview returned no allow-origin header. The same-origin browser flow still worked. |
| S-02, common artifact types escaped Git ignore rules | `git check-ignore --no-index` omitted `.db-wal` and Excel macro/binary workbook extensions. | Added database journal, SHM and WAL patterns and `.xlsm` and `.xlsb`. Repeated the ignore check and reviewed index and history file names. |
| F-01, Excel type integrity | An error-typed numeric-looking cell could influence a reported KPI. | The XLSX parser retains the distinction between Excel errors and values. The backend regression checks the redacted issue and corrected totals. |

## Controls verified

| Area | Evidence |
| --- | --- |
| Secrets and sensitive files | Reviewed every reachable commit and current tracked paths using `git log --all --name-only`, `git ls-files` and pattern scans with `git grep -I -l -E`. The scan found no matching credential patterns, patient data, local databases, raw data files, or institutional attachments in the reviewed history. This is a targeted scan, with no claim that every possible secret format can be detected. Three evidence JPEGs were captured from synthetic application views and inspected before staging. |
| Validation and leakage | Enforced supported media type, field mapping, explicit synthetic attestation, date scope, three fictional IDs, typed values, route and pagination constraints. Invalid values and headers were absent from API errors and from the raw SQLite bytes in the retention test. Request-body access logging was disabled on the isolated service. |
| Upload resources | Verified the 1 MiB streamed cap and 1,000 source-line cap through regression tests. A local incomplete-body request returned `408 upload_timeout` in 10.03 s. ZIP preflight checks 32 entries, 8 MiB expanded content, allowable codecs, unique member names and actual cell coordinates. Tests rejected unsupported ZIP compression and oversized expanded content. |
| Traversal and spreadsheet execution | Upload API has no destination path. XLSX members are read in memory with an allowlist. Rejected an archive containing an unexpected parent-directory member. The XLSX preflight rejects formulas, macros, external relationships and XML DTDs. The tests exercised formula and macro rejection. CSV cells enter strict field validation and no spreadsheet or export workflow executes them. Sprint 2 export will need a separate formula-injection review. |
| SQLite and status integrity | SQL arguments are bound and SQL statements are fixed. No analyst-supplied SQL or paths reach persistence. Reopened stored runs, verified valid-row evidence and origin-safe provenance, checked atomic rollback after a failed evidence write, and verified four concurrent complete run creations. Status events can be edited by someone with OS-level access to the SQLite file. |
| Dependency risk | `npm --prefix frontend audit --audit-level=low` and the clean lockfile install reported zero known vulnerabilities. `python -m pip_audit -r constraints.txt --no-deps --disable-pip` using pip-audit 2.10.1 returned no known vulnerabilities in the pinned set. `python -m pip check` passed. Advisory databases and pattern scans have coverage limits. Python pins are version constraints without hashes. |
| Network and AI separation | Local API, UI and fonts use the loopback stack. Deterministic analytics execute without an LLM. No model SDK, external AI configuration, unbounded tool execution or narrative generation participates in the workflow. Package registry/advisory checks used public dependency metadata. |
| CPU and memory | On the Windows review host, 20 warm loopback requests per operation yielded median/p95 of 8.1/8.9 ms for the stateless seed and 22.2/24.9 ms for native-date XLSX preview. The Uvicorn process peak working set observed across the session was about 58 MiB. These are small local spot checks. Sustained-load, adversarial resource ceilings and institutional workloads remain unmeasured. |

## Residual risk

The attestation is operator supplied. It cannot determine whether a compatible record came from a real system. The localhost API has no user identity, role enforcement, tamper-resistant audit, retention automation or built-in storage encryption. Do not expose the API or use institutional data until those controls and approvals exist. Private repository visibility and GitHub permissions do not replace application-level governance.
