# Sprint 1 functional review

- **Review date** December 5, 2026, Africa/Cairo.
- **Starting implementation** `422308c`.
- **Verified application commit** `50edc15`.
- **Environment** Windows, Python 3.12.10, SQLite 3.49.1, Node.js 26.1.0, npm 12.1.0, Chromium via the Codex in-app browser.

## Method and results

Reviewed AGENTS.md, the original specification, CODEX_START.md, the roadmap, every tracked source/configuration directory and the existing tests. Ran the original checkout first. Tested the remediated application through a live Uvicorn instance, a Vite development server, and a separately started Vite preview. The test server used an isolated temporary SQLite database. Verified browser actions and rendered values before taking screenshots.

| Check | Starting implementation | Verified application |
| --- | --- | --- |
| `python -m pytest -q` in the Python 3.12 environment | 24 passed | 27 passed |
| `npm --prefix frontend test` | 3 passed | 6 passed |
| `npm --prefix frontend run lint` | Passed | Passed |
| `npm --prefix frontend run typecheck` | Passed | Passed |
| `npm --prefix frontend run build` | Passed | Passed |
| `npm --prefix <fresh-temp-directory> ci` from copied package and lock files | — | Installed 236 packages, exit 0 |
| `python -m pip check` | Passed | Passed |
| Live application | Uvicorn `127.0.0.1:8011` and Vite development `127.0.0.1:5173` started | Development flows repeated. Built assets and live saved data loaded under Vite preview at `127.0.0.1:4174` |

The first defect-focused check failed 1 backend test and 2 frontend tests on the starting code. One intermediate typecheck caught an invalid test-selector option. The test code was corrected, and the complete final suite passed. The production preview was read-tested at an isolated alternate port. Browser writes were exercised at the supported development origin.

## Independent KPI calculation

The expected values below were calculated from explicitly selected valid input rows, with decimal division independent of application analytics. A live HTTP check compared these values with the persisted objects after a backend restart.

| Fixture | Occupied / available bed-days | Expected weighted occupancy | Valid / expected unit-days | Expected completeness |
| --- | ---: | ---: | ---: | ---: |
| Seed, 3 fictional units × 90 days | 13,254 / 17,760 | 74.63% | 267 / 270 | 98.89% |
| Independent CSV fixture | 100 / 160 | 62.50% | 4 / 9 | 44.44% |
| Independent XLSX fixture | 60 / 110 | 54.55% | 3 / 4 | 75.00% |

For the CSV, the included source rows were 2, 3, 6 and 8. Their pairs of available and occupied counts were (100, 50), (10, 10), (50, 40) and (0, 0). The duplicate key contributed neither of its two rows. The quality view reported two invalid unit-days and three missing ones. The XLSX included (100, 50), (10, 10) and (0, 0). Line 5 was quarantined because 8 occupied beds exceeded a capacity of 7. Both imports had one valid latest-day reporter with zero beds and undefined occupancy. The seed end-date occupancy was 139 / 200 = 69.50%. The tests also verified that an unreported end date yields null totals, and that zero valid rows yields null period totals.

## Browser execution

- Loaded the empty database and checked the new-run action. Created the deterministic demo and verified the Arabic KPI cards, scope and draft indicator.
- Previewed and saved a real UTF-8 CSV file, and inspected duplicate issues, an invalid bed count, the out-of-scope unit, valid source rows and distinct missing and invalid gaps.
- Previewed and saved an XLSX workbook with native Excel dates. Verified the quarantined source line, reloaded the page and confirmed saved data. After remediation, retried the import after both a local mapping error and a real backend header mismatch.
- Checked the dashboard and quality view at 1280 × 900 and the dashboard at 390 × 844. Observed `lang="ar"`, `dir="rtl"` and no document-level horizontal overflow at 390 pixels. Browser console reported no warning or error on the final successful flows and on the built preview. The held-request UI test verified loading before the empty result. The integration tests verified atomic run creation, rollback on evidence failure, four distinct concurrent creates and `validated → analyzed` audit events.

## Defects and scope

- **F-01, Excel error cell entered KPIs.** The parser discarded Excel cell type. In the regression, the invalid value had a numeric-looking payload, so occupancy was 55% instead of the independently expected 20%. The parser now preserves the error classification and records the affected field and source line.
- **F-02, misleading import message.** A mapped Arabic header triggered a generic connection error before the API received a request. The form now checks the existing ASCII header contract and displays Arabic guidance. The corrected flow accepts supported headers.
- The API exposes durable event order and a final analyzed state. The UI shows loading, save progress and the draft state. It has no audit timeline. Official reporting, persisted human approval, safe export, identity/RBAC and a bilingual toggle are outside the Sprint 1 acceptance scope.

## Screenshots from the running application

![Desktop dashboard showing the persisted XLSX result](evidence/dashboard.jpg)

![Data-quality view showing the quarantined source line](evidence/quality.jpg)

![Mobile Arabic RTL dashboard](evidence/mobile.jpg)
