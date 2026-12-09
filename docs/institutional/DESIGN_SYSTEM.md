# GOTHI Intelligence — Institutional Design System

**Checkpoint:** B2 — Product Refocusing & Executive Dashboard Redesign  
**Implementation:** `frontend/src/institutionalTheme.css` + `frontend/src/InstitutionalPrimitives.tsx` (layered over bundled `@fontsource/ibm-plex-sans-arabic` and existing base stylesheets).

---

## 1. Visual Identity & Color Tokens **[Confirmed Requirement]**

Designed for institutional authority, clinical clarity, and executive legibility — explicitly avoiding generic AI purple/neon aesthetics, decorative gauges, or cluttered card grids.

| Role | Token | Hex | Contrast & Usage Guidance |
| --- | --- | --- | --- |
| Institutional Navy (Primary Chrome) | `--inst-navy` | `#102737` | Sidebar navigation, primary headings, executive dark bands (`14.7:1` on white). |
| Deep Navy Surface | `--inst-navy-deep` | `#0B1C28` | Sidebar hover/active accent & dark header edge. |
| Restrained Gold Accent | `--inst-gold` | `#B89648` | Active sidebar edge indicator, subtle executive section rules, institutional emblem framing. |
| Warm Gold Tint | `--inst-gold-soft` | `#F8F2E4` | Provisional/synthetic governance notices and controlled institutional callouts (paired with `#5E430F` text, `>= 7.1:1`). |
| Clinical Teal (Primary Action) | `--inst-teal` | `#08676A` | Primary CTA buttons, active tab indicators, deterministic KPI figures (`6.5:1` on white). |
| Neutral Canvas | `--inst-canvas` | `#F4F6F8` | Page background for calm, low-fatigue analytical scanning. |
| Elevated Surface | `--inst-surface` | `#FFFFFF` | Analytical panels, data tables, executive KPI strips (`1px solid #D8E2E7`). |
| Subtle Surface | `--inst-surface-alt` | `#F8FAFB` | Filter bars, status strips, table headers, provenance drawers. |
| Primary Ink | `--inst-ink` | `#102737` | Body copy, primary values, table data. |
| Muted Ink | `--inst-muted` | `#4A606D` | Captions, metadata, helper labels (`6.4:1` on white, WCAG AA+). |
| Semantic Success | `--inst-ok` / `--inst-ok-bg` | `#175C49` / `#E9F5F0` | Validated batches, approved reports, positive findings (`الإيجابيات`). |
| Semantic Warning | `--inst-warn` / `--inst-warn-bg` | `#714D0D` / `#FCF4E3` | Open reconciliation items, provisional definitions, important non-urgent items. |
| Semantic Critical | `--inst-danger` / `--inst-danger-bg` | `#88252E` / `#FDF0F1` | Urgent negative findings (`السلبيات هامة وعاجلة`), quarantined errors, unavailable services. |
| Focus Ring | `--inst-focus` | `#006E99` | `3px solid` outline with `2px–3px` offset on all keyboard-focusable controls. |

---

## 2. Typography & Bilingual RTL/LTR Rules

- **Primary Font Family:** `'IBM Plex Sans Arabic', 'Segoe UI', Tahoma, sans-serif` — bundled locally via `@fontsource/ibm-plex-sans-arabic` (zero external CDN requests; works completely offline).
- **Directionality:**
  - Arabic (`ar`) is default with `<html lang="ar" dir="rtl">`.
  - English (`en`) switches `<html lang="en" dir="ltr">` dynamically via `LocaleProvider`.
  - All spacing, borders, margins, and alignment use CSS logical properties (`margin-inline-start`, `padding-inline`, `border-inline-start`, `inset-inline-end`) so layouts mirror cleanly without horizontal overflow.
- **Numeric Precision:** All KPI figures, percentages, dates, and table columns enforce `font-variant-numeric: tabular-nums` and wrap technical identifiers (`DEMO-A`, SHA-256 prefixes, `REC-CC-01`) in `<bdi>`.
- **Type Scale:**
  - Page Title (`h1`): `clamp(1.45rem, 2.1vw, 1.95rem)`, weight `700`, line-height `1.32`.
  - Section Title (`h2`): `1.08rem`, weight `600`, line-height `1.45`.
  - Executive KPI Value: `clamp(1.6rem, 2.3vw, 2.25rem)`, weight `700`, tabular numerals.
  - Body / Table Text: `0.9rem`–`0.95rem`, line-height `1.6`.
  - Metadata / Provenance Chips: `0.78rem`–`0.82rem`, weight `600`.

---

## 3. Institutional Branding Preservation

- The existing official emblem asset (`frontend/public/gothi-emblem.png`) is preserved untouched in the sidebar header and sign-in screen.
- No unauthorized replacement logos, decorative illustrations, or third-party badges are introduced.

---

## 4. Layout Grid, Spacing & Responsive Breakpoints

- **Shell Grid:** `248px minmax(0, 1fr)` desktop sidebar + fluid content area capped at `1480px` (`padding-inline: clamp(1rem, 2.5vw, 2.25rem)`).
- **Compact Rail:** `72px minmax(0, 1fr)` when user toggles collapse (`طي القائمة` / `Collapse menu`).
- **Presentation Mode (`data-presentation="true"`):**
  - Activated from the executive top bar (`عرض تقديمي` / `Presentation Mode`).
  - Collapses the left navigation sidebar, widens content to `100%`, emphasizes KPI legibility and executive headers, and displays a restrained gold presentation banner with one-click exit (`إنهاء العرض التقديمي` / `Exit Presentation`).
- **Validated Breakpoints (Zero Horizontal Overflow):**
  - `1920 × 1080` (Full HD executive display)
  - `1440 × 900` (Standard analyst laptop)
  - `1366 × 768` (Compact office workstation)
  - `768 × 1024` (Tablet portrait — responsive collapsible navigation drawer, 2-column KPI grid)
  - `390 × 844` (Mobile fallback — single-column stack)

---

## 5. Reusable Institutional Component Primitives (`InstitutionalPrimitives.tsx`)

1. **`ExecutiveKpiCard`**: Displays a single verified KPI with Arabic/English title, formatted value (explicitly distinguishing `0`, `—` undefined, and unavailable), supporting subtitle, semantic state pill, optional provenance chip, and optional click-to-drill-down action.
2. **`SectionHeader`**: Standardized institutional header with domain eyebrow tag, concise title, description, and right/end-aligned primary actions.
3. **`SubTabBar`**: Accessible horizontal sub-navigation (`role="tablist"` or `<nav>`) used inside consolidated workspaces to eliminate sidebar sprawl while keeping every analytical workflow one click away.
4. **`DataStatusStrip`**: Compact governance bar showing current reporting period, data source provenance (synthetic vs institutional), validation/completeness status, and open reconciliation count.
5. **`DomainUnavailablePanel`**: Honest, structured empty/deferred state for unimplemented domains (Medical Activity, Waiting Lists, Equipment Intelligence) or gated KPI panels — lists required source templates, target phase, and actionable navigation to Data Management without fabricating any metrics or charts.
6. **`ProvenanceChip`**: Compact clickable badge linking a displayed metric or table directly to its calculation snapshot, source document, or cell provenance view.

---

## 6. Explicitly Prohibited Visual Anti-Patterns **[Confirmed Requirement]**

- No generic AI gradients, glowing borders, or chat-first landing pages.
- No decorative radial gauges or speedometer widgets.
- No repeated identical charts on the same screen.
- No fabricated numbers, placeholder percentages, or unapproved red/amber/green institutional performance thresholds.
- No disabled/non-functional buttons masquerading as working controls.
- No raw internal database IDs, prompt parameters, or developer jargon in executive views.
