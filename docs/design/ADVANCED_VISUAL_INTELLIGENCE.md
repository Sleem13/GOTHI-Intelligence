# Advanced visual intelligence

The executive command center reads the authenticated command projection. Capacity, facility performance, geography, quality and briefings share its facility grants, selected period and source revision. Reporting uses the existing review state machine. Operations shows counts from the authorized execution history. Their provenance stays visible in presentation mode. The login, sidebar and favicon use the owner-provided 447 × 447 emblem. It is served locally (329,567 bytes) with no embedded metadata. The existing RTL interface, local Arabic typeface and executive gallery supplied the layout baseline.

## Chart inventory

| View | Measure and interaction |
| --- | --- |
| Executive | Weighted occupancy area and line by day, coverage and trend sparklines. Undefined values break the line. |
| Capacity | Donut of occupied and remaining bed-days, daily occupancy heatmap and keyboard-accessible date filtering. Comparable periods require the server's equal-length coverage guard. |
| Facility | Stacked bed-day bars on a shared scale. The scatter uses available bed-days horizontally and weighted occupancy vertically. Each facility has a text equivalent and profile link. |
| Quality | Accessible table of valid, expected, missing and invalid days plus completeness. Drill down to a facility or inspect source evidence. |
| Geography | Locally bundled synthetic facility map and equivalent directory. |
| Reporting and operations | Existing review timeline, execution history and counts for visible workflow states. |

There are no approved institutional targets in the contract. The capacity scenario holds occupied bed-days fixed and changes available bed-days in memory. A nonpositive denominator or capacity below observed occupancy produces an undefined result. The corrected exercise contains 343 occupied out of 480 available bed-days. Adding 20 yields 68.6%. The simulation never writes a report or submits a run.

## Presentation and dependencies

Use the presentation control in capacity, facility performance or coverage for scoped slides. Arrow keys change slides, Escape exits, and notes are optional. The browser can print the dashboard or save a PDF. Each chart has text values or a table with the same data. Only the compact-density preference is persisted. The charts use HTML, CSS and local SVG. Apache ECharts supports accessibility descriptions and decals, but these small fixed encodings already have precise DOM alternatives and require no new runtime or license artifact. No ECharts bundle was built or benchmarked. [Apache ECharts accessibility guide](https://echarts.apache.org/handbook/en/best-practices/aria/)

## Reproduction and results

Run from the repository root with the development dependencies installed and the frontend built:

```sh
npm --prefix frontend run test
python -m scripts.benchmark_visual
python -m scripts.benchmark_executive_pov --repetitions 10
python -m scripts.rehearse_ui --visual --ui-port 4173 --browser "<local Chromium executable>" --screenshots docs/demo/SCREENSHOTS/ADVANCED_ANALYTICS
```

Windows 11, Python 3.12.10, SQLite 3.49.1, four logical CPUs. The Windows Edge rehearsal passed 16 executive steps, six viewport sizes, 42 automated axe checks, PDF/XLSX signature checks and recorded zero page errors. The visual journey checked actual fullscreen entry/exit, keyboard slide navigation, saved density, cross-filtering and simulation arithmetic. 22 frontend unit tests passed. Automated scanning does not establish screen-reader usability. [Nine application captures](../demo/SCREENSHOTS/ADVANCED_ANALYTICS/README.md)

| Synthetic measurement | Observed result |
| --- | --- |
| 100 warm serial authenticated command views via in-process TestClient | 3.297 s total, 30.33 requests/s, p50 30.691 ms, p95 47.456 ms; peak process working set 151,355,392 bytes |
| 10 corrected executive workflows, including exports | p50 1,759.851 ms, p95 1,929.785 ms; peak process working set across the complete benchmark 175,214,592 bytes |
| Burst of 8 Copilot requests with 4 workers | 3 accepted, 5 HTTP 429 responses, 0 unexpected errors |
| Initial JavaScript, Vite gzip estimate | 95.11 kB baseline, 96.13 kB candidate |
| Initial CSS, Vite gzip estimate | 7.86 kB baseline, 8.07 kB candidate |
| Lazy visual JavaScript and CSS | 3.34 kB and 1.46 kB respectively |

These measurements use one local synthetic fixture and include in-process request serialization. The rehearsal checks local browser interaction. Neither estimates institutional production capacity. The visual milestone is proposed for synthetic acceptance. Shared authorization, infrastructure qualification, independent institutional assessment and pilot approval have separate gates.

The unchanged backend suite passed 79 tests. The deterministic Copilot evaluation passed its 98 regression cases. These results cover the existing regression corpus.
