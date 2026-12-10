import assert from 'node:assert/strict'
import { mkdirSync, writeFileSync } from 'node:fs'
import { join } from 'node:path'
import { createRequire } from 'node:module'
import { chromium } from 'playwright-core'

const require = createRequire(import.meta.url)
const axe = require('axe-core')

const url = process.env.QA_URL || 'http://127.0.0.1:5173'
const browserPath = process.env.QA_BROWSER
const outputDir = process.env.QA_OUTPUT
const adminSecret = process.env.QA_ADMIN
const executiveSecret = process.env.QA_EXECUTIVE

if (!browserPath || !outputDir || !adminSecret || !executiveSecret) {
  throw new Error('Missing QA_BROWSER, QA_OUTPUT, QA_ADMIN, or QA_EXECUTIVE')
}

mkdirSync(outputDir, { recursive: true })

const report = {
  runtime_url: url,
  version_endpoint: null,
  screenshots: [],
  axe_checks: [],
  checks: {},
  console_errors: [],
}

async function audit(page, label, filename, expectedDir = 'rtl') {
  await page.evaluate(() => window.scrollTo(0, 0))
  await page.waitForTimeout(150)
  await page.evaluate(() => document.fonts.ready)
  const metrics = await page.evaluate(() => ({
    dir: document.documentElement.dir,
    width: window.innerWidth,
    height: window.innerHeight,
    scrollWidth: document.documentElement.scrollWidth,
    clientWidth: document.documentElement.clientWidth,
  }))
  assert.equal(metrics.dir, expectedDir, `Expected dir=${expectedDir} on ${label}, got ${metrics.dir}`)
  const bodyText = await page.evaluate(() => document.body.innerText)
  for (const dep of ['السلبيات', 'سلبيات', 'Negative Findings', 'Urgent Negatives', 'Chronic Negatives']) {
    assert.ok(!bodyText.includes(dep), `Deprecated terminology "${dep}" rendered on ${label}`)
  }
  const overflowPx = Math.max(0, metrics.scrollWidth - metrics.clientWidth)

  await page.addScriptTag({ content: axe.source })
  const axeResult = await page.evaluate(async () => {
    const res = await window.axe.run(document, {
      runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'] },
    })
    return {
      passes: res.passes.length,
      serious: res.violations.filter(v => v.impact === 'serious' || v.impact === 'critical').map(v => ({
        id: v.id,
        impact: v.impact,
        help: v.help,
        targets: v.nodes.slice(0, 3).map(n => n.target),
      })),
    }
  })

  await page.screenshot({ path: join(outputDir, filename), fullPage: true, animations: 'disabled' })
  report.screenshots.push({ label, file: filename, viewport: `${metrics.width}x${metrics.height}`, dir: metrics.dir })
  report.axe_checks.push({
    label,
    overflow_px: overflowPx,
    passes: axeResult.passes,
    serious_count: axeResult.serious.length,
    serious: axeResult.serious,
  })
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
  page.setDefaultTimeout(20000)
  page.on('pageerror', err => report.console_errors.push(String(err)))

  // Verify live /v1/version via frontend proxy
  const verResp = await page.request.get(`${url}/v1/version`)
  assert.equal(verResp.status(), 200, '/v1/version must return HTTP 200 through Vite proxy')
  report.version_endpoint = await verResp.json()
  assert.equal(report.version_endpoint.schema_version, 6)

  await page.goto(url, { waitUntil: 'networkidle' })
  await signIn(page, 'demo-executive', executiveSecret)
  page.on('console', msg => { if (msg.type() === 'error') report.console_errors.push(msg.text()) })

  // 1. Live White & Gold Executive Overview at 1920x1080 AR RTL
  await page.getByRole('region', { name: 'مؤشرات لقطة الأدلة' }).waitFor({ state: 'visible' })
  const navLabels = await page.locator('#workspace-nav button').evaluateAll(b => b.map(x => x.getAttribute('aria-label')))
  assert.deepEqual(navLabels, ['الرئيسية', 'الأنشطة الطبية', 'الرعايات', 'قوائم الانتظار', 'الأجهزة والأعطال', 'التقارير والمتابعة'])
  report.checks.six_section_nav = true
  await audit(page, 'Live Executive Overview 1920x1080 AR RTL', '01_LIVE_EXECUTIVE_OVERVIEW_AR.png', 'rtl')

  // 2. Executive Presentation Mode at 1440x900 AR RTL
  await page.setViewportSize({ width: 1440, height: 900 })
  await page.getByRole('button', { name: 'وضع العرض' }).click()
  await page.getByRole('region', { name: 'شريط وضع العرض' }).waitFor({ state: 'visible' })
  await audit(page, 'Live Presentation Mode 1440x900 AR RTL', '02_LIVE_PRESENTATION_MODE_AR.png', 'rtl')
  await page.getByRole('button', { name: 'إنهاء وضع العرض' }).click()
  report.checks.presentation_mode = true

  // 3. English LTR Executive Overview at 1440x900
  await page.click('button.lang-toggle')
  await page.waitForFunction(() => document.documentElement.dir === 'ltr')
  await audit(page, 'Live Executive Overview 1440x900 EN LTR', '03_LIVE_EXECUTIVE_OVERVIEW_EN.png', 'ltr')
  await page.click('button.lang-toggle')
  await page.waitForFunction(() => document.documentElement.dir === 'rtl')

  // 4. Sign in as Admin -> verify Institutional Data Hub with Google Drive source tab + Build Identity
  await signOut(page)
  await signIn(page, 'demo-admin', adminSecret)

  await page.locator('#workspace-nav button[aria-label="إدارة ومراجعة البيانات"]').click()
  await page.getByRole('tab', { name: 'استيراد من Google Drive' }).click()
  await page.getByText('SYNTHETIC_Master_Stats_2026_10_v1.xlsx').waitFor({ state: 'visible' })
  await page.getByRole('button', { name: 'معاينة القالب' }).first().click()
  await page.getByText('master_statistical_workbook').waitFor({ state: 'visible' })
  report.checks.gdrive_source_preview = true
  await audit(page, 'Live Data Hub Google Drive Source 1440x900 AR RTL', '04_LIVE_DATA_HUB_GDRIVE_AR.png', 'rtl')

  // 5. Open Administration -> About tab -> verify Build Identity & Compatibility ("متوافق")
  await page.locator('#workspace-nav button[aria-label="الإعدادات والصلاحيات"]').click()
  await page.getByRole('button', { name: 'عن المنصة' }).click()
  await page.getByText('هوية البناء والتوافق بين الواجهة والخادم').waitFor({ state: 'visible' })
  await page.getByText('متوافق').waitFor({ state: 'visible' })
  report.checks.build_identity_compatible = true
  await audit(page, 'Live Build Identity Admin About 1440x900 AR RTL', '05_LIVE_BUILD_IDENTITY_ADMIN_AR.png', 'rtl')

  writeFileSync(join(outputDir, 'runtime_recovery_qa_report.json'), JSON.stringify(report, null, 2), 'utf-8')

  const totalSerious = report.axe_checks.reduce((a, x) => a + x.serious_count, 0)
  const maxOverflow = Math.max(...report.axe_checks.map(x => x.overflow_px))
  if (report.console_errors.length > 0 || totalSerious > 0 || maxOverflow > 0) {
    console.error(JSON.stringify(report, null, 2))
    process.exit(1)
  }
  console.log(
    `PASS: Live local runtime verified on ${url} — ${report.screenshots.length} screenshots, 0 overflow, 0 serious WCAG violations, Build Identity compatible (${report.version_endpoint.git_commit_short}).`,
  )
} finally {
  await browser.close()
}
