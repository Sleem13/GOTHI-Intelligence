// Run with python -m scripts.rehearse_ui, which provisions an isolated synthetic workspace.
import assert from 'node:assert/strict'
import { randomBytes } from 'node:crypto'
import { readFile, mkdir } from 'node:fs/promises'
import path from 'node:path'
import process from 'node:process'
import { createRequire } from 'node:module'
import { chromium } from 'playwright-core'

const require = createRequire(import.meta.url)
const url = process.env.QA_URL
assert.ok(['http://127.0.0.1:5173','http://127.0.0.1:4173'].includes(url))
const fixture = process.env.QA_FIXTURE
const scope = JSON.parse(await readFile(path.join(fixture, 'A_scope.json'), 'utf8'))
assert.equal(scope.synthetic_only, true)
const visual = process.env.QA_VISUAL === '1'
const nextGeneration = process.env.QA_NEXT_GENERATION === '1'
const galleryNames = {
  '01_LOGIN': '01_SIGNATURE_LOGIN',
  '06_INTELLIGENCE_COPILOT': '10_COPILOT',
  '08_REPORTING_CENTER': '11_REPORTING',
}
const output = process.env.QA_SCREENSHOTS
if (output) await mkdir(output, { recursive: true })
const browser = await chromium.launch({ executablePath: process.env.QA_BROWSER, headless: true })
const issues = []
const pageErrors = []
const externalRequests = []
let axeChecks = 0
const desktop = { width: 1920, height: 1080 }
const sizes = [[1920,1080],[1440,900],[1366,768],[1024,768],[768,1024],[390,844]]
const page = await browser.newPage({ viewport: desktop, locale: 'ar-EG' })
page.setDefaultTimeout(12000)
await page.route('**/*', route => {
  if (new URL(route.request().url()).origin === url) return route.continue()
  externalRequests.push(new URL(route.request().url()).origin)
  return route.abort()
})
page.on('pageerror', error => pageErrors.push(error.message))
const button = name => page.getByRole('button', { name, exact: true })
const heading = name => page.getByRole('heading', { name, exact: true })
const visible = async locator => { await locator.waitFor({ state: 'visible' }) }
async function inspect(name, capture = true) {
  await page.evaluate(() => document.fonts.ready)
  assert.equal(await page.locator('html').getAttribute('dir'), 'rtl')
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1), 'page overflow: ' + name)
  await page.addScriptTag({ path: require.resolve('axe-core/axe.min.js') })
  const results = await page.evaluate(async () => (await window.axe.run(document, {
    runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa','wcag22aa'] },
  })).violations.map(rule => ({ rule: rule.id, nodes: rule.nodes.map(node => node.target) })))
  axeChecks++
  if (results.length) { issues.push({ name, results }); console.log('Accessibility', name, JSON.stringify(results)) }
  if (capture && name !== '01_LOGIN') {
    const dialogOpen = await page.locator('dialog[open]').count()
    const note = dialogOpen ? page.locator('dialog[open] .data-note') : page.locator('.topline .data-note')
    const box = await note.boundingBox()
    assert.ok(box && box.y >= 0 && box.y + box.height <= page.viewportSize().height, 'visible provenance: ' + name)
  }
  const visualNames = {'01_LOGIN':'00_LOGIN','NG-02_COMMAND_CENTER':'01_EXECUTIVE','NG-05_GEOGRAPHIC_INTELLIGENCE':'04_GEOGRAPHY','09_APPROVAL_WORKFLOW':'06_APPROVAL','10_INTELLIGENT_OPERATIONS':'07_OPERATIONS'}
  const filename = visual ? (name.startsWith('VIS-')?name.slice(4):visualNames[name]) : nextGeneration ? (galleryNames[name] ?? (name.startsWith('NG-') ? name.slice(3) : undefined)) : name
  if (output && capture && filename) {
    await page.screenshot({ path: path.join(output, filename + '.png'), animations: 'disabled' })
  }
}
async function login(role) {
  await page.getByLabel('اسم المستخدم').fill('demo-' + role)
  await page.getByLabel('كلمة المرور', { exact: true }).fill(process.env['QA_' + role])
  await button('دخول').click()
  await visible(page.locator('.profile'))
}
async function logout() {
  await page.locator('.profile summary').click()
  await button('خروج').click()
  await visible(heading('تسجيل الدخول'))
}
async function navigate(name) {
  const menu = button('التنقل')
  if (await menu.isVisible() && await menu.getAttribute('aria-expanded') === 'false') await menu.click()
  const nav = page.getByRole('navigation', { name: 'التنقل الرئيسي' })
  if (name === 'المساعد الذكي') {
    await page.locator('.topline-actions').getByRole('button', { name: 'المساعد الذكي', exact: true }).click()
    return
  }
  const routes = {
    'الرئيسية': ['الرئيسية', 'اللقطة التنفيذية'],
    'مركز القيادة': ['الرئيسية', 'تحليلات السعة والمنشآت', 'مركز القيادة'],
    'تحليل السعة': ['الرئيسية', 'تحليلات السعة والمنشآت', 'تحليل السعة'],
    'جودة التغطية': ['الرئيسية', 'تحليلات السعة والمنشآت', 'جودة التغطية'],
    'دليل المنشآت': ['الرئيسية', 'تحليلات السعة والمنشآت', 'دليل المنشآت'],
    'الذكاء الجغرافي': ['الرئيسية', 'تحليلات السعة والمنشآت', 'الذكاء الجغرافي'],
    'الموجز التنفيذي': ['الرئيسية', 'تحليلات السعة والمنشآت', 'الموجز التنفيذي'],
    'مركز التقارير': ['التقارير والمتابعة', 'التقارير الرسمية'],
    'المراجعة والاعتماد': ['التقارير والمتابعة', 'المراجعة والاعتماد'],
    'التنبيهات': ['التقارير والمتابعة', 'النتائج والمتابعة'],
    'إدارة البيانات': ['إدارة ومراجعة البيانات', 'مجموعات البيانات'],
    'جودة البيانات': ['إدارة ومراجعة البيانات', 'جودة البيانات'],
    'الإدارة والحوكمة': ['الإعدادات والصلاحيات', 'المستخدمون والصلاحيات'],
    'التحليلات والمؤشرات': ['الإعدادات والصلاحيات', 'دليل المؤشرات'],
    'سجل التدقيق': ['الإعدادات والصلاحيات', 'سجل التدقيق'],
    'مركز العمليات الذكية': ['الإعدادات والصلاحيات', 'التشخيص والقدرات الذكية'],
    'عن المشروع': ['الإعدادات والصلاحيات', 'عن المنصة'],
  }
  const steps = routes[name]
  if (!steps) {
    await nav.getByRole('button', { name, exact: true }).click()
    return
  }
  await nav.getByRole('button', { name: steps[0], exact: true }).click()
  if (steps[1]) {
    await page.locator('.inst-subtabs').getByRole('button', { name: steps[1], exact: true }).click()
  }
  if (steps[2]) {
    await page.locator('.cmd-tabs').getByRole('button', { name: steps[2], exact: true }).click()
  }
}
async function importExercise(filename, valid, quarantined) {
  await navigate('إدارة البيانات')
  await visible(page.getByRole('table', { name: 'مجموعات البيانات' }))
  if (filename === 'A_raw.csv') await inspect('03_DATA_MANAGEMENT')
  await button('استيراد البيانات').click()
  if (filename === 'A_corrected.csv') {
    const contents = await readFile(path.join(fixture, filename), 'utf8')
    const dropped = await page.evaluateHandle(({ filename, contents }) => {
      const transfer = new DataTransfer()
      transfer.items.add(new File([contents], filename, { type: 'text/csv' }))
      return transfer
    }, { filename, contents })
    await page.locator('.drop-zone').dispatchEvent('drop', { dataTransfer: dropped })
    await dropped.dispose()
  } else {
    await page.getByLabel('اختيار ملف اصطناعي').setInputFiles(path.join(fixture, filename))
  }
  await page.getByLabel('بداية الفترة').fill(scope.scope.start)
  await page.getByLabel('نهاية الفترة').fill(scope.scope.end)
  for (const unit of scope.scope.expected_units) await page.getByLabel(unit, { exact: true }).check()
  await page.getByLabel(/أؤكد/).check()
  await button('معاينة التحقق').click()
  const preview = page.getByRole('region', { name: 'نتيجة المعاينة' })
  await visible(preview)
  assert.equal(await page.locator('.intake-steps li').count(),5)
  assert.equal(await page.locator('.intake-steps [aria-current="step"]').textContent(),'٥الحفظ والتحليل')
  assert.match(await preview.innerText(), new RegExp(valid + ' سجل صالح و' + quarantined + ' سجل معزول'))
  if (filename === 'A_raw.csv') await inspect('04_IMPORT_WORKFLOW')
  await button('حفظ التشغيل وتحليله').click()
  await visible(heading('الإشغال المرجّح'))
}
async function ask(question, state, suggested = true) {
  if (suggested) await button(question).click()
  else await page.getByRole('textbox', { name: 'السؤال' }).fill(question)
  const posted = page.waitForResponse(response => response.url().endsWith('/v1/copilot/runs') && response.request().method() === 'POST')
  await button('إرسال السؤال').click()
  const id = (await (await posted).json()).id
  const target = page.locator('.conversation-turn').filter({ has: page.getByText(question, { exact: true }) }).last()
  await target.locator('.answer-status').filter({hasText: state}).waitFor()
  return { id, turn: target }
}
async function verifyStaffControls() {
  await login('author')
  await navigate('الإدارة والحوكمة')
  const disposable = 'demo-ui-check'
  await page.getByLabel('اسم الحساب الاصطناعي').fill(disposable)
  await page.getByLabel('كلمة مرور الحساب').fill(randomBytes(24).toString('hex'))
  await button('إضافة حساب').click()
  await visible(page.getByRole('row').filter({ hasText: disposable }))
  const saved = page.waitForResponse(response => response.url().endsWith('/governance/policy') && response.request().method() === 'PUT')
  await button('حفظ السياسة').click()
  assert.ok((await saved).ok())
  await navigate('مركز العمليات الذكية')
  await page.getByLabel('الحساب المحلي').selectOption({ label: disposable })
  await page.getByLabel('DEMO-A', { exact: true }).check()
  await button('حفظ النطاق').click()
  await visible(page.getByText('حُفظ نطاق الوحدات.'))
  await navigate('الإدارة والحوكمة')
  const account = page.getByRole('row').filter({hasText: disposable})
  await account.getByRole('button', { name: 'تعطيل' }).click()
  await visible(account.getByText('معطّل'))
  await navigate('التنبيهات')
  await button('إقرار').first().click()
  await visible(page.getByText(/أُقرّ في/).first())
  await navigate('سجل التدقيق')
  await page.getByText('معرّف الترابط', {exact: true}).first().click()
  await navigate('التحليلات والمؤشرات')
  await page.locator('.definition-row summary').first().click()
  await visible(page.locator('.definition-row[open] dl'))
  await page.locator('.brand .gothi-emblem').evaluate(image=>image.decode())
  await navigate('الرئيسية')
  await button('تحميل مجموعة العرض').click()
  await visible(page.getByText('seed-v1', { exact: true }))
  await navigate('مركز التقارير')
  await button('إنشاء مسودة').click()
  await button('إرسال للمراجعة').click()
  await visible(page.getByText(/حُفظ الإجراء · قيد المراجعة/))
  await logout()
  await login('reviewer')
  await navigate('المراجعة والاعتماد')
  await button('عرض الأدلة').first().click()
  await visible(button('اعتماد التقرير'))
  assert.equal(await button('اعتماد التقرير').isEnabled(), false)
  assert.equal(await button('طلب تعديلات').isEnabled(), false)
  await page.getByLabel('تعليق المراجعة').fill('يرجى مراجعة السجلات المعزولة في مجموعة العرض.')
  await button('طلب تعديلات').click()
  await visible(page.getByText(/حُفظ الإجراء · تعديلات مطلوبة/))
  await logout()
  await login('author')
  await navigate('مركز التقارير')
  await page.getByRole('row').filter({hasText:'تعديلات مطلوبة'}).getByRole('button',{name:'عرض الأدلة'}).click()
  await button('إنشاء إصدار جديد').click()
  await visible(page.getByText(/حُفظ الإجراء · مسودة/))
  assert.ok((await page.locator('.executive-hero .state-badge').innerText()).includes('٢'))
  await logout()
}

try {
  await page.goto(url)
  await visible(heading('تسجيل الدخول'))
  await page.locator('.signature .gothi-emblem').evaluate(image=>image.decode())
  await inspect('01_LOGIN')
  await button('إظهار كلمة المرور').click()
  assert.equal(await page.getByLabel('كلمة المرور',{exact:true}).getAttribute('type'),'text')
  await button('إخفاء كلمة المرور').click()
  await login('executive')
  await navigate('الرئيسية')
  await visible(heading('اتجاه الإشغال اليومي'))
  const metric = page.getByRole('region', { name: 'مؤشرات لقطة الأدلة' })
  assert.match(await metric.innerText(), /٧١٫٤٦٪/)
  assert.match(await metric.innerText(), /١٠٠٪/)
  await inspect('02_EXECUTIVE_DASHBOARD')
  await page.getByText('بيانات المنشآت وسطور المصدر', { exact: true }).click()
  await visible(page.getByRole('table', { name: 'مقارنة الوحدات' }))
  await page.getByText('بيانات المنشآت وسطور المصدر', { exact: true }).click()
  for (const [width,height] of sizes) {
    await page.setViewportSize({ width,height })
    await page.evaluate(() => window.scrollTo(0,0))
    await inspect(width === 390 ? '11_MOBILE_DASHBOARD' : 'layout-' + width, width === 390)
  }
  await navigate('مركز التقارير')
  await visible(page.getByRole('table', { name: 'التقارير' }))
  await page.setViewportSize(desktop)
  await logout()
  await login('author')
  await importExercise('A_raw.csv','٩','٣')
  await navigate('جودة البيانات')
  await visible(page.getByRole('table', { name: 'مشاكل التحقق' }))
  await inspect('05_DATA_QUALITY')
  for (const tab of ['أيام الوحدات الناقصة','السجلات الصالحة']) {
    await button(tab).click(); await visible(page.getByRole('table', { name: tab }))
  }
  await importExercise('A_corrected.csv','١٢','٠')
  const kpis = await page.getByRole('region', { name: 'المؤشرات' }).innerText()
  for (const value of ['٧١٫٤٦٪','١٠٠٪','٣٤٣','٤٨٠']) assert.ok(kpis.includes(value), value)
  await button('ما نسبة الإشغال المرجّح؟').click()
  const source = page.getByLabel('التشغيل أو إصدار التقرير')
  assert.ok(await source.inputValue())
  const { turn } = await ask('ما نسبة الإشغال المرجّح؟','اكتمل')
  assert.match(await turn.innerText(), /٧١٫٤٦/)
  await inspect('06_INTELLIGENCE_COPILOT')
  const opener = turn.getByRole('button', { name: 'مرجع الأدلة' }).first()
  await opener.click()
  const drawer = page.getByRole('dialog', { name: 'مرجع الأدلة' })
  await visible(drawer)
  await inspect('07_EVIDENCE_DRAWER')
  await page.setViewportSize({ width:390,height:844 })
  await inspect('mobile-evidence',false)
  await page.keyboard.press('Tab')
  assert.ok(await drawer.evaluate(element => element.contains(document.activeElement)))
  await page.keyboard.press('Escape')
  assert.equal(await drawer.count(),0)
  assert.ok(await opener.evaluate(element => element === document.activeElement))
  await page.setViewportSize(desktop)
  await page.getByLabel('اللغة').selectOption('en')
  assert.equal(await page.locator('.copilot-layout').getAttribute('dir'), 'ltr')
  await page.getByRole('checkbox',{name:'DEMO-C'}).uncheck()
  await button('Compare facilities').click()
  await button('Send question').click()
  const english = page.locator('.conversation-turn').filter({ has: page.getByText('Compare facilities', { exact: true }) })
  await visible(english.getByRole('table', { name: 'Verified indicators' }))
  assert.ok(!(await english.getByRole('table', { name: 'Verified indicators' }).innerText()).includes('DEMO-C'))
  await inspect('english-scoped-response',false)
  await page.getByRole('checkbox',{name:'DEMO-C'}).check()
  await page.getByLabel('Language').selectOption('ar')
  const abstention = await ask('توقع نسبة الإشغال الشهر القادم','تعذّر تقديم إجابة',false)
  assert.equal(await abstention.turn.locator('.copilot-fact').count(),0)
  const cancelled = await ask('جهّز مسودة تقرير','التأكيد')
  await cancelled.turn.getByRole('button', {name:'إلغاء المسودة'}).click()
  await visible(cancelled.turn.getByText(/أُلغي/).first())
  await ask('ما نسبة اكتمال البيانات؟','اكتمل')
  await ask('قارن الوحدات','اكتمل')
  await ask('اعرض مشاكل جودة البيانات','اكتمل')
  const proposal = await ask('جهّز مسودة تقرير','التأكيد')
  await proposal.turn.getByRole('button',{ name:'تأكيد إنشاء المسودة' }).click()
  await visible(proposal.turn.getByText(/معرّف المسودة/))
  await navigate('مركز التقارير')
  await button('عرض الأدلة').first().click()
  await visible(button('إرسال للمراجعة'))
  await inspect('08_REPORTING_CENTER')
  await button('إرسال للمراجعة').click()
  await visible(page.getByText(/حُفظ الإجراء/))
  assert.equal(await button('اعتماد التقرير').count(),0)
  await navigate('المساعد الذكي')
  const reportOption = page.getByLabel('التشغيل أو إصدار التقرير').locator('option').filter({ hasText: /^تقرير/ }).first()
  await reportOption.waitFor({ state: 'attached' })
  await page.getByLabel('التشغيل أو إصدار التقرير').selectOption(await reportOption.getAttribute('value'))
  await ask('اعرض حالة التقرير','اكتمل')
  await navigate('مركز العمليات الذكية')
  await visible(page.getByRole('table',{name:'سجل التنفيذ'}))
  await inspect('10_INTELLIGENT_OPERATIONS')
  await page.getByText('الأدوات وحدود التنفيذ', { exact: true }).click()
  await visible(page.getByRole('table', { name: 'الأدوات' }))
  await button('تحديث السجل').click()
  await visible(page.getByRole('table',{name:'سجل التنفيذ'}))
  await button('طي القائمة').click()
  await visible(button('توسيع القائمة'))
  await button('توسيع القائمة').click()
  for (const [name, locator] of [
    ['التحليلات والمؤشرات', page.locator('.definition-row').first()],
    ['التنبيهات', page.getByRole('heading', { name: 'تصنيفات الملاحظات والمتابعة المؤسسية' })],
    ['سجل التدقيق', page.getByRole('table', { name: 'سجل التدقيق' })],
    ['الإدارة والحوكمة', page.getByLabel('اسم الحساب الاصطناعي')],
    ['عن المشروع', page.getByRole('heading', { name: 'المنظومة الذكية للتحليل المؤسسي ودعم اتخاذ القرار' })],
  ]) {
    await navigate(name)
    await visible(locator)
    await inspect(name, false)
  }
  await logout()
  await login('reviewer')
  await navigate('المراجعة والاعتماد')
  await button('عرض الأدلة').first().click()
  await visible(button('اعتماد التقرير'))
  await page.getByLabel('تعليق المراجعة').fill('تمت مراجعة النطاق والمؤشرات ومراجع الأدلة التوضيحية.')
  await button('اعتماد التقرير').click()
  await visible(page.getByText(/حُفظ الإجراء/))
  await visible(heading('سجل قرارات المراجعة'))
  assert.ok((await page.locator('.timeline').innerText()).includes('معتمد للعرض'))
  await page.locator('.review-trail').scrollIntoViewIfNeeded()
  await inspect('09_APPROVAL_WORKFLOW')
  for (const [name,signature] of [['تنزيل PDF','%PDF'],['تنزيل Excel','PK']]) {
    const done=page.waitForEvent('download')
    await page.getByRole('link',{name}).click()
    const download=await done
    assert.equal(await download.failure(),null)
    const buffer=await readFile(await download.path())
    assert.equal(buffer.subarray(0,signature.length).toString(),signature)
  }
  await logout()
  await login('executive')
  await navigate('الرئيسية')
  const picker = page.getByLabel('نسخة التقرير المعتمد')
  await visible(picker)
  const options = await picker.locator('option').evaluateAll(items => items.map(item => item.value))
  assert.ok(options.length >= 2)
  const another = options.find(value => value !== options[0])
  await picker.focus()
  await picker.selectOption(another)
  await visible(page.getByRole('link', {name:'تنزيل PDF'}))
  assert.ok((await page.getByRole('link',{name:'تنزيل PDF'}).getAttribute('href')).includes(another))
  assert.ok(await picker.evaluate(element => document.activeElement === element))
  await logout()
  await verifyStaffControls()
  if (nextGeneration) {
    const { commandJourney } = await import('./command-center.mjs')
    await commandJourney({ page, login, logout, navigate, inspect, button, visible, sizes, desktop })
  }
  if (visual) {
    const { visualJourney } = await import('./visual.mjs')
    await visualJourney({page,login,logout,navigate,inspect,button,visible})
  }
  assert.deepEqual(externalRequests,[])
  assert.deepEqual(pageErrors,[])
  assert.deepEqual(issues,[])
  console.log('PASS: 16-step executive rehearsal; 6 viewports; '+axeChecks+' axe scans; PDF/XLSX signatures; 0 page errors.')
} finally { await browser.close() }
