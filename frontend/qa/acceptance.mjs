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
const authorSecret = process.env.QA_AUTHOR

if (!browserPath || !outputDir || !executiveSecret || !authorSecret) {
  throw new Error('Missing QA_BROWSER, QA_OUTPUT, QA_EXECUTIVE, or QA_AUTHOR')
}

mkdirSync(outputDir, { recursive: true })

const viewports = [
  { name: '1920x1080', width: 1920, height: 1080 },
  { name: '1440x900', width: 1440, height: 900 },
  { name: '1366x768', width: 1366, height: 768 },
  { name: 'tablet-768x1024', width: 768, height: 1024 },
]

const results = {
  viewports: [],
  axe_checks: [],
  screenshots: [],
  console_errors: [],
}

async function auditPage(page, label, filename) {
  const path = join(outputDir, filename)
  await page.screenshot({ path, fullPage: true })
  results.screenshots.push({ label, file: filename })

  const metrics = await page.evaluate(() => ({
    lang: document.documentElement.lang,
    dir: document.documentElement.dir,
    scrollWidth: document.documentElement.scrollWidth,
    clientWidth: document.documentElement.clientWidth,
  }))

  await page.addScriptTag({ content: axe.source })
  const axeReport = await page.evaluate(async () => {
    const res = await window.axe.run(document, {
      runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa'] },
    })
    return {
      violations: res.violations.map(v => ({
        id: v.id,
        impact: v.impact,
        nodes: v.nodes.length,
        help: v.help,
      })),
      passes: res.passes.length,
    }
  })

  const serious = axeReport.violations.filter(v => v.impact === 'serious' || v.impact === 'critical')
  results.axe_checks.push({
    label,
    ...metrics,
    overflow_px: Math.max(0, metrics.scrollWidth - metrics.clientWidth),
    passes: axeReport.passes,
    violations: axeReport.violations,
    serious_count: serious.length,
  })
}

const browser = await chromium.launch({ executablePath: browserPath, headless: true })
try {
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 } })
  const page = await context.newPage()
  page.on('pageerror', err => results.console_errors.push(String(err)))
  page.on('console', msg => {
    if (msg.type() === 'error') results.console_errors.push(msg.text())
  })

  // 1. Login screen in Arabic RTL and English LTR
  await page.goto(url, { waitUntil: 'networkidle' })
  await page.getByRole('heading', { name: 'تسجيل الدخول' }).waitFor()
  await auditPage(page, 'login-ar-1440x900', '01_login_ar.png')

  await page.getByRole('button', { name: 'English' }).click()
  await page.getByRole('heading', { name: 'Sign In' }).waitFor()
  await auditPage(page, 'login-en-1440x900', '02_login_en.png')

  // Switch back to Arabic and sign in as executive
  await page.getByRole('button', { name: 'العربية' }).click()
  await page.locator('input[name="username"]').fill('demo-executive')
  await page.locator('input[name="password"]').fill(executiveSecret)
  await page.getByRole('button', { name: 'دخول' }).click()
  await page.getByText('ملاحظات دعم اتخاذ القرار').waitFor({ timeout: 15000 })

  // 2. Capture Command Center + Performance Analytics across all 4 viewports in AR and EN
  for (const vp of viewports) {
    await page.setViewportSize({ width: vp.width, height: vp.height })
    await page.waitForTimeout(200)
    await auditPage(page, `command-ar-${vp.name}`, `03_command_ar_${vp.name}.png`)
    results.viewports.push({ lang: 'ar', viewport: vp.name })
  }

  // Toggle to English LTR and verify persistence + all 4 viewports
  await page.setViewportSize({ width: 1440, height: 900 })
  await page.getByRole('button', { name: 'English' }).click()
  await page.getByText('Decision-Support Findings').waitFor({ timeout: 10000 })
  await page.reload({ waitUntil: 'networkidle' })
  await page.getByText('Decision-Support Findings').waitFor({ timeout: 10000 })

  for (const vp of viewports) {
    await page.setViewportSize({ width: vp.width, height: vp.height })
    await page.waitForTimeout(200)
    await auditPage(page, `command-en-${vp.name}`, `04_command_en_${vp.name}.png`)
    results.viewports.push({ lang: 'en', viewport: vp.name })
  }

  // 3. Key views in English LTR at 1440x900
  await page.setViewportSize({ width: 1440, height: 900 })
  await page.getByRole('button', { name: 'Capacity Analysis' }).first().click()
  await page.getByText('Bed-Day Distribution').waitFor({ timeout: 10000 })
  await auditPage(page, 'capacity-en-1440x900', '05_capacity_en.png')

  await page.getByRole('button', { name: 'Geographic Intelligence' }).first().click()
  await page.getByRole('heading', { name: 'Facility Map' }).waitFor({ timeout: 10000 })
  await auditPage(page, 'geography-en-1440x900', '06_geography_en.png')

  // Reporting Studio in English LTR
  await page.getByRole('button', { name: 'Overview' }).first().click()
  await page.getByRole('button', { name: 'Create Executive Report or Deck' }).waitFor({ timeout: 10000 })
  await auditPage(page, 'executive-report-en-1440x900', '07_executive_report_en.png')
  await page.getByRole('button', { name: 'Create Executive Report or Deck' }).click()
  await page.getByRole('heading', { name: 'Executive Reporting & Presentation Studio' }).waitFor({ timeout: 10000 })
  await auditPage(page, 'studio-en-1440x900', '08_studio_en.png')
  await page.getByRole('button', { name: 'Close' }).click()

  // Sign out and sign in as author/admin to verify secondary views in English LTR
  await page.locator('details.profile summary').click()
  await page.getByRole('button', { name: 'Sign out' }).click()
  await page.locator('input[name="username"]').fill('demo-author')
  await page.locator('input[name="password"]').fill(authorSecret)
  await page.getByRole('button', { name: 'Sign in' }).click()
  await page.getByRole('heading', { name: 'Weighted Occupancy' }).waitFor({ timeout: 15000 })
  await auditPage(page, 'dashboard-en-1440x900', '09_dashboard_en.png')

  await page.getByRole('button', { name: 'KPI Registry' }).first().click()
  await page.getByText('Weighted occupancy').first().waitFor({ timeout: 10000 })
  await auditPage(page, 'registry-en-1440x900', '10_registry_en.png')
} finally {
  await browser.close()
}

writeFileSync(join(outputDir, 'browser_acceptance_report.json'), JSON.stringify(results, null, 2))
console.log(JSON.stringify({
  screenshots: results.screenshots.length,
  axe_checks: results.axe_checks.length,
  serious_violations: results.axe_checks.reduce((s, c) => s + c.serious_count, 0),
  max_overflow_px: Math.max(0, ...results.axe_checks.map(c => c.overflow_px)),
  console_errors: results.console_errors.length,
}))
