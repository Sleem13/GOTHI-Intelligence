import { useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { createImport, explainError, previewImport, UNITS } from './api'
import type { Column, ImportInput, Preview, Run, Unit } from './api'
import { columns, Failure, Icon, IssueTable, n, Status } from './ui'

const defaultMapping = { unit: 'unit', day: 'day', beds: 'beds', occupied: 'occupied' }
const headerName = /^[A-Za-z_][A-Za-z0-9_ -]{0,63}$/

function importInput(form: FormData, file: File | undefined): ImportInput {
  if (!file?.size) throw new Error('اختر ملفاً اصطناعياً.')
  const extension = file.name.split('.').at(-1)?.toLowerCase()
  if (extension !== 'csv' && extension !== 'xlsx') throw new Error('اختر ملف CSV أو XLSX.')
  if (file.size > 1024 * 1024) throw new Error('الحد الأقصى لحجم الملف هو ١ ميبيبايت.')
  const expected_units = form.getAll('expected_units') as Unit[]
  if (!expected_units.length) throw new Error('حدد وحدة اصطناعية واحدة على الأقل.')
  const mapping = {
    unit: String(form.get('unit')), day: String(form.get('day')),
    beds: String(form.get('beds')), occupied: String(form.get('occupied')),
  }
  if (Object.values(mapping).some(name => !headerName.test(name))) {
    throw new Error('استخدم أسماء أعمدة بأحرف لاتينية. يبدأ الاسم بحرف أو شرطة سفلية، ويقبل الأرقام والمسافات والشرطات.')
  }
  if (new Set(Object.values(mapping)).size !== 4) {
    throw new Error('طابق كل حقل مع اسم عمود مختلف.')
  }
  return {
    file, kind: extension,
    scope: { start: String(form.get('start')), end: String(form.get('end')), expected_units },
    mapping,
  }
}

export function ImportView({ onRun }: { onRun: (run: Run) => void }) {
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
      input = importInput(new FormData(event.currentTarget), selectedFile)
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
    <ol className="intake-steps" aria-label="مراحل الاستيراد">{['اختيار الملف', 'تحديد نطاق البيانات', 'مطابقة الحقول', 'مراجعة الجودة', 'الحفظ والتحليل'].map((label, i) =>
      <li key={label} aria-current={(i === (preview ? 4 : step)) ? 'step' : undefined}><span>{n(i + 1)}</span>{label}</li>)}</ol>
    <div className="intake-layout" data-reviewed={Boolean(preview)}><section className="panel detail-panel">
      <form onSubmit={review} onChange={event => {
        setPreview(undefined); setError(undefined)
        const name = event.target instanceof HTMLInputElement ? event.target.name : ''
        if (selectedFile && name) setStep(name === 'synthetic_only' ? 3 : Object.hasOwn(defaultMapping, name) ? 2 : 1)
      }}>
        <fieldset disabled={Boolean(busy)} className="import-fields">
          <div className="panel-heading"><h2>ملف البيانات</h2><Icon name="import"/></div>
          <div className="drop-zone" onDragOver={event => event.preventDefault()} onDrop={event => {
            event.preventDefault()
            if (busy) return
            setPreview(undefined)
            if (event.dataTransfer.files.length !== 1) { selectFile(undefined); setError('اختر ملفاً واحداً فقط.'); return }
            setError(undefined); selectFile(event.dataTransfer.files[0])
            if (fileInput.current) fileInput.current.value = ''
          }}><Icon name="import"/><div><label className="file-picker"><span>اختيار ملف اصطناعي</span><input aria-label="اختيار ملف اصطناعي" ref={fileInput} type="file"
            accept=".csv,.xlsx" aria-describedby="file-help" onChange={event => selectFile(event.target.files?.[0])}/></label>
            <span className="muted">{selectedFile ? <bdi>{selectedFile.name}</bdi> : 'اسحب الملف إلى هنا أو اختره من جهازك.'}</span></div></div>
          <p className="muted" id="file-help">CSV بترميز UTF-8 أو ملف XLSX بورقة واحدة. الحد الأقصى ١ ميبيبايت و١٬٠٠٠ سطر بيانات.</p>

          <fieldset className="import-group">
            <legend>نطاق التحليل</legend>
            <div className="form-grid">
              <label className="field">بداية الفترة<input name="start" type="date" required dir="ltr"/></label>
              <label className="field">نهاية الفترة<input name="end" type="date" required dir="ltr"/></label>
            </div>
            <div className="check-row">
              {UNITS.map(unit => <label key={unit}><input name="expected_units" type="checkbox" value={unit}/> <bdi>{unit}</bdi></label>)}
            </div>
          </fieldset>
          <fieldset className="import-group">
            <legend>مطابقة أسماء الأعمدة</legend>
            <div className="form-grid mapping-grid">
              {(Object.keys(defaultMapping) as Column[]).map(column => (
                <label className="field" key={column}>{columns[column]}
                  <input name={column} defaultValue={defaultMapping[column]} maxLength={64} required dir="ltr"/>
                </label>
              ))}
            </div>
          </fieldset>
          <label className="attestation"><input name="synthetic_only" type="checkbox" required/> أؤكد أن الملف يحتوي على بيانات اصطناعية فقط.</label>
          <button type="submit" className="button primary"><Icon name="check"/> معاينة التحقق</button>
        </fieldset>
      </form>
    </section>
    <div className="intake-result">{busy && <Status>{busy === 'preview' ? 'جارٍ فحص الملف…' : 'جارٍ حفظ التشغيل وتحليله…'}</Status>}
    {error && <Failure>{error}</Failure>}
    {preview && <section className="panel detail-panel form-stack preview-panel" aria-label="نتيجة المعاينة">
      <div className="panel-heading"><h2>نتيجة المعاينة</h2><Icon name="check"/></div>
      <p role="status" className={preview.result.quality.quarantined_rows ? 'notice caution' : 'notice success'}>
        {n(preview.result.quality.valid_rows)} سجل صالح و{n(preview.result.quality.quarantined_rows)} سجل معزول.</p>
      {preview.result.quality.issue_count > preview.result.issues.length &&
        <p className="muted">تظهر أول {n(preview.result.issues.length)} مشكلة في المعاينة. يعرض التشغيل المحفوظ جميع المشاكل.</p>}
      <IssueTable items={preview.result.issues}/>
      <button className="button primary" onClick={() => void save()} disabled={Boolean(busy)}>حفظ التشغيل وتحليله</button>
    </section>}</div></div>
  </>
}
