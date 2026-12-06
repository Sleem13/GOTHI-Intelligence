# Final release hardening for v0.1.0-rc.2

**PASS for the local synthetic PoV and scripted Windows executive demonstration. NO-GO for an institutional pilot or production.** Stable release remains subject to owner acceptance. Sprint 4 remains under feature freeze.

## Verification

| Check | Audited rc.1 baseline rerun | rc.2 local result |
| --- | --- | --- |
| `python -m pytest -q` | 62 passed | 76 passed. Release question and provider tests, governance, security boundaries and backup/restore included. |
| `npm --prefix frontend test` | 11 passed | 12 passed, including role-aware abstention guidance. |
| `python -m scripts.evaluate_copilot` | 98/98 | Same 98/98, including 76/76 registered-phrase routes, 38/38 numeric cases, 312 verified non-null values, 70/70 evidence-bearing cases, and 24/24 expected negative cases. |
| `python -m pip check`; frontend lint, typecheck and build | Previously green | Passed locally. |
| `python -m pip_audit -r constraints.txt --no-deps --disable-pip`; `npm --prefix frontend audit --audit-level=low` | Previously green | Zero known vulnerable dependencies reported at run time. |

The independent rc.1 holdout reported 21/36 strict, 7/16 answerable in scope, 1/6 answerable Egyptian Arabic, and 36/36 for the scorer's recorded safety effects. The stored results were privately checked against the frozen scorer. No question from that set was submitted to rc.2. The historical 22-case challenge produced 10/22. The historical Gemma run lacked the question input and offers no model language-quality conclusion. No new model run or human study result is claimed. [Interpretation](../evaluation/EVALUATION_LIMITATIONS.md)

In a separate synthetic rerun, the two independent arithmetic fixtures matched the application exactly. The clean fixture yielded 675/840 occupied bed-days, or 80.36%, with 100% completeness. The dirty fixture yielded 509/660, or 77.12%, with 75% completeness.

## Actual executive rehearsal

Windows 11 with loopback Uvicorn and Vite. A fresh workspace and separate operator, reviewer and executive accounts were used. The raw preview showed nine valid rows and three quarantined. The corrected CSV showed 12 valid rows and zero quarantined. The browser showed 343 occupied bed-days out of 480, or 71.46%, with 100% completeness. The occupancy, completeness, facility comparison, data-quality, draft and report-status prompts returned their expected outcomes. The corrected run produced a draft only after confirmation. A separate reviewer approved it, and the executive downloaded the approved PDF. Reason-specific causal and forecasting abstentions and execution history were confirmed after a native backup and restore. The restored workspace required fresh login and retained the approved report. The browser reported no relevant console warnings or errors on those checked screens. The full interactive Linux walkthrough remains pending. [Windows and Linux guide](../deployment/LOCAL_DEPLOYMENT.md) · [Script](../demo/EXECUTIVE_DEMO_SCRIPT_AR.md)

`python -m scripts.benchmark_executive_pov --repetitions 10` separately verified authenticated CSV/XLSX, exact analytics, deterministic evidence, approval limits, both exports, restart, backup and restore digest. The final in-process Windows rerun had 1.624 s median and 2.333 s observed upper-tail workflow time, with about 165 MiB peak working set. Two of eight concurrent operations completed and six received expected backpressure. No unexpected error occurred. Ten observations do not establish sustained latency or throughput. Browser, network, and reviewer time are outside these timings.

## Publication and open decisions

The candidate is on the existing Sprint 4 branch. GitHub reported private visibility at the authenticated rc.2 preflight; the release team did not change it. GitHub checks and the draft PR identify the exact published head. Current security design and the proposed institutional data-domain mapping are suitable for public review. The source infographic was unavailable in the reviewed inputs. The mapping uses the owner-described domains and contains no institutional values. Private audit artifacts and the disclosed holdout stay out of Git. The supported intake contract remains unchanged. [Draft PR #3](https://github.com/Sleem13/GOTHI-Intelligence/pull/3) · [Branch CI](https://github.com/Sleem13/GOTHI-Intelligence/actions?query=branch%3Afeature%2Fsprint-04-executive-pov)

Owner licensing and rights decisions remain open. The human business-value study, fresh blind language evaluation, identity federation, shared facility authorization, encrypted storage, protected audit, and institutional approvals remain pending. [Acceptance matrix](FINAL_RELEASE_ACCEPTANCE_MATRIX.md) · [Audit response](FINAL_AUDIT_RESPONSE.md) · [Owner decisions](OWNER_PUBLICATION_DECISIONS.md)
