# Command center feature candidate

Base develop commit `871ad749a16a9d5b82285d00979c6468056c026a` includes the reviewed RC.2 and Enterprise UI heads via PRs #3 and #4. Stable v0.1.0 points to main commit `b4ef947e982af67cc7e71cf40f6c24ae1e7325c6`. Work is isolated on `feature/next-generation-command-center`.

| Executed local check | Result |
| --- | --- |
| Python 3.12, `python -m pytest -q` | 79 tests passed |
| `npm --prefix frontend test` | 19 tests passed |
| `npm --prefix frontend run lint`, `run typecheck`, `run build` | Passed |
| `python -m pip check`, pinned constraints pip-audit and npm audit | Consistent dependencies. Audits reported zero known vulnerabilities. |
| `python -m scripts.evaluate_copilot` | 98/98 known regression cases, 76/76 registered routing cases and 312 verified values |
| Windows Edge, `python -m scripts.rehearse_ui --next-generation --browser PATH --screenshots docs/demo/SCREENSHOTS/NEXT_GENERATION` | Synthetic browser journey and historical workflow, six viewport sizes, 37 axe scans, PDF/XLSX downloads, zero page errors |

The main JS bundle measures 95.11 kB gzip against 90.82 kB at v0.1.0. Main CSS measures 7.86 kB against 7.25 kB. Geographic rendering loads separately at 2.30 kB JS and 0.87 kB CSS gzip.

During integration TypeScript caught a report-key type mismatch, lint caught an unstable loader dependency, and an obsolete navigation test fixture used the wrong catalog shape. The report client now accepts the precise key, the loader uses a scalar query, and the navigation test supplies the current catalog contract. An intermediate browser run used a built client older than its dialog assertion and timed out. The gate was rerun from a fresh production build.

Independent visual review identified mobile filter density, missing fallback region labels and unequal coverage in facility rankings. Phone filters now collapse, profiles use the available registry region, and rankings require complete coverage. The final security reviewer independently ran the three authorization regressions and found no material disclosure in the new paths.

The local synthetic scenario is suitable for demonstration. The desktop screenshot index includes the baseline comparisons and a mobile capture. The user-supplied visual reference was unavailable. The demonstration remains Arabic-first. Existing English Copilot support is retained. Authorization outside the new modules retains the documented limitations. Institutional pilot and production remain NO-GO. Final owner acceptance is separate.

[Screen captures](../demo/SCREENSHOTS/NEXT_GENERATION/README.md) · [Demo instructions](../demo/NEXT_GENERATION_DEMO_AR.md) · [Scoped endpoint design](../security/FACILITY_AUTHORIZATION.md)
