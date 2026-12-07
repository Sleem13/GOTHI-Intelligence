import { useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { createImport, explainError, previewImport, UNITS } from './api'
import type { Column, ImportInput, Preview, Run, Unit } from './api'
import { useLocale } from './i18n'
import { columns, columnsEn, Failure, Icon, IssueTable, Status } from './ui'

const defaultMapping = { unit: 'unit', day: 'day', beds: 'beds', occupied: 'occupied' }
const headerName = /^[A-Za-z_][A-Za-z0-9_ -]{0,63}$/

function importInput(form: FormData, file: File | undefined, t: (ar: string, en: string) => string): ImportInput {
  if (!file?.size) throw new Error(t('اختر ملفاً اصطناعياً.', 'Select a synthetic file.'))
  const extension = file.name.split('.').at(-1)?.toLowerCase()
  if (extension !== 'csv' && extension !== 'xlsx') throw new Error(t('اختر ملف CSV أو XLSX.', 'Select a CSV or XLSX file.'))
  if (file.size > 1024 * 1024) throw new Error(t('الحد الأقصى لحجم الملف هو ١ ميبيبايت.', 'Maximum file size is 1 MiB.'))
  const expected_units = form.getAll('expected_units') as Unit[]
  if (!expected_units.length) throw new Error(t('حدد وحدة اصطناعية واحدة على الأقل.', 'Select at least one synthetic unit.'))
  const mapping = {
    unit: String(form.get('unit')), day: String(form.get('day')),
    beds: String(form.get('beds')), occupied: String(form.get('occupied')),
  }
  if (Object.values(mapping).some(name => !headerName.test(name))) {
    throw new Error(t(
      'استخدم أسماء أعمدة بأحرف لاتينية. يبدأ الاسم بحرف أو شرطة سفلية، ويقبل الأرقام والمسافات والشرطات.',
      'Use ASCII column header names starting with a letter or underscore (letters, digits, spaces, or hyphens).',
    ))
  }
  if (new Set(Object.values(mapping)).size !== 4) {
    throw new Error(t('طابق كل حقل مع اسم عمود مختلف.', 'Map each field to a distinct column name.'))
  }
  return {
    file, kind: extension,
    scope: { start: String(form.get('start')), end: String(form.get('end')), expected_units },
    mapping,
  }
}

export function ImportView({ onRun }: { onRun: (run: Run) => void }) {
  const { locale, t, num } = useLocale()
  const colLabels = locale === 'en' ? columnsEn : columns
  const stepLabels = locale === 'en'
    ? ['Select file', 'Define scope', 'Map columns', 'Review quality', 'Save & analyze']
    : ['اختيار الملف', 'تحديد نطاق البيانات', 'مطابقة الحقول', 'مراجعة الجودة', 'الحفظ والتحليل']
  const fileInput = useRef<HTMLInputElement>(null)
  const [preview, setPreview] = useState<{ input: ImportInput; result: Preview }>()
  const [step, setStep] = useState(0)
  const [selectedFile, setSelectedFile] = useState<File>()
  const [busy, setBusy] = useState<'preview' | 'create'>()
  const [error, setError] = useState<string>()

  function selectFile(file?: File) {
    setSelectedFile(file)
    setPreview(undefined)
    setStep(file ? 1 : 0)
  }

  async function review(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError(undefined)
    setPreview(undefined)
    let input: ImportInput
    try {
      input = importInput(new FormData(event.currentTarget), selectedFile, t)
    } catch (error) {
      setError((error as Error).message)
      return
    }
    setBusy('preview')
    try {
      setPreview({ input, result: await previewImport(input) })
    } catch (error) {
      setError(explainError(error))
    } finally {
      setBusy(undefined)
    }
  }

  async function save() {
    if (!preview) return
    setBusy('create')
    setError(undefined)
    try {
      onRun(await createImport(preview.input))
    } catch (error) {
      setError(explainError(error))
    } finally {
      setBusy(undefined)
    }
  }

  return <>
    <ol className="intake-steps" aria-label={t('مراحل الاستيراد', 'Import steps')}>{stepLabels.map((label, i) =>
      <li key={label} aria-current={(i === (preview ? 4 : step)) ? 'step' : undefined}><span>{num(i + 1)}</span>{label}</li>)}</ol>
    <div className="intake-layout" data-reviewed={Boolean(preview)}><section className="panel detail-panel">
      <form onSubmit={review} onChange={event => {
        setPreview(undefined); setError(undefined)
        const name = event.target instanceof HTMLInputElement ? event.target.name : ''
        if (selectedFile && name) setStep(name === 'synthetic_only' ? 3 : Object.hasOwn(defaultMapping, name) ? 2 : 1)
      }}>
        <fieldset disabled={Boolean(busy)} className="import-fields">
          <div className="panel-heading"><h2>{t('ملف البيانات', 'Data File')}</h2><Icon name="import"/></div>
          <div className="drop-zone" onDragOver={event => event.preventDefault()} onDrop={event => {
            event.preventDefault()
            if (busy) return
            setPreview(undefined)
            if (event.dataTransfer.files.length !== 1) { selectFile(undefined); setError(t('اختر ملفاً واحداً فقط.', 'Drop a single file only.')); return }
            setError(undefined); selectFile(event.dataTransfer.files[0])
            if (fileInput.current) fileInput.current.value = ''
          }}><Icon name="import"/><div><label className="file-picker"><span>{t('اختيار ملف اصطناعي', 'Choose synthetic file')}</span><input aria-label={t('اختيار ملف اصطناعي', 'Choose synthetic file')} ref={fileInput} type="file"
            accept=".csv,.xlsx" aria-describedby="file-help" onChange={event => selectFile(event.target.files?.[0])}/></label>
            <span className="muted">{selectedFile ? <bdi>{selectedFile.name}</bdi> : t('اسحب الملف إلى هنا أو اختره من جهازك.', 'Drag and drop a file here or select one from your device.')}</span></div></div>
          <p className="muted" id="file-help">{t('CSV بترميز UTF-8 أو ملف XLSX بورقة واحدة. الحد الأقصى ١ ميبيبايت و١٬٠٠٠ سطر بيانات.', 'UTF-8 CSV or single-sheet XLSX. Limit: 1 MiB and 1,000 data rows.')}</p>

          <fieldset className="import-group">
            <legend>{t('نطاق التحليل', 'Analysis Scope')}</legend>
            <div className="form-grid">
              <label className="field">{t('بداية الفترة', 'Start date')}<input name="start" type="date" required dir="ltr"/></label>
              <label className="field">{t('نهاية الفترة', 'End date')}<input name="end" type="date" required dir="ltr"/></label>
            </div>
            <div className="check-row">
              {UNITS.map(unit => <label key={unit}><input name="expected_units" type="checkbox" value={unit}/> <bdi>{unit}</bdi></label>)}
            </div>
          </fieldset>
          <fieldset className="import-group">
            <legend>{t('مطابقة أسماء الأعمدة', 'Column Mapping')}</legend>
            <div className="form-grid mapping-grid">
              {(Object.keys(defaultMapping) as Column[]).map(column => (
                <label className="field" key={column}>{colLabels[column]}
                  <input name={column} defaultValue={defaultMapping[column]} maxLength={64} required dir="ltr"/>
                </label>
              ))}
            </div>
          </fieldset>
          <label className="attestation"><input name="synthetic_only" type="checkbox" required/> {t('أؤكد أن الملف يحتوي على بيانات اصطناعية فقط.', 'I confirm this file contains synthetic demonstration data only.')}</label>
          <button type="submit" className="button primary"><Icon name="check"/> {t('معاينة التحقق', 'Preview Validation')}</button>
        </fieldset>
      </form>
    </section>
    <div className="intake-result">{busy && <Status>{busy === 'preview' ? t('جارٍ فحص الملف…', 'Validating file…') : t('جارٍ حفظ التشغيل وتحليله…', 'Saving and analyzing run…')}</Status>}
    {error && <Failure>{error}</Failure>}
    {preview && <section className="panel detail-panel form-stack preview-panel" aria-label={t('نتيجة المعاينة', 'Preview Result')}>
      <div className="panel-heading"><h2>{t('نتيجة المعاينة', 'Preview Result')}</h2><Icon name="check"/></div>
      <p role="status" className={preview.result.quality.quarantined_rows ? 'notice caution' : 'notice success'}>
        {t(
          `${num(preview.result.quality.valid_rows)} سجل صالح و${num(preview.result.quality.quarantined_rows)} سجل معزول.`,
          `${num(preview.result.quality.valid_rows)} valid rows and ${num(preview.result.quality.quarantined_rows)} quarantined rows.`,
        )}
      </p>
      {preview.result.quality.issue_count > preview.result.issues.length &&
        <p className="muted">
          {t(
            `تظهر أول ${num(preview.result.issues.length)} مشكلة في المعاينة. يعرض التشغيل المحفوظ جميع المشاكل.`,
            `Showing the first ${num(preview.result.issues.length)} issues in preview. The saved run retains all issues.`,
          )}
        </p>}
      <IssueTable items={preview.result.issues}/>
      <button className="button primary" onClick={() => void save()} disabled={Boolean(busy)}>{t('حفظ التشغيل وتحليله', 'Save & Analyze Run')}</button>
    </section>}</div></div>
  </>
}
