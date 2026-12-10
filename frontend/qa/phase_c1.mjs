import assert from 'node:assert/strict'
import { mkdirSync, writeFileSync } from 'node:fs'
import { join } from 'node:path'
import { createRequire } from 'node:module'
import { chromium } from 'playwright-core'

const require = createRequire(import.meta.url)
const axe = require('axe-core')

const url = process.env.QA_URL || 'http://127.0.0.1:4173'
const browserPath = process.env.QA_BROWSER
const outputDir = process.env.QA_OUTPUT
const executiveSecret = process.env.QA_EXECUTIVE
const analystSecret = process.env.QA_ANALYST

if (!browserPath || !outputDir || !executiveSecret || !analystSecret) {
  throw new Error('Missing QA_BROWSER, QA_OUTPUT, QA_EXECUTIVE, or QA_ANALYST')
}

mkdirSync(outputDir, { recursive: true })

const report = {
  viewports_verified: [],
  screenshots: [],
  axe_checks: [],
  interaction_checks: {},
  console_errors: [],
  external_requests: [],
}

async function auditScreen(page, label, filename, expectedDir = 'rtl') {
  await page.evaluate(() => window.scrollTo(0, 0))
  await page.waitForTimeout(100)
  await page.evaluate(() => document.fonts.ready)
  const metrics = await page.evaluate(() => ({
    lang: document.documentElement.lang,
    dir: document.documentElement.dir,
    width: window.innerWidth,
    height: window.innerHeight,
    scrollWidth: document.documentElement.scrollWidth,
    clientWidth: document.documentElement.clientWidth,
  }))
  assert.equal(metrics.dir, expectedDir, `Expected dir=${expectedDir} on ${label}, got ${metrics.dir}`)
  const bodyText = await page.evaluate(() => document.body.innerText)
  for (const deprecated of ['السلبيات', 'سلبيات', 'Negative Findings', 'Urgent Negatives', 'Chronic Negatives']) {
    assert.ok(!bodyText.includes(deprecated), `Deprecated terminology "${deprecated}" rendered on ${label}`)
  }
  const overflowPx = Math.max(0, metrics.scrollWidth - metrics.clientWidth)

  await page.addScriptTag({ content: axe.source })
  const axeResult = await page.evaluate(async () => {
    const res = await window.axe.run(document, {
      runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'] },
    })
    return {
      passes: res.passes.length,
      violations: res.violations.map(v => ({
        id: v.id,
        impact: v.impact,
        nodes: v.nodes.length,
        help: v.help,
        targets: v.nodes.slice(0, 3).map(n => n.target),
      })),
    }
  })

  if (filename) {
    const full = join(outputDir, filename)
    await page.screenshot({ path: full, fullPage: true, animations: 'disabled' })
    report.screenshots.push({ label, file: filename, viewport: `${metrics.width}x${metrics.height}`, dir: metrics.dir })
  }

  const serious = axeResult.violations.filter(v => v.impact === 'serious' || v.impact === 'critical')
  report.axe_checks.push({
    label,
    viewport: `${metrics.width}x${metrics.height}`,
    dir: metrics.dir,
    overflow_px: overflowPx,
    passes: axeResult.passes,
    serious_count: serious.length,
    violations: axeResult.violations,
  })
  report.viewports_verified.push(`${metrics.width}x${metrics.height} (${label})`)
}

async function signIn(page, username, password) {
  await page.locator('input[name="username"]').fill(username)
  await page.locator('input[name="password"]').fill(password)
  await page.getByRole('button', { name: 'دخول' }).click()
  await page.waitForSelector('#workspace-nav')
}

async function signOut(page) {
  await page.locator('.profile summary').click()
  await page.getByRole('button', { name: /خروج|Sign out/ }).click()
  await page.locator('input[name="username"]').waitFor({ state: 'visible' })
}

const browser = await chromium.launch({ executablePath: browserPath, headless: true })
try {
  const ctx = await browser.newContext({ viewport: { width: 1920, height: 1080 }, locale: 'ar-EG' })
  const page = await ctx.newPage()
  page.setDefaultTimeout(15000)

  await page.route('**/*', route => {
    const origin = new URL(route.request().url()).origin
    if (origin === url) return route.continue()
    report.external_requests.push(origin)
    return route.abort()
  })
  page.on('pageerror', err => report.console_errors.push(String(err)))

  await page.goto(url, { waitUntil: 'networkidle' })
  await signIn(page, 'demo-executive', executiveSecret)
  page.on('console', msg => { if (msg.type() === 'error') report.console_errors.push(msg.text()) })

  // 1. Open Critical Care workspace as Executive — verifies approved snapshot loads automatically
  await page.locator('#workspace-nav button[aria-label="الرعايات"]').click()
  await page.getByRole('table', { name: 'مصفوفة إشغال المنشأة × التخصص' }).waitFor({ state: 'visible' })
  await page.waitForTimeout(300)

  // Verify clinical-context guardrail, official observation category, and golden KPI values
  const textAr = await page.evaluate(() => document.body.innerText)
  assert.ok(textAr.includes('ضابط سياق إكلينيكي'), 'Missing clinical-context mortality disclaimer')
  assert.ok(textAr.includes('الملاحظات الهامة والعاجلة'), 'Missing official observation category')
  assert.ok(textAr.includes('الإيجابيات'), 'Missing Positive Findings category')
  assert.ok(textAr.includes('لقطة معتمدة'), 'Executive must see approved snapshot status')
  report.interaction_checks.executive_approved_snapshot = true

  await auditScreen(page, 'Critical Care Dashboard 1920x1080 AR RTL', '01_CRITICAL_CARE_DASHBOARD_1920_AR.png', 'rtl')

  // 2. Click the >100% Cardiac Cath ICU cell at 1440x900 to verify Cell-Level Provenance Modal
  await page.setViewportSize({ width: 1440, height: 900 })
  await page.getByRole('button', { name: /١٠٣٫٢٣٪.*SYN-HOSP-NORTH|103\.23%.*SYN-HOSP-NORTH/ }).click()
  await page.getByRole('dialog', { name: 'مرجع خلية الرعايات والأدلة' }).waitFor({ state: 'visible' })
  await page.waitForTimeout(250)
  const dialogText = await page.getByRole('dialog').innerText()
  assert.ok(dialogText.includes('DOC-01'), 'Provenance dialog must cite DOC-01 Master workbook')
  assert.ok(dialogText.includes('RESOLVED'), 'Provenance dialog must show REC-CC-01 resolution')
  report.interaction_checks.cell_level_provenance_modal = true

  // Capture non-fullPage screenshot so the modal overlay is crisp and centered
  const modalFile = '02_CRITICAL_CARE_PROVENANCE_1440_AR.png'
  await page.screenshot({ path: join(outputDir, modalFile), fullPage: false, animations: 'disabled' })
  report.screenshots.push({ label: 'Cell-Level Provenance Modal 1440x900 AR RTL', file: modalFile, viewport: '1440x900', dir: 'rtl' })

  await page.getByRole('button', { name: 'إغلاق' }).click()
  await page.getByRole('dialog', { name: 'مرجع خلية الرعايات والأدلة' }).waitFor({ state: 'hidden' })

  // 3. Switch to English LTR at 1440x900 and verify mirrored layout + golden numbers
  await page.click('button.lang-toggle')
  await page.waitForFunction(() => document.documentElement.dir === 'ltr')
  await page.waitForTimeout(250)
  const textEn = await page.evaluate(() => document.body.innerText)
  assert.ok(textEn.includes('76.34%'), 'Missing golden Intensive Care occupancy 76.34% in EN view')
  assert.ok(textEn.includes('75%'), 'Missing golden Intermediate Care occupancy 75% in EN view')
  assert.ok(textEn.includes('Important & Urgent Observations'), 'Missing official English observation category')
  await auditScreen(page, 'Critical Care Dashboard 1440x900 EN LTR', '03_CRITICAL_CARE_DASHBOARD_1440_EN.png', 'ltr')

  // Switch back to Arabic RTL
  await page.click('button.lang-toggle')
  await page.waitForFunction(() => document.documentElement.dir === 'rtl')

  // 4. Test interactive cross-filtering (care_type=intensive + historical table toggle) at 1366x768
  await page.setViewportSize({ width: 1366, height: 768 })
  await page.getByLabel('فئة الرعاية').selectOption('intensive')
  await page.getByRole('button', { name: 'عرض جدول الفترات' }).click()
  await page.getByRole('table', { name: 'الاتجاه التاريخي الشهري' }).waitFor({ state: 'visible' })
  await page.waitForTimeout(250)
  report.interaction_checks.care_filter_and_trend_table = true
  await auditScreen(page, 'Critical Care Filtered 1366x768 AR RTL', '04_CRITICAL_CARE_1366_AR.png', 'rtl')

  // Reset filters and check Tablet 768x1024 responsive layout
  await page.getByRole('button', { name: 'إعادة ضبط المرشحات' }).click()
  await page.setViewportSize({ width: 768, height: 1024 })
  await page.waitForTimeout(300)
  await auditScreen(page, 'Critical Care Tablet 768x1024 AR RTL', '05_CRITICAL_CARE_TABLET_768_AR.png', 'rtl')

  // 5. Sign in as Analyst and verify staff actions (Seal Snapshot + Add Observation draft button + Export links)
  await page.setViewportSize({ width: 1440, height: 900 })
  await signOut(page)
  await signIn(page, 'demo-analyst', analystSecret)
  await page.locator('#workspace-nav button[aria-label="الرعايات"]').click()
  await page.getByRole('button', { name: 'تجميد لقطة حسابية' }).waitFor({ state: 'visible' })
  await page.getByRole('button', { name: 'إضافة ملاحظة مرتبطة بدليل' }).waitFor({ state: 'visible' })
  const exportHref = await page.getByRole('link', { name: 'عرض تقديمي PowerPoint' }).getAttribute('href')
  assert.ok(exportHref && exportHref.includes('/v2/critical-care/snapshots/') && exportHref.includes('/export/pptx'), 'Export link must bind to sealed snapshot')
  report.interaction_checks.analyst_actions_and_snapshot_exports = true

  writeFileSync(join(outputDir, 'phase_c1_qa_report.json'), JSON.stringify(report, null, 2), 'utf-8')

  const totalSerious = report.axe_checks.reduce((acc, item) => acc + item.serious_count, 0)
  const maxOverflow = Math.max(...report.axe_checks.map(item => item.overflow_px))
  if (report.console_errors.length > 0 || report.external_requests.length > 0 || totalSerious > 0 || maxOverflow > 0) {
    console.error(JSON.stringify(report, null, 2))
    process.exit(1)
  }
  console.log(
    `PASS: Phase C1 Critical Care visual acceptance — ${report.screenshots.length} screenshots across 1920x1080, 1440x900, 1366x768, 768x1024; 0 overflow; 0 serious WCAG violations; 0 console/network errors.`,
  )
} finally {
  await browser.close()
}
