# GOTHI Intelligence — Institutional Design System (White & Gold)

**Updated:** Mandatory White & Gold Institutional Upgrade (supersedes previous Navy-dominant theme)  
**Implementation:** `frontend/src/institutionalTheme.css` + `frontend/src/InstitutionalPrimitives.tsx` + `backend/gothi/studio_render.py` + `backend/gothi/exporting.py`

---

## 1. Visual Identity & Official Color Tokens

Derived directly from the authentic official GOTHI Gold Medallion emblem (`frontend/public/gothi-emblem.png`, preserved untouched). Combines crisp white surfaces, warm ivory backgrounds, restrained hairline borders, charcoal typography, and calibrated institutional gold accents for daily analytical clarity and boardroom presentation.

| Role | CSS Token | Hex | Contrast & Usage Guidance |
| --- | --- | --- | --- |
| Brand Gold (Primary Accent) | `--brand-gold` | `#B89A50` | Active navigation edge, KPI bottom signature bar, primary chart series, divider rules. |
| Brand Gold Deep (Primary CTA) | `--brand-gold-deep` | `#8C6B26` | Primary buttons with `#FFFFFF` text (`5.02:1` WCAG AA), PDF/Excel/PPTX headers. |
| Brand Gold Text (Small Readable Ink) | `--brand-gold-text` | `#6D5117` | Small gold text links, eyebrow badges, provenance chips (`6.3:1` on `#F5EFE2`, `7.2:1` on `#FFFFFF`). |
| Brand Gold Light (Secondary Accent) | `--brand-gold-light` | `#E8D9B5` | Secondary bar series, subtle active borders, vacant capacity ring. |
| Brand Gold Wash (Active Surface) | `--brand-gold-wash` | `#F5EFE2` | Active sidebar navigation highlight, governance guardrail callouts. |
| Primary Surface | `--surface-primary` | `#FFFFFF` | Cards, crisp white sidebar, crisp white top bar, tables, modals. |
| Page Canvas | `--surface-background` | `#FAF9F6` | Warm alabaster canvas reducing visual glare during extended analyst sessions. |
| Secondary Surface | `--surface-secondary` | `#F5F3EE` | Table headers, sub-tab strip track, neutral pills. |
| Default Border | `--border-default` | `#E9E5DC` | Restrained 1px hairline card, table, and layout dividers. |
| Primary Ink | `--text-primary` | `#25282D` | Headings, KPI figures, body text (`14.7:1` on white). |
| Secondary Ink | `--text-secondary` | `#596273` | Captions, metadata, axis ticks (calibrated from `#667085` for `>= 5.7:1` WCAG AA across `#FAF9F6`/`#F5F3EE`). |
| Status Positive (`الإيجابيات`) | `--status-positive` / `-ink` | `#16846B` / `#116854` | Positive findings dot, approved/complete status pills (`>= 6.2:1`). |
| Status Warning (`الملاحظات المزمنة`) | `--status-warning` / `-ink` | `#B7791F` / `#82530E` | Chronic observations dot, open reconciliation alerts (`>= 6.1:1`). |
| Status Critical (`الملاحظات الهامة والعاجلة`) | `--status-critical` / `-ink` | `#B93838` / `#992626` | Urgent observations dot, quarantined errors (`>= 6.6:1`). |
| Status Information (`الملاحظات الهامة وغير العاجلة`) | `--status-information` / `-ink` | `#3973AC` / `#255482` | Important non-urgent observations dot, informational callouts (`>= 7.3:1`). |

---

## 2. Typography, Directionality & Executive Shell

- **Typeface:** Bundled offline `'IBM Plex Sans Arabic', 'Segoe UI', Tahoma, sans-serif` (zero third-party CDNs).
- **Bilingual RTL/LTR:** Arabic (`ar`, `dir="rtl"`) default with instant toggle to English (`en`, `dir="ltr"`), logical CSS properties throughout, tabular numerals (`font-variant-numeric: tabular-nums`), and `<bdi>` wrappers on technical identifiers.
- **Executive Application Shell (`App.tsx`):**
  - Authentic GOTHI emblem + `GOTHI Intelligence` + `المكتب الفني — فريق تحليل البيانات` (`Technical Office — Data Analysis Team`).
  - Crisp white sidebar (`#FFFFFF`) with soft warm gold active indicator (`#F5EFE2` + `#B89A50`), 6 primary business sections (`مساحات العمل`), 2 role-gated supporting workspaces (`إدارة العمل`), and bottom contextual Copilot card (`المساعد التحليلي / GOTHI Copilot`).
  - Crisp white top bar with breadcrumb, working global workspace search, provenance pill, contextual Copilot trigger, Executive Presentation Mode toggle (`وضع العرض`), `AR / EN` switcher, and role-scoped profile menu.

---

## 3. Reusable World-Class Dashboard Primitives (`InstitutionalPrimitives.tsx`)

- `ExecutiveKpiCard` (signature gold bottom accent bar, optional `MiniSparkline`, status pill, provenance chip & click drill-down).
- `GroupedComparisonChart` (gold & warm-sand grouped bar chart with interactive tooltips and one-click accessible HTML table toggle).
- `CapacityDonutSummary` (crisp SVG donut summary with centered total and aligned legend).
- `HorizontalComparisonBars` (facility comparison bars supporting interactive cross-filtering and optional ratified bullet target markers).
- `ExecutiveObservationsList` (4 official observation categories driven by `OBSERVATION_CATEGORIES` with semantic color dots).
- `DataStatusStrip`, `SectionHeader`, `SubTabBar`, `ProvenanceChip`, `DomainUnavailablePanel`, `ClinicalContextBanner`.

---

## 4. Prohibited Visual Anti-Patterns

- No navy-heavy/dark generic dashboards or purple AI gradients.
- No metallic skeuomorphic effects, excessive drop shadows, or decorative gauges.
- No fabricated metrics, artificial charts for unavailable domains, or unapproved thresholds.
- No deprecated `السلبيات` / `Negative Findings` user-facing wording.
