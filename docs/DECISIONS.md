# Architecture decisions

## Executive presentation

- ADR-019 — Render executive charts from existing approved-snapshot aggregates. Use native HTML controls and local chart drawing, and bundle Arabic typography with its license. Keep browser QA dependencies in development and exercise the built product against a disposable authenticated API on loopback. [Design and verification](reviews/EXECUTIVE_EXPERIENCE.md)

## Sprint 4 release decisions

- **ADR-018 — Public source publication.** The owner intentionally publishes vetted synthetic source and evidence in the public GitHub repository. Public application hosting, institutional data access and stable release approval require separate authorization. This supersedes the private repository requirement in ADR-003. [Standing authorization](../AGENTS.md)
- **Local demo isolation.** Use a fresh operator-only synthetic workspace with the standard authenticated loopback app and explicitly select the deterministic classifier.
- **Recovery.** Use consistent SQLite snapshots with version, required-table, consistency and relationship checks. Restore to a fresh database and revoke copied sessions. Require an infrastructure design for encrypted backup and tamper-resistant audit.
- **Classifier selection.** Use deterministic mode in release configuration. The experimental transport accepted only intent codes and language, so the historical response test does not establish model language quality. [Evaluation limitations](evaluation/EVALUATION_LIMITATIONS.md)
- **Business evidence.** Run a staged anonymous counterbalanced study with the same source corrections and separate review in both arms. The 50% time reduction target remains a hypothesis. [Study protocol](evaluation/BUSINESS_POV_STUDY.md)

## Earlier decisions
- ADR-001: Modular monolith; explicit interfaces for intake, quality, analytics and reporting. No microservices or orchestrator framework until measured need.
- ADR-002: CPU-first, deterministic KPI engine; no model dependency in critical path. Future optional read-only LLM gateway, disabled by default; bounded tools, source-backed narratives, no external data transfer without approval.
- ADR-003: Synthetic-only development. Bind the demo to localhost and exclude institutional files and secrets. Institutional ownership, access policies, data classification and audit approvals are pending. ADR-018 records the current source publication policy.
- ADR-004: SQLite with migrations for local persistence in Sprint 1/2; PostgreSQL for future multi-user deployment. FastAPI and React/TypeScript/Vite. No live integrations in first sprint.
- ADR-005: Feature branches, PR review and CI; no automatic merges. Add protected main if available under account plan. Release tag v0.1.0 only after PoV acceptance.
- ADR-006: Sprint 1 uses a bounded raw-file body and explicit JSON metadata. A preview performs the same validation as run creation and remains ephemeral. SQLite retains accepted normalized rows and redacted quarantine evidence. File digests and canonical column positions support provenance without retaining raw files, filenames or header text.
- ADR-007: Persist validation and analysis events in one SQLite transaction with run results and evidence. Run IDs are immutable at the API boundary. Each successful POST creates its own run. A future multi-user design must define actor identity, audit protection, retention and retry semantics before shared operation.
- ADR-008: Share deterministic KPI arithmetic with the existing seed endpoint and preserve its wire response. Versioned results distinguish an empty population (null sums and rates) from a reported zero (zero sums and undefined rates where the denominator is zero). A scope-end KPI uses only records for that date.
- ADR-009: Serve the Arabic UI and fonts locally and proxy its API calls to loopback. Keep the API index and OpenAPI available without a CDN. Official approval, report export, and institutional use require separate authorization and implementation.
- ADR-010: Keep browser reads same-origin explicitly in Vite development and preview. The API keeps its separate local Host and write-Origin checks. XLSX parsing preserves the distinction between error cells and ordinary values before domain validation.
- ADR-011: CI checks Python environment consistency, audits pinned Python dependencies in an isolated tool environment, and runs an explicit npm advisory check. Keep those checks within the read-only test workflow. Pin the GitHub-maintained Node.js 24 actions by commit and use the Ubuntu 24.04 hosted runner.
- ADR-012: Apply an additive SQLite v2 migration for demo identities, governance, audit and alerts. Leave v1 run contracts and evidence in place. Use offline Argon2id identities with opaque revocable sessions and server-side role checks.
- ADR-013: Freeze report evidence at draft creation. Sequence decisions in a write transaction, retain superseded versions, and apply the active blocking policy at approval with the rule set recorded in the audit trail.
- ADR-014: Use deterministic Arabic templates and emit local PDF and Excel views from the frozen snapshot. Render Arabic with fpdf2 and HarfBuzz. Serialize free-text Excel values as string cells. [Architecture](architecture/SPRINT_02_ARCHITECTURE.md)
- ADR-015: Use a closed typed Python agent registry and additive SQLite migration. Validate actor, scope, planned tools and evidence at the API and tool boundaries. Store a cooperative job lease and an audit summary without raw questions.
- ADR-016: Allow optional classification through a configured OpenAI-compatible endpoint over fixed intent codes. Preserve authoritative deterministic analytics, templates and verification, and require explicit confirmation for draft creation. [Runtime](architecture/AGENT_RUNTIME.md)
- ADR-017: Keep the supported upload contract capped at three fictional facilities and 90 days. Run larger fixtures in the separate internal benchmark using independent formula-based oracles.

## Command workspace projection

Use one authenticated server projection for registry-driven analysis, profiles, map indicators, comparisons and briefing. Store optional observations in new report snapshots to support immutable filtered views. Preserve older versions and withhold unavailable intersections. Bundle the map outline locally.


## Operational readiness rehearsal

Preserve SQLite serving behavior while validating a transactional PostgreSQL staging rehearsal. Fresh approvals bind the stored evidence snapshot to its digest. Previously approved snapshots record the more limited migration-baseline provenance. A separately retained audit receipt verifies the signed event prefix.

## Scoped dashboards and capacity simulation · 2026-12-06

Use the existing command projection for visual comparisons. Keep simulation inputs in the current component and source access on the server. Use a lazy local chart module with accessible text equivalents. Retain the approval workflow for official output. [Visual rationale](design/ADVANCED_VISUAL_INTELLIGENCE.md)

## Institutional production readiness · 2026-12-07

- **ADR-020 — Deterministic executive performance analytics and non-fabricated thresholds.** Compute facility scorecards, facility × day occupancy matrices, day-of-week utilization profiles, and decision-support findings deterministically on the server inside the facility-authorized `/v1/command/view` projection (`backend/gothi/performance.py`). Rank only facilities with 100% completeness to avoid coverage bias. Evaluate occupancy threshold breaches strictly against `policy.occupancy_threshold` from `/v1/governance/policy`; when unconfigured, emit an explicit informational notice rather than inventing institutional limits. Tag projections explicitly with `data_classification: "synthetic_demonstration"`.
- **ADR-021 — Bilingual Arabic (RTL) / English (LTR) UI and Executive Export Studio.** Provide zero-dependency React locale context (`frontend/src/i18n.tsx`) defaulting to Arabic RTL and dynamically toggling `document.documentElement.lang` and `dir`, with local-only preference persistence. Extend `StudioSpec` additively with `language: Literal["ar", "en"] = "ar"` and optional `"performance"` / `"geography"` sections so existing clients remain backward compatible. Render Excel (native OpenPyXL charts + formula-safe strings), PDF (fpdf2 vector charts + HarfBuzz Arabic shaping + LTR English), and PowerPoint (native editable python-pptx shapes, tables, charts, and speaker notes) offline with zero third-party cloud dependencies, and record export language and data classification in the local audit trail.
- **ADR-022 — Zero-dependency Arabic PNG contextual shaping (`backend/gothi/arabic_shape.py`).** Because standard Windows Pillow builds ship without `libraqm`, shape Arabic PNG infographic text deterministically using Unicode Arabic Presentation Forms-B (`\uFE70-\uFEFF`, verified 140 glyphs in bundled `NotoSansArabic.ttf`), Lam-Alef ligatures, paired bracket mirroring, and embedded LTR run preservation (including trailing `%` and negative numeric signs like `-12.35`) so Arabic PNGs render cleanly offline without native C dependencies.
- **ADR-023 — Sequential full-suite release-candidate verification and multi-agent GitHub continuity (`scripts/run_phase41_regression.py`, `scripts/verify_phase41_integrity.py`, `scripts/benchmark_scale.py`, `scripts/generate_acceptance_manifest.py`).** Require a single sequential final-commit regression run (avoiding Windows CPU contention between parallel pytest and Vitest suites), independent numerical/structural export integrity checks, local synthetic scale benchmarking, SHA-256 artifact manifests (`ACCEPTANCE_ARTIFACT_MANIFEST.json`), and non-destructive multi-worktree reconciliation before proposing a synthetic-scope release candidate Draft PR to `develop`.

## Institutional transformation discovery · 2026-12-09

- **ADR-025 — Phase A sanitized discovery boundary, additive institutional schema (`v5`–`v7`), and Critical Care first vertical slice.** Execute institutional discovery strictly offline and read-only (`scripts/discover_institutional_sources.py`), publishing only structural metadata, schemas, and 100% fictional synthetic fixtures to Git while keeping real institutional records, equipment serials, procurement values, and internal critiques out of version control. Preserve all existing `/v1/*` synthetic endpoints and `v1`–`v4` schema tables intact; introduce institutional registry, ingestion, reconciliation, KPI, findings, clarification, and follow-up entities via dedicated dialect-clean additive migrations (`v5`–`v7`) and `/v2/*` routes only after owner Phase A approval and live PostgreSQL CI verification of `feature/postgresql-serving-adapter` (`ed00037`). Enforce anchor-based Excel extraction (zero hardcoded row numbers), explicit consolidated/subtotal double-count exclusions, scoped source-authority reconciliation (Master Statistical Workbook authoritative for Critical Care only until broader rules are ratified), and `T3` vault isolation for sensitive equipment identifiers. [Institutional specifications](institutional/SOURCE_CATALOG.md)
