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
const adminSecret = process.env.QA_ADMIN
const executiveSecret = process.env.QA_EXECUTIVE

if (!browserPath || !outputDir || !adminSecret || !executiveSecret) {
  throw new Error('Missing QA_BROWSER, QA_OUTPUT, QA_ADMIN, or QA_EXECUTIVE')
}

mkdirSync(outputDir, { recursive: true })

const report = {
  viewports_verified: [],
  screenshots: [],
  axe_checks: [],
  role_checks: {},
  interaction_checks: {},
  console_errors: [],
  external_requests: [],
}

async function auditScreen(page, label, filename, expectedDir = 'rtl') {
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

  // 1. Verify Executive sees ONLY 6 business sections (zero Data Management / Administration / Agent Control)
  const execNavItems = await page.locator('#workspace-nav button').evaluateAll(btns =>
    btns.map(b => b.getAttribute('aria-label')),
  )
  assert.deepEqual(execNavItems, [
    'الرئيسية',
    'الأنشطة الطبية',
    'الرعايات',
    'قوائم الانتظار',
    'الأجهزة والأعطال',
    'التقارير والمتابعة',
  ])
  report.role_checks.executive_nav_count = execNavItems.length

  // Wait for approved snapshot KPIs on Executive Overview at 1920x1080 AR RTL
  await page.getByRole('region', { name: 'مؤشرات لقطة الأدلة' }).waitFor({ state: 'visible' })
  await page.waitForTimeout(300)
  await auditScreen(page, 'Executive Overview 1920x1080 AR RTL', '01_EXECUTIVE_OVERVIEW_1920_AR.png', 'rtl')

  // Verify KPI provenance drill-down to Capacity lens
  await page.locator('.inst-provenance-chip').first().click()
  await page.locator('.cmd-tabs').waitFor({ state: 'visible' })
  report.interaction_checks.kpi_drilldown_to_capacity = true
  await page.locator('.inst-subtabs').getByRole('button', { name: 'نظرة تنفيذية' }).click()
  await page.getByRole('region', { name: 'مؤشرات لقطة الأدلة' }).waitFor({ state: 'visible' })

  // 2. Test Presentation Layout at 1440x900 AR RTL
  await page.setViewportSize({ width: 1440, height: 900 })
  await page.getByRole('button', { name: 'وضع العرض' }).click()
  await page.getByRole('region', { name: 'شريط وضع العرض' }).waitFor({ state: 'visible' })
  await page.waitForTimeout(200)
  await auditScreen(page, 'Executive Presentation Mode 1440x900 AR RTL', '02_PRESENTATION_MODE_1440_AR.png', 'rtl')
  await page.getByRole('button', { name: 'إنهاء وضع العرض' }).click()
  report.interaction_checks.presentation_mode = true

  // 3. Toggle to English LTR at 1440x900
  await page.click('button.lang-toggle')
  await page.waitForFunction(() => document.documentElement.dir === 'ltr')
  await page.waitForTimeout(250)
  await auditScreen(page, 'Executive Overview 1440x900 EN LTR', '03_EXECUTIVE_OVERVIEW_1440_EN.png', 'ltr')

  // Switch back to Arabic RTL
  await page.click('button.lang-toggle')
  await page.waitForFunction(() => document.documentElement.dir === 'rtl')

  // 4. Verify honest unavailable states & keyboard navigation for Executive
  await page.locator('#workspace-nav button[aria-label="قوائم الانتظار"]').focus()
  await page.keyboard.press('Enter')
  await page.getByText(/لم يتم عرض أي بيانات افتراضية/).waitFor({ state: 'visible' })
  report.interaction_checks.keyboard_nav_and_unavailable_state = true

  // 5. Switch to Tablet 768x1024 and inspect Reporting & Follow-up (4-category Findings Board)
  await page.setViewportSize({ width: 768, height: 1024 })
  const menuToggle = page.getByRole('button', { name: 'التنقل' })
  if (await menuToggle.isVisible()) await menuToggle.click()
  await page.locator('#workspace-nav button[aria-label="التقارير والمتابعة"]').click()
  await page.locator('.inst-subtabs').getByRole('button', { name: 'النتائج والمتابعة' }).click()
  await page.getByRole('heading', { name: 'تصنيفات الملاحظات والمتابعة المؤسسية' }).waitFor({ state: 'visible' })
  await page.waitForTimeout(250)
  await auditScreen(page, 'Tablet Reporting & Findings 768x1024 AR RTL', '04_TABLET_FINDINGS_768_AR.png', 'rtl')

  // Sign out Executive and sign in Admin at 1366x768 to verify staff/admin boundaries + Critical Care Phase B readiness
  await page.setViewportSize({ width: 1366, height: 768 })
  await signOut(page)
  await signIn(page, 'demo-admin', adminSecret)

  const adminNavItems = await page.locator('#workspace-nav button').evaluateAll(btns =>
    btns.map(b => b.getAttribute('aria-label')),
  )
  assert.equal(adminNavItems.length, 8)
  assert.ok(adminNavItems.includes('إدارة ومراجعة البيانات'))
  assert.ok(adminNavItems.includes('الإعدادات والصلاحيات'))
  assert.ok(!adminNavItems.includes('مركز العمليات الذكية'))
  report.role_checks.admin_nav_count = adminNavItems.length

  // Inspect Critical Care at 1366x768 with live Phase B v2 data + functional filters
  await page.locator('#workspace-nav button[aria-label="الرعايات"]').click()
  await page.getByRole('note').waitFor({ state: 'visible' })
  await page.getByLabel('فئة الرعاية').selectOption('intensive')
  await page.waitForTimeout(300)
  report.interaction_checks.critical_care_filter = true
  await auditScreen(page, 'Critical Care Readiness 1366x768 AR RTL', '05_CRITICAL_CARE_1366_AR.png', 'rtl')

  // Verify contextual Copilot opens from header and returns cleanly
  await page.locator('.topline-actions').getByRole('button', { name: 'المساعد الذكي' }).click()
  await page.getByRole('heading', { name: 'المساعد الذكي المؤسسي' }).waitFor({ state: 'visible' })
  await page.getByRole('button', { name: 'العودة إلى المساحة' }).click()
  await page.getByRole('heading', { name: 'الرعايات', exact: true }).waitFor({ state: 'visible' })
  report.interaction_checks.contextual_copilot = true

  writeFileSync(join(outputDir, 'b2_visual_qa_report.json'), JSON.stringify(report, null, 2), 'utf-8')

  const totalSerious = report.axe_checks.reduce((acc, item) => acc + item.serious_count, 0)
  const maxOverflow = Math.max(...report.axe_checks.map(item => item.overflow_px))
  if (report.console_errors.length > 0 || report.external_requests.length > 0 || totalSerious > 0 || maxOverflow > 0) {
    console.error(JSON.stringify(report, null, 2))
    process.exit(1)
  }
  console.log(
    `PASS: Checkpoint B2 visual acceptance — ${report.screenshots.length} screenshots across 1920x1080, 1440x900, 1366x768, 768x1024; 0 overflow; 0 serious WCAG violations; 0 console/network errors.`,
  )
} finally {
  await browser.close()
}
