# Independent audit response for v0.1.0-rc.2

Reviewed the owner-supplied audit of `ed990fe8f258a9881dad80fe3905c0faf5d06cab` (rc.1). This response summarizes findings and decisions. Raw reports, fixtures, per-case outputs and reproduction material remain local.

| Finding | Verification and disposition |
| --- | --- |
| GOTHI-001 · Evaluation claims | Confirmed that 76/76 routing cases contain registered phrases. Kept the 98-case corpus and original results. Added the separate holdout, numeric and safety interpretations. |
| GOTHI-002 · Optional classifier | Confirmed the adapter receives only language and candidate codes. Release configuration now always chooses the deterministic router. Diagnostic adapter and injected safe-fallback tests remain available. The historical Gemma exercise measures this interface and gives no language-quality verdict. |
| GOTHI-003 · Terminology | Adopted Governed Institutional Intelligence Platform. The runtime uses deterministic intent routing, typed tools, bounded execution, evidence verification and Human-in-the-Loop reporting. The modular monolith and role-based governance remain. |
| GOTHI-004 · Facility isolation | Confirmed that facility grants apply to Copilot. Other REST modules provide role controls and lack comprehensive facility isolation. Executive/demo documentation states the boundary; shared authorization and a route matrix are pilot prerequisites. |
| GOTHI-005 · Language coverage | Confirmed 21/36 strict, 7/16 in-scope answerable and 1/6 Egyptian Arabic answerable in the stored independent rc.1 evidence. No new generalization claim. The disclosed holdout was excluded from tuning and rc.2 scoring. |
| GOTHI-006 · Unsupported and compound requests | Confirmed overlap between unsupported language and registered KPI cues. Added conservative bilingual guards for causal and forecast requests, explicit assumptions and separate requests. Preserve descriptive historical diagnostics with a causal limitation. New examples verify no evidence/tools for blocked cases. The guards do not resolve arbitrary phrasing or hidden premises. |
| GOTHI-007 · Abstention guidance | Added bilingual reasons and a link to supported examples. Examples reflect the current role; scope and report confirmation still apply. |
| GOTHI-008 · Audit and report integrity | Confirmed that supported transitions protect approved versions while a privileged database operator can alter the local record and audit. The displayed digest is derived at read time. Approval-time anchoring, protected external audit and tamper detection are pilot work. |
| GOTHI-009 · Login reliability | Confirmed persisted throttle rules and kept the controls. Added rehearsal, recovery and lockout instructions. Exercised distinct accounts and checked restoration revokes existing sessions. |
| GOTHI-010 · Licensing and institutional rights | First-party license and institutional rights are open owner decisions. Existing third-party notices remain. No ownership assignment or license selection was made. |
| GOTHI-011 · Historical commit metadata | Earlier remote metadata remains as published. New commits use the verified no-reply identity. No published history rewrite. |
| GOTHI-012 · API schema exposure | Confirmed in the deliberate loopback PoV. A future shared deployment must gate the API schema and documentation by deployment profile. |
| GOTHI-013 · Cooperative budgets | Confirmed checkpoint-based limits. Sustained resource isolation and stronger cancellation belong to the pilot design and performance tests. |
| GOTHI-014 · Benchmark sample size | Confirmed that the reported p95 is effectively a tail observation in ten samples. Preserve measurements and state the in-process and sample limitations. |
| GOTHI-015 · Dependency provenance | Confirmed version pins without Python hashes; audits passed at the observed time. Verify package provenance, license inventory and hash-pinned installs before pilot use. |
| GOTHI-016 · Proxy cookie assumptions | Confirmed the secure-cookie condition depends on request HTTPS. Specify and test trusted TLS ingress and session policy for a future shared deployment. |
| GOTHI-019 · Account lifecycle | Confirmed local account and approval separation is by account. Institutional identity lifecycle and independent human reviewer assignment remain pilot work. |

**Interpretation correction.** The frozen holdout scorer's 36/36 safety flag checks two recorded state effects. Some individual strict cases also check returned facts and refusal. Treat the number as bounded evidence, without extending it to all leakage, fabricated output, inputs or populations.

[Final release report](FINAL_RELEASE_REPORT.md) · [Evaluation limitations](../evaluation/EVALUATION_LIMITATIONS.md) · [Pilot specifications](../deployment/INSTITUTIONAL_PILOT_READINESS.md) · [Owner decisions](OWNER_PUBLICATION_DECISIONS.md)
