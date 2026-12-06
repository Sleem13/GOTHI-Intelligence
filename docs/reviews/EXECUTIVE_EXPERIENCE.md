# Executive experience review

**Scope** · Local, synthetic executive demonstration. The redesign starts from reviewed RC.2 `8a62556cc4a570e54b0ab53f5c8ddb12c5b5eb93`. At branch creation, PR #3 was an open draft targeting `develop`, with successful backend and frontend checks. The repository had no stable tag or published release. The redesign PR also targets `develop` and includes the pending RC.2 ancestry. Review the visual delta against RC.2, and coordinate integration of PR #3 before merging. [RC.2 review](https://github.com/Sleem13/GOTHI-Intelligence/pull/3)

## Before and after

| Surface | RC.2 | Redesign |
| --- | --- | --- |
| Sign-in | Single form and a technical demo label | Arabic sign-in, bilingual institutional identity, keyboard-operable password visibility and existing throttling |
| Executive dashboard | Latest approved report with stacked evidence tables and a small daily bar display | Approved-version selector, dated facility scope, four shared KPIs, an interactive time series, facility comparison, quality and alerts |
| Workspace | Expanded desktop navigation and inline account controls | Role-filtered navigation, collapsible desktop rail, compact mobile navigation, breadcrumbs and an account menu |
| Intake and quality | Upload form and preview in sequence | Saved dataset library, five intake stages, file picker/drop target, explicit mapping and attestation, preview and source-row review |
| Copilot | Prompt form and inline technical references | Suggested questions, scoped bilingual answers, a native modal evidence drawer and labeled source records |
| Reports and operations | Status tables and raw capability names | Evidence-backed report timeline, author/reviewer decisions, Arabic capability summaries, durations and verification outcomes |

[Before and after screenshots](../demo/SCREENSHOTS/ENTERPRISE_UI/README.md)

## Design system and information boundaries

The shell uses institutional navy `#102737`, teal `#087F83`, gold `#D4B46C`, canvas `#F4F7FA` and white surfaces. IBM Plex Sans Arabic regular and semibold ship locally with their OFL notice. English falls back to local system UI fonts. Logical spacing and layout properties follow RTL. Copilot controls switch to LTR for English. Tabular figures, persistent provenance, scoped tables, state text, status messages and native dialogs support evidence review.

The executive dashboard reads approved report snapshots. Staff see run-level metrics and quality controls according to their role. Grouped facility and day values come from the snapshot service. A missing daily rate breaks the chart line. The accessible value readout distinguishes undefined observations from zero. The chart shows up to 14 days, and the evidence table covers the full snapshot. Older versions are available in the paginated reporting center.

No application endpoint, database migration, upload limit, KPI formula, access grant, authentication control or report state transition changed. The experimental classifier remains disabled. No runtime chart or UI framework was added. Playwright Core and axe-core are development dependencies used for the rehearsal. [Font license](../../frontend/public/licenses/IBM-Plex-Sans-Arabic-OFL.txt)

## Verification

| Check | Outcome |
| --- | --- |
| `python -m pytest -q` | 76 passed on RC.2 and the redesign, including authentication and governance regressions |
| `npm --prefix frontend test` | RC.2 had 12 passing tests. The redesign has 15, covering password visibility, rail access, drawer open/close, undefined/zero chart data and the existing flows |
| `npm --prefix frontend run lint`, `run typecheck`, `run build` | Passed |
| `python -m pip check`, `npm --prefix frontend ls --offline --depth=0` | Dependency consistency passed |
| `pip-audit -r constraints.txt --no-deps --disable-pip`, `npm --prefix frontend audit --audit-level=low` | No known vulnerabilities reported in the audited dependencies |
| `python -m scripts.evaluate_copilot` | 98/98 regressions, 76/76 registered-phrase routing cases, 38/38 numeric cases, 312 checked values, 70 evidence cases, 24 expected negatives |
| `python -m scripts.rehearse_ui --browser <executable>` | Local production build and real FastAPI API, 16-step flow, 6 dashboard viewports, 23 axe scans, verified PDF/XLSX signatures, zero uncaught page errors or outside-origin browser requests |

The raw CSV yielded nine valid and three quarantined rows. The corrected drop yielded twelve valid and zero quarantined. The displayed 343 occupied bed-days divided by 480 available bed-days gave **71.46% weighted occupancy** and **12/12 facility-days gave 100% completeness**. The facility comparison measured DEMO-A 70%, DEMO-B 78.12% and DEMO-C 62.5%. The rehearsal queried the approved snapshot and the staff run, restricted an English comparison to two facilities, verified abstention without facts, cancelled a draft proposal, confirmed a separate draft, submitted it and approved it with a different synthetic reviewer account. Both downloads were read and their file signatures checked. A follow-up on the same disposable workspace verified alert acknowledgement, unchanged policy save, synthetic account creation and deactivation, a Copilot facility grant, a blocked seeded report, a reviewer request for changes and the author’s new draft version. Switching between two approved reports retained keyboard focus.

### Independent visual and keyboard review

The second reviewer inspected the old and new images and used a separate Chromium frontend with intercepted synthetic fixtures to test edge cases. All six requested viewport sizes had RTL document direction and no document-level horizontal overflow. The 14-day fixture exercised a missing rate, zero and dense equal-rate points. Chart-local scrolling kept the measured adjacent point spacing at least 27 CSS pixels on the narrower screens. Keyboard tests exercised compact navigation, choosing the active destination, password visibility, changed report versions and English Copilot. At 390 pixels, Tab and Shift+Tab moved within the evidence dialog, while Escape restored focus to its opener. The independent probe complements the real API rehearsal.

Review led to corrections for report selector focus during asynchronous loading, touch target size, import step duplication, native file label duplication, mixed-direction scope dates, sidebar focus contrast and readability of source hashes. Selected measured contrast ratios were 14.28:1 for navy on canvas, 5.51:1 for muted text on canvas, 6.65:1 for primary button text, and 7.71:1 for the gold sidebar focus ring on navy. The automated scans used tagged WCAG A/AA rules through 2.2. Screen reader certification, physical-device testing and full WCAG conformance remain open.

### Reproduce

Install the pinned Python development requirements and frontend lockfile, then build the frontend. The rehearsal uses port 5173, an ephemeral loopback API port, a disposable synthetic database and one installed Chromium-family browser. It creates temporary credentials in memory. It stops its own servers and discards its temporary exercise after completion.

```powershell
npm --prefix frontend ci
npm --prefix frontend run build
python -m scripts.rehearse_ui --browser "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"
```

```sh
npm --prefix frontend ci
npm --prefix frontend run build
python -m scripts.rehearse_ui --browser "$(command -v google-chrome)"
```

To regenerate the evidence on a reviewed checkout, append `--screenshots docs/demo/SCREENSHOTS/ENTERPRISE_UI`. Historical RC.2 captures are kept under `before/`.

### Build impact and release limits

Vite reported RC.2 JavaScript at 87.27 kB gzip and CSS at 5.78 kB gzip. The redesign measures 90.82 kB and 7.25 kB respectively. The two Arabic WOFF2 faces total 88.52 kB on disk, compared with the former 165.96 kB Arabic variable WOFF2 asset. Actual font transfer depends on browser format and text. Browser rendering latency, sustained throughput and human task time have no new measured baseline.

**Verdict** · Ready for the scripted local synthetic executive demonstration. Stable acceptance remains with the owner. Institutional pilot readiness remains **NO-GO**. Facility grants constrain the Copilot only, local SQLite and audit storage are operator-editable, and the human value study and a fresh blind language evaluation remain pending. [Audit response](FINAL_AUDIT_RESPONSE.md) · [Evaluation limits](../evaluation/EVALUATION_LIMITATIONS.md)
