# GOTHI Intelligence — Visual & Accessibility Acceptance Report

**Theme:** Premium White & Gold Institutional Design System (Derived from Official GOTHI Emblem)  
**Terminology Standard:** Official `الملاحظات` / `Observations` Standard Verified in Live DOM  
**Data Classification:** 100% Fictional Synthetic Demonstration Data (`DEMO-*`, `SYN-*`)

---

## 1. Real-Browser Verification Scope

Executed against the production Vite bundle (`frontend/dist`) backed by a live local Uvicorn/FastAPI server using headless Google Chrome (`playwright-core` + `axe-core` WCAG 2.0/2.1 A/AA/2.2 AA).

### Multi-Viewport & Bilingual Matrix (`scripts/rehearse_b2_redesign.py`)

| Screenshot | Viewport | Locale / Dir | Horizontal Overflow | WCAG 2.1 AA Violations | Console / Network Errors | Key Verifications |
| --- | --- | --- | ---: | ---: | ---: | --- |
| [01_EXECUTIVE_OVERVIEW_1920_AR.png](../demo/PHASE_B2/screenshots/01_EXECUTIVE_OVERVIEW_1920_AR.png) | `1920 × 1080` | `ar` / `rtl` | `0 px` | `0` (`31` checks passed) | `0` | White sidebar + GOTHI emblem + Technical Office subtitle, 6 executive nav items, KPI cards with bottom gold rule & sparkline, grouped comparison chart, daily trend chart, capacity donut, facility cross-filter bars, `الملاحظات التنفيذية` 4-category list, honest domain availability, Studio export toolbar |
| [02_PRESENTATION_MODE_1440_AR.png](../demo/PHASE_B2/screenshots/02_PRESENTATION_MODE_1440_AR.png) | `1440 × 900` | `ar` / `rtl` | `0 px` | `0` (`29` checks passed) | `0` | Distraction-free Executive Presentation Mode (`data-presentation="true"`), clean gold hairline banner, full-width visual hierarchy |
| [03_EXECUTIVE_OVERVIEW_1440_EN.png](../demo/PHASE_B2/screenshots/03_EXECUTIVE_OVERVIEW_1440_EN.png) | `1440 × 900` | `en` / `ltr` | `0 px` | `0` (`31` checks passed) | `0` | Full LTR logical mirroring, English official terminology (`Important & Urgent Observations`, `Chronic Observations`, `Important & Non-Urgent Observations`, `Positive Findings`), zero clipped labels |
| [04_TABLET_FINDINGS_768_AR.png](../demo/PHASE_B2/screenshots/04_TABLET_FINDINGS_768_AR.png) | `768 × 1024` | `ar` / `rtl` | `0 px` | `0` (`23` checks passed) | `0` | Responsive single-column tablet top header collapse, full-width 4-category observations board with semantic status dots (`#B93838`, `#B7791F`, `#3973AC`, `#16846B`), governance guardrail notice |
| [05_CRITICAL_CARE_1366_AR.png](../demo/PHASE_B2/screenshots/05_CRITICAL_CARE_1366_AR.png) | `1366 × 768` | `ar` / `rtl` | `0 px` | `0` (`29` checks passed) | `0` | Admin 6 + 2 sidebar (`إدارة ومراجعة البيانات`, `الإعدادات والصلاحيات`), balanced 3 × 2 filter bar, live Phase B `/v2` readiness cards, clinical-context mortality guardrail, honest C1 KPI gate |

Raw machine-readable QA output: [b2_visual_qa_report.json](../demo/PHASE_B2/screenshots/b2_visual_qa_report.json).

---

## 2. WCAG Contrast Calibrations Performed During Visual Acceptance

1. **Small-Text Gold Accent Calibration:** Automated `axe-core` flagged `#8C6B26` over `#F5EFE2` (`4.36:1`) on `.inst-pill.gold`, `.inst-eyebrow`, and table-header `.text-button` links. Introduced `--brand-gold-text: #6D5117` (`6.3:1` over `#F5EFE2`, `7.2:1` over `#FFFFFF`) while retaining `#B89A50` for structural accents and `#8C6B26` for large/white-ink CTA buttons (`5.02:1`).
2. **Active Contextual Copilot Card:** Adjusted active `.sidebar-copilot-card[aria-pressed="true"]` to `#73561C` background with `#FFFFFF` text (`6.8:1`).
3. **Tablet Collapse (`<= 820px`):** Collapsed `.shell` to single column and hid `.sidebar-copilot-card` when the mobile/tablet menu drawer is closed (`data-expanded="false"`).
4. **WCAG 2.5.3 Label-in-Name:** Removed redundant `aria-label` override on `.va-heat` buttons in `VisualAnalytics.tsx` so visible button text matches the accessible name across all 42 `rehearse_ui --visual` scans.

---

## 3. End-to-End CI Browser & White-and-Gold Export Verification

- **`scripts/rehearse_ui.py --visual`:** **PASS** — `16-step executive rehearsal; 6 viewports; 42 axe scans; PDF/XLSX signatures; 0 page errors.`
- **`scripts/rehearse_studio.py`:** **PASS** — `authorized preview, actual native deck download, mobile width and automated accessibility.`
- **`scripts/rehearse_phase_b.py`:** **PASS** — 4 Data Hub screenshots (`AR RTL` + `EN LTR`), 0 serious axe violations, 0 px overflow.
- **White & Gold Sample Synthetic Exports (`docs/demo/PHASE_B2/exports/`):**
  - [synthetic_monthly_ar.png](../demo/PHASE_B2/exports/synthetic_monthly_ar.png) — Verified Arabic RTL White & Gold executive summary with authentic GOTHI emblem, Technical Office subtitle, gold KPI bottom bars, and SHA-256 provenance footer.
  - [synthetic_monthly_en.png](../demo/PHASE_B2/exports/synthetic_monthly_en.png) — Verified English LTR White & Gold executive summary.
  - [synthetic_monthly_ar.svg](../demo/PHASE_B2/exports/synthetic_monthly_ar.svg) & [synthetic_monthly_en.svg](../demo/PHASE_B2/exports/synthetic_monthly_en.svg).
  - Full 10-artifact manifest (including verified `.pdf`, `.xlsx`, `.pptx` byte sizes & SHA-256 digests): [export_verification_manifest.json](../demo/PHASE_B2/exports/export_verification_manifest.json).
