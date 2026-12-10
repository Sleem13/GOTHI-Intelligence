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

if (!browserPath || !outputDir || !adminSecret) {
  throw new Error('Missing QA_BROWSER, QA_OUTPUT, or QA_ADMIN')
}

mkdirSync(outputDir, { recursive: true })

const results = { screenshots: [], axe_checks: [], console_errors: [] }

async function audit(page, label, filename) {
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
    const res = await window.axe.run(document, { runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa'] } })
    return {
      violations: res.violations.map(v => ({ id: v.id, impact: v.impact, nodes: v.nodes.length, help: v.help })),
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
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } })
  const page = await ctx.newPage()
  page.on('pageerror', err => results.console_errors.push(String(err)))

  await page.goto(url, { waitUntil: 'networkidle' })
  await page.locator('input[name="username"]').fill('demo-admin')
  await page.locator('input[name="password"]').fill(adminSecret)
  await page.getByRole('button', { name: 'دخول' }).click()
  await page.waitForSelector('#workspace-nav')
  page.on('console', msg => { if (msg.type() === 'error') results.console_errors.push(msg.text()) })

  // Open Institutional Data Hub inside Data Management & Reconciliation
  await page.click('#workspace-nav button[aria-label="إدارة ومراجعة البيانات"]')
  await page.waitForSelector('.hub-cards')
  await page.waitForTimeout(400)
  await audit(page, 'Data Hub Intake (AR RTL)', '01_DATA_HUB_INTAKE_AR.png')

  // Open Validation & Cell-Level Provenance tab
  await page.click('button[role="tab"]:has-text("التحقق والعزل وتتبع الخلايا")')
  await page.waitForSelector('.hub-provenance-box')
  await page.waitForTimeout(300)
  await audit(page, 'Data Hub Validation & Provenance (AR RTL)', '02_DATA_HUB_PROVENANCE_AR.png')

  // Open Reconciliation Queue (REC-CC-01) tab and inspect conflict + decision history
  await page.click('button[role="tab"]:has-text("طابور المطابقة")')
  await page.waitForSelector('button:has-text("فحص واتخاذ قرار")')
  await page.click('button:has-text("فحص واتخاذ قرار")')
  await page.waitForSelector('.hub-provenance-box')
  await page.waitForTimeout(300)
  await audit(page, 'Data Hub REC-CC-01 Reconciliation (AR RTL)', '03_DATA_HUB_RECONCILIATION_AR.png')

  // Toggle to English LTR and audit again
  await page.click('button.lang-toggle')
  await page.waitForFunction(() => document.documentElement.dir === 'ltr')
  await page.waitForTimeout(300)
  await audit(page, 'Data Hub REC-CC-01 Reconciliation (EN LTR)', '04_DATA_HUB_RECONCILIATION_EN.png')

  writeFileSync(join(outputDir, 'phase_b_qa_report.json'), JSON.stringify(results, null, 2), 'utf-8')
  const totalSerious = results.axe_checks.reduce((a, c) => a + c.serious_count, 0)
  const maxOverflow = Math.max(...results.axe_checks.map(c => c.overflow_px))
  if (results.console_errors.length > 0 || totalSerious > 0 || maxOverflow > 0) {
    console.error(JSON.stringify(results, null, 2))
    process.exit(1)
  }
} finally {
  await browser.close()
}
