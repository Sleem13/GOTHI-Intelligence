# GOTHI Intelligence — Manual Microsoft Office Visual Acceptance Checklist

**Status:** `NOT VERIFIED` (Pending manual desktop inspection in Microsoft Excel & PowerPoint)
**Reason:** LibreOffice (`soffice`) and Microsoft Office desktop applications are not installed in this automated verification environment. Automated structural and numerical checks (`openpyxl`, `python-pptx`, SHA-256) passed, but **visual Microsoft Office compatibility is explicitly retained as pending** until an authorized reviewer completes this checklist.

**Artifacts to Open (generated locally via `python -m scripts.rehearse_acceptance`):**
- `docs/demo/ACCEPTANCE/exports/GOTHI_Executive_Performance_Report_AR.xlsx`
- `docs/demo/ACCEPTANCE/exports/GOTHI_Executive_Performance_Report_EN.xlsx`
- `docs/demo/ACCEPTANCE/exports/GOTHI_Executive_Presentation_AR.pptx`
- `docs/demo/ACCEPTANCE/exports/GOTHI_Executive_Presentation_EN.pptx`

---

## 1. Microsoft Excel Acceptance Checklist (AR & EN)

- [ ] Both `.xlsx` workbooks open cleanly in Microsoft Excel with zero repair prompts or security warnings.
- [ ] `GOTHI_Executive_Performance_Report_AR.xlsx` opens with Right-to-Left (RTL) sheet layout; `GOTHI_Executive_Performance_Report_EN.xlsx` opens with Left-to-Right (LTR) layout.
- [ ] `Executive Dashboard` sheet displays the GOTHI emblem, institutional header, classification banner, KPI summary (`480`, `343`, `71.46`, `100.0`), and 2 native editable charts without overlapping text or cells.
- [ ] Clicking either chart allows editing chart titles, axis labels, and series formatting directly in Excel.
- [ ] `KPI Summary`, `Executive Findings`, `Performance Scorecard`, `Geographic Overview`, `Facility Comparison`, `Daily Analysis`, `Authorized Source Data`, and `Report Metadata` sheets display cleanly with readable column widths, frozen headers, and conditional formatting scales.
- [ ] Print Preview (`Landscape`, fit-to-1-page-wide) renders cleanly with no clipped headers.

---

## 2. Microsoft PowerPoint Acceptance Checklist (AR & EN)

- [ ] Both `.pptx` decks open cleanly in Microsoft PowerPoint with zero repair prompts.
- [ ] Cover slide displays navy header band, gold accent bar, GOTHI emblem, crisp Arabic RTL / English LTR title, scope, approval version, and synthetic classification note without overlap.
- [ ] Slide 2 (`Executive KPI Summary` / `ملخص المؤشرات التنفيذية`) displays 4 editable KPI cards (`480`, `343`, `71.46`, `100.0`) with aligned typography.
- [ ] Slide 3 (`Decision-Support Findings` / `ملاحظات دعم اتخاذ القرار`) displays structured findings cards without text overflow.
- [ ] Facility Comparison and Daily Analysis slides contain **native editable PowerPoint charts** (clicking "Edit Data" opens the embedded Excel datasheet).
- [ ] Table slides (`Performance Scorecard`, `Geographic Overview`, `Approval History`, `KPI Dictionary`, `Authorized Source Data`) have readable navy headers, zebra rows, and no overlapping borders.
- [ ] All 12 slides contain populated Speaker Notes with scope and `SHA-256` evidence digest.

---

## 3. Sign-Off Record

- **Reviewer Name / Role:** ___________________________
- **Office Version & OS:** ___________________________
- **Date:** ___________________________
- **Outcome:** [ ] PASS  [ ] CONDITIONAL PASS  [ ] FAIL (attach screenshots of any layout defects)
