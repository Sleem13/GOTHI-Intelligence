import { useCallback, useEffect, useState } from 'react'
import { explainError } from './api'
import type { Role } from './governanceApi'
import { useLocale } from './i18n'
import {
  createInstitutionalFacility,
  ensurePeriod,
  getReconciliationIssueDetail,
  importDriveFile,
  listBatchObservations,
  listDriveFiles,
  listDriveFolders,
  listInstitutionalFacilities,
  listPeriods,
  listReconciliationQueue,
  listRegisteredDocuments,
  listSourceProviders,
  preflightInstitutionalWorkbook,
  previewDriveFile,
  registerFacilityAlias,
  registerInstitutionalWorkbook,
  runReconciliationJob,
  submitReconciliationDecision,
} from './institutionalApi'
import type {
  DriveFileItem,
  DriveFolderItem,
  ImportObservation,
  InstitutionalFacility,
  PreflightResult,
  ReconciliationIssue,
  RegisteredDocumentItem,
  ReportingPeriod,
  SourceProviderStatus,
} from './institutionalApi'
import { Failure, Status, Table } from './ui'
import './institutionalHub.css'

type HubTab = 'intake' | 'registry' | 'validation' | 'reconciliation'

export function InstitutionalDataHub({ role }: { role: Role }) {
  const { locale, t, num } = useLocale()
  const canWrite = role === 'admin' || role === 'analyst'
  const isAdmin = role === 'admin'

  const [tab, setTab] = useState<HubTab>('intake')
  const [periodKey, setPeriodKey] = useState('2026-10')
  const [newPeriodInput, setNewPeriodInput] = useState('2026-10')
  const [periods, setPeriods] = useState<ReportingPeriod[]>([])
  const [facilities, setFacilities] = useState<InstitutionalFacility[]>([])
  const [documents, setDocuments] = useState<RegisteredDocumentItem[]>([])
  const [issues, setIssues] = useState<ReconciliationIssue[]>([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string>()
  const [banner, setBanner] = useState<string>()

  // Upload & Preflight state (Unified Local Upload + Google Drive Source Provider)
  const [sourceMode, setSourceMode] = useState<'local' | 'gdrive'>('local')
  const [selectedFile, setSelectedFile] = useState<File | null>(null)
  const [logicalKey, setLogicalKey] = useState('')
  const [preflight, setPreflight] = useState<PreflightResult | null>(null)
  const [providers, setProviders] = useState<SourceProviderStatus[]>([])
  const [driveFolders, setDriveFolders] = useState<DriveFolderItem[]>([])
  const [selectedFolderId, setSelectedFolderId] = useState<string>('')
  const [driveFiles, setDriveFiles] = useState<DriveFileItem[]>([])
  const [busy, setBusy] = useState(false)

  // Registry & Alias forms
  const [aliasRaw, setAliasRaw] = useState('')
  const [aliasFamily, setAliasFamily] = useState('master_statistical_workbook')
  const [aliasFacilityId, setAliasFacilityId] = useState('')
  const [facCode, setFacCode] = useState('')
  const [facNameAr, setFacNameAr] = useState('')
  const [facNameEn, setFacNameEn] = useState('')

  // Validation & Cell Provenance state
  const [selectedBatchId, setSelectedBatchId] = useState<string>('')
  const [obsFilter, setObsFilter] = useState<'all' | 'valid' | 'warning' | 'quarantined'>('all')
  const [grainFilter, setGrainFilter] = useState<'all' | 'specialty_detail' | 'facility_total'>('all')
  const [observations, setObservations] = useState<ImportObservation[]>([])
  const [selectedObs, setSelectedObs] = useState<ImportObservation | null>(null)

  // Reconciliation state
  const [sourceAId, setSourceAId] = useState('')
  const [sourceBId, setSourceBId] = useState('')
  const [selectedIssue, setSelectedIssue] = useState<ReconciliationIssue | null>(null)
  const [decisionAction, setDecisionAction] = useState<'approve' | 'select_a' | 'select_b' | 'manual_override' | 'clarify' | 'escalate'>('approve')
  const [decisionReason, setDecisionReason] = useState('')
  const [manualValue, setManualValue] = useState('')

  const refreshAll = useCallback(async (activePeriod?: string) => {
    setLoading(true)
    setError(undefined)
    try {
      const p = activePeriod ?? periodKey
      const [pRes, fRes, dRes, rRes] = await Promise.all([
        listPeriods(),
        listInstitutionalFacilities(),
        listRegisteredDocuments(p || undefined),
        listReconciliationQueue(p || undefined),
      ])
      setPeriods(pRes.items)
      setFacilities(fRes.items)
      setDocuments(dRes.items)
      setIssues(rRes.items)
      setAliasFacilityId(prev => prev || fRes.items[0]?.id || '')
      const latestBatch = dRes.items.find(d => d.batch_id)?.batch_id ?? ''
      setSelectedBatchId(prev => prev || latestBatch)
      const masterVer = dRes.items.find(d => d.template_family === 'master_statistical_workbook' && d.version_status === 'extracted')
      const ccVer = dRes.items.find(d => d.template_family === 'critical_care_analysis' && d.version_status === 'extracted')
      if (masterVer) setSourceAId(prev => prev || masterVer.source_version_id)
      if (ccVer) setSourceBId(prev => prev || ccVer.source_version_id)
    } catch (err) {
      setError(explainError(err))
    } finally {
      setLoading(false)
    }
  }, [periodKey])

  useEffect(() => {
    let active = true
    const controller = new AbortController()
    Promise.all([
      listPeriods(controller.signal),
      listInstitutionalFacilities(controller.signal),
      listRegisteredDocuments(periodKey || undefined, controller.signal),
      listReconciliationQueue(periodKey || undefined, undefined, controller.signal),
    ]).then(([pRes, fRes, dRes, rRes]) => {
      if (!active) return
      setPeriods(pRes.items)
      setFacilities(fRes.items)
      setDocuments(dRes.items)
      setIssues(rRes.items)
      setAliasFacilityId(prev => prev || fRes.items[0]?.id || '')
      const latestBatch = dRes.items.find(d => d.batch_id)?.batch_id ?? ''
      setSelectedBatchId(prev => prev || latestBatch)
      const masterVer = dRes.items.find(d => d.template_family === 'master_statistical_workbook' && d.version_status === 'extracted')
      const ccVer = dRes.items.find(d => d.template_family === 'critical_care_analysis' && d.version_status === 'extracted')
      if (masterVer) setSourceAId(prev => prev || masterVer.source_version_id)
      if (ccVer) setSourceBId(prev => prev || ccVer.source_version_id)
    }).catch(err => {
      if (active && !controller.signal.aborted) setError(explainError(err))
    })
    return () => { active = false; controller.abort() }
  }, [periodKey])

  useEffect(() => {
    if (tab !== 'validation' || !selectedBatchId) return
    let active = true
    const controller = new AbortController()
    listBatchObservations(
      selectedBatchId,
      {
        validation_status: obsFilter === 'all' ? undefined : obsFilter,
        row_grain: grainFilter === 'all' ? undefined : grainFilter,
        limit: 120,
      },
      controller.signal,
    ).then(res => {
      if (!active) return
      setObservations(res.items)
      setSelectedObs(prev => (prev && res.items.some(i => i.id === prev.id) ? prev : res.items[0] ?? null))
    }).catch(err => {
      if (active && !controller.signal.aborted) setError(explainError(err))
    })
    return () => { active = false; controller.abort() }
  }, [tab, selectedBatchId, obsFilter, grainFilter])

  useEffect(() => {
    if (tab !== 'intake' || sourceMode !== 'gdrive') return
    let active = true
    const controller = new AbortController()
    Promise.all([
      listSourceProviders(controller.signal),
      listDriveFolders(controller.signal),
      listDriveFiles({ folder_id: selectedFolderId || undefined, period_key: periodKey || undefined }, controller.signal),
    ]).then(([provRes, foldRes, fileRes]) => {
      if (!active) return
      setProviders(provRes.items ?? [])
      setDriveFolders(foldRes.items ?? [])
      setDriveFiles(fileRes.items ?? [])
    }).catch(err => {
      if (active && !controller.signal.aborted) setError(explainError(err))
    })
    return () => { active = false; controller.abort() }
  }, [tab, sourceMode, selectedFolderId, periodKey])

  async function handleDrivePreview(fileId: string) {
    setBusy(true); setError(undefined); setBanner(undefined)
    try {
      const res = await previewDriveFile(fileId, periodKey)
      setPreflight(res.preview)
      if (res.preview.unresolved_aliases.length > 0) setAliasRaw(res.preview.unresolved_aliases[0])
      setBanner(t(
        `معاينة Google Drive (${res.file.name}): القالب ${res.preview.template_recognition.family} (ثقة ${Math.round(res.preview.template_recognition.confidence * 100)}%).`,
        `Google Drive preview (${res.file.name}): detected ${res.preview.template_recognition.family} (${Math.round(res.preview.template_recognition.confidence * 100)}% confidence).`,
      ))
    } catch (err) {
      setPreflight(null)
      setError(explainError(err))
    } finally { setBusy(false) }
  }

  async function handleDriveImport(fileId: string) {
    setBusy(true); setError(undefined); setBanner(undefined)
    try {
      const res = await importDriveFile(fileId, periodKey)
      setSelectedBatchId(res.batch_id)
      setBanner(t(
        `تم استيراد الإصدار v${res.version_no} من Google Drive بنجاح (${res.valid_count} صالحة، ${res.warning_count} تحذيرات، ${res.quarantined_count} معزولة).`,
        `Imported version v${res.version_no} from Google Drive (${res.valid_count} valid, ${res.warning_count} warnings, ${res.quarantined_count} quarantined).`,
      ))
      const refreshedFiles = await listDriveFiles({ folder_id: selectedFolderId || undefined, period_key: periodKey || undefined })
      setDriveFiles(refreshedFiles.items ?? [])
      await refreshAll(periodKey)
    } catch (err) {
      setError(explainError(err))
    } finally { setBusy(false) }
  }

  function syncStateLabel(state: DriveFileItem['sync_state']) {
    switch (state) {
      case 'new_document': return { label: t('مستند جديد', 'New document'), cls: 'ok' }
      case 'updated_version': return { label: t('إصدار محدّث', 'Updated version'), cls: 'warning' }
      case 'previously_imported': return { label: t('مستورد سابقاً', 'Previously imported'), cls: 'neutral' }
      case 'awaiting_review': return { label: t('بانتظار المراجعة', 'Awaiting review'), cls: 'warning' }
      case 'quarantined': return { label: t('معزول', 'Quarantined'), cls: 'danger' }
      case 'approved': return { label: t('معتمد', 'Approved'), cls: 'ok' }
    }
  }

  function connStatusLabel(status: SourceProviderStatus['connection_status']) {
    switch (status) {
      case 'connected': return { label: t('متصل', 'Connected'), cls: 'ok' }
      case 'mock_connected': return { label: t('محاكاة اصطناعية فقط', 'Synthetic Mock Only'), cls: 'warning' }
      case 'not_configured': return { label: t('غير مهيأ', 'Not configured'), cls: 'neutral' }
      case 'access_unavailable': return { label: t('الوصول غير متاح', 'Access unavailable'), cls: 'danger' }
      case 'auth_expired': return { label: t('انتهت المصادقة', 'Auth expired'), cls: 'danger' }
    }
  }

  async function handleEnsurePeriod(event: React.FormEvent) {
    event.preventDefault()
    setBusy(true); setError(undefined); setBanner(undefined)
    try {
      const created = await ensurePeriod(newPeriodInput.trim())
      setPeriodKey(created.period_key)
      setBanner(t(`تم تفعيل الفترة ${created.period_key} (${created.days_in_month} يوماً).`, `Period ${created.period_key} ready (${created.days_in_month} days).`))
      await refreshAll(created.period_key)
    } catch (err) {
      setError(explainError(err))
    } finally { setBusy(false) }
  }

  async function handlePreflight() {
    if (!selectedFile) return
    setBusy(true); setError(undefined); setBanner(undefined)
    try {
      const res = await preflightInstitutionalWorkbook(selectedFile)
      setPreflight(res)
      if (res.unresolved_aliases.length > 0) setAliasRaw(res.unresolved_aliases[0])
      setBanner(t(
        `تم فحص الملف بأمان: القالب المتوقع ${res.template_recognition.family} (ثقة ${Math.round(res.template_recognition.confidence * 100)}%).`,
        `Preflight passed safely: detected ${res.template_recognition.family} (${Math.round(res.template_recognition.confidence * 100)}% confidence).`,
      ))
    } catch (err) {
      setPreflight(null)
      setError(explainError(err))
    } finally { setBusy(false) }
  }

  async function handleRegisterAndImport() {
    if (!selectedFile) return
    setBusy(true); setError(undefined); setBanner(undefined)
    try {
      const family = preflight?.template_recognition.family
      const res = await registerInstitutionalWorkbook(selectedFile, {
        period_key: periodKey,
        template_family: family === 'master_statistical_workbook' || family === 'critical_care_analysis' ? family : undefined,
        data_classification: 'synthetic_demonstration',
        logical_key: logicalKey.trim() || undefined,
      })
      setSelectedBatchId(res.batch_id)
      setBanner(t(
        `تم تسجيل الإصدار v${res.version_no} واستخراج الدفعة (${res.valid_count} صالحة، ${res.warning_count} تحذيرات، ${res.quarantined_count} معزولة).`,
        `Registered version v${res.version_no} (${res.valid_count} valid, ${res.warning_count} warnings, ${res.quarantined_count} quarantined).`,
      ))
      await refreshAll(periodKey)
      setTab('validation')
    } catch (err) {
      setError(explainError(err))
    } finally { setBusy(false) }
  }

  async function handleRegisterAlias(event: React.FormEvent) {
    event.preventDefault()
    if (!aliasRaw.trim() || !aliasFacilityId) return
    setBusy(true); setError(undefined); setBanner(undefined)
    try {
      const res = await registerFacilityAlias({
        raw_alias: aliasRaw.trim(),
        source_family: aliasFamily,
        facility_id: aliasFacilityId,
      })
      setAliasRaw('')
      setBanner(t(`تم ربط الاسم البديل "${res.normalized_alias}" بالمنشأة المحددة.`, `Mapped alias "${res.normalized_alias}" to selected facility.`))
      await refreshAll(periodKey)
    } catch (err) {
      setError(explainError(err))
    } finally { setBusy(false) }
  }

  async function handleCreateFacility(event: React.FormEvent) {
    event.preventDefault()
    if (!facCode.trim() || !facNameAr.trim() || !facNameEn.trim()) return
    setBusy(true); setError(undefined); setBanner(undefined)
    try {
      const created = await createInstitutionalFacility({
        facility_code: facCode.trim().toUpperCase(),
        name_ar: facNameAr.trim(),
        name_en: facNameEn.trim(),
        facility_type: 'teaching_hospital',
        verification_status: 'synthetic_fixture',
      })
      setFacCode(''); setFacNameAr(''); setFacNameEn('')
      setAliasFacilityId(created.id)
      setBanner(t(`تمت إضافة المنشأة ${created.facility_code} إلى السجل المؤسسي.`, `Registered facility ${created.facility_code}.`))
      await refreshAll(periodKey)
    } catch (err) {
      setError(explainError(err))
    } finally { setBusy(false) }
  }

  async function handleRunReconciliation() {
    if (!sourceAId || !sourceBId) return
    setBusy(true); setError(undefined); setBanner(undefined)
    try {
      const res = await runReconciliationJob({
        period_key: periodKey,
        domain_code: 'critical_care',
        source_a_version_id: sourceAId,
        source_b_version_id: sourceBId,
      })
      setBanner(t(
        `اكتملت مطابقة ${res.rule_id}: ${res.matched_count} متطابقة، ${res.conflicts_created} تعارضاً للمراجعة (بدون استبدال صامت).`,
        `${res.rule_id} complete: ${res.matched_count} matched, ${res.conflicts_created} conflicts queued (zero silent overwrites).`,
      ))
      await refreshAll(periodKey)
    } catch (err) {
      setError(explainError(err))
    } finally { setBusy(false) }
  }

  async function handleInspectIssue(issueId: string) {
    setError(undefined)
    try {
      const detail = await getReconciliationIssueDetail(issueId)
      setSelectedIssue(detail)
    } catch (err) {
      setError(explainError(err))
    }
  }

  async function handleDecide(event: React.FormEvent) {
    event.preventDefault()
    if (!selectedIssue || !decisionReason.trim()) return
    setBusy(true); setError(undefined); setBanner(undefined)
    try {
      const updated = await submitReconciliationDecision(selectedIssue.id, {
        action: decisionAction,
        reason: decisionReason.trim(),
        manual_value: decisionAction === 'manual_override' ? Number(manualValue) : undefined,
      })
      setSelectedIssue(updated)
      setDecisionReason('')
      setManualValue('')
      setBanner(t(`تم تسجيل قرار المراجعة (${updated.status} · مراجعة #${updated.revision_no}).`, `Recorded review decision (${updated.status} · rev #${updated.revision_no}).`))
      await refreshAll(periodKey)
    } catch (err) {
      setError(explainError(err))
    } finally { setBusy(false) }
  }

  const openConflicts = issues.filter(i => i.status !== 'RESOLVED' && i.status !== 'SUPERSEDED').length
  const totalQuarantined = documents.reduce((acc, d) => acc + (d.quarantined_count ?? 0), 0)

  return (
    <section className="hub-grid" aria-label={t('مركز البيانات المؤسسي', 'Institutional Data Hub')}>
      <div className="hub-notice" role="note">
        {t(
          'نطاق المرحلة ب (تأسيس البيانات المؤسسية): جميع الملفات والمنشآت التجريبية اصطناعية فقط. قاعدة الأولوية REC-CC-01 معتمدة لنطاق الرعايات فقط، بينما تبقى بقية القواعد والمؤشرات قيد الاعتماد المؤسسي.',
          'Phase B Institutional Data Foundation: synthetic demonstration scope only. Source priority REC-CC-01 applies exclusively to Critical Care; all other KPI & source-priority policies remain provisional.',
        )}
      </div>

      <div className="hub-cards">
        <div className="hub-kpi"><small>{t('المنشآت المصرّح بها', 'Authorized Facilities')}</small><strong>{num(facilities.length)}</strong></div>
        <div className="hub-kpi"><small>{t('إصدارات المصادر المسجلة', 'Registered Source Versions')}</small><strong>{num(documents.length)}</strong></div>
        <div className="hub-kpi"><small>{t('السجلات المعزولة', 'Quarantined Records')}</small><strong>{num(totalQuarantined)}</strong></div>
        <div className="hub-kpi"><small>{t('تعارضات المطابقة المفتوحة', 'Open Reconciliation Issues')}</small><strong>{num(openConflicts)}</strong></div>
      </div>

      <div className="hub-tabs" role="tablist" aria-label={t('أقسام مركز البيانات المؤسسي', 'Institutional Data Hub Sections')}>
        {([
          ['intake', 'تسجيل ورفع المصادر', 'Source Intake & Preflight'],
          ['registry', 'سجل المنشآت والأسماء البديلة', 'Facility Registry & Aliases'],
          ['validation', 'التحقق والعزل وتتبع الخلايا', 'Validation & Cell Provenance'],
          ['reconciliation', 'طابور المطابقة (REC-CC-01)', 'Reconciliation Queue (REC-CC-01)'],
        ] as [HubTab, string, string][]).map(([key, ar, en]) => (
          <button
            key={key}
            type="button"
            role="tab"
            className="hub-tab"
            aria-selected={tab === key}
            onClick={() => setTab(key)}
          >
            {locale === 'ar' ? ar : en}
          </button>
        ))}
      </div>

      {error && <Failure retry={() => void refreshAll()}>{error}</Failure>}
      {banner && <Status>{banner}</Status>}
      {loading && <Status>{t('جارٍ تحديث بيانات المركز المؤسسي…', 'Refreshing institutional data hub…')}</Status>}

      {tab === 'intake' && (
        <div className="hub-grid">
          <div className="panel detail-panel form-stack">
            <h2>{t('١. اختيار أو إنشاء فترة التقرير', '1. Reporting Period Selection')}</h2>
            <form className="hub-form-row" onSubmit={e => void handleEnsurePeriod(e)}>
              <label className="field">
                {t('الفترة النشطة (YYYY-MM)', 'Active Period (YYYY-MM)')}
                <select dir="ltr" value={periodKey} onChange={e => setPeriodKey(e.target.value)}>
                  {!periods.some(p => p.period_key === periodKey) && <option value={periodKey}>{periodKey}</option>}
                  {periods.map(p => (
                    <option key={p.period_key} value={p.period_key}>
                      {p.period_key} ({p.days_in_month}d · {p.fiscal_half})
                    </option>
                  ))}
                </select>
              </label>
              {canWrite && (
                <>
                  <label className="field">
                    {t('تفعيل فترة جديدة', 'Register Period')}
                    <input dir="ltr" value={newPeriodInput} onChange={e => setNewPeriodInput(e.target.value)} placeholder="2026-10" />
                  </label>
                  <button className="button secondary" type="submit" disabled={busy}>
                    {t('تفعيل الفترة', 'Ensure Period')}
                  </button>
                </>
              )}
            </form>
          </div>

          {canWrite && (
            <div className="panel detail-panel form-stack">
              <div className="inst-panel-head">
                <h2>{t('٢. اختيار المصدر ومعاينة القالب ثم الاستيراد المعتمد', '2. Select Source, Preview Template & Approved Import')}</h2>
                <div className="hub-tabs" role="tablist" aria-label={t('مصدر استيراد الملفات', 'Import source provider')}>
                  <button
                    type="button"
                    role="tab"
                    className="hub-tab"
                    aria-selected={sourceMode === 'local'}
                    onClick={() => { setSourceMode('local'); setPreflight(null) }}
                  >
                    {t('رفع ملف محلي', 'Local File Upload')}
                  </button>
                  <button
                    type="button"
                    role="tab"
                    className="hub-tab"
                    aria-selected={sourceMode === 'gdrive'}
                    onClick={() => { setSourceMode('gdrive'); setPreflight(null) }}
                  >
                    {t('استيراد من Google Drive', 'Import from Google Drive')}
                  </button>
                </div>
              </div>

              {sourceMode === 'local' ? (
                <div className="hub-form-row">
                  <label className="field">
                    {t('ملف إكسل اصطناعي (.xlsx)', 'Synthetic Excel Workbook (.xlsx)')}
                    <input
                      type="file"
                      accept=".xlsx,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                      onChange={e => { setSelectedFile(e.target.files?.[0] ?? null); setPreflight(null) }}
                    />
                  </label>
                  <label className="field">
                    {t('المعرّف المنطقي للوثيقة (اختياري)', 'Document Logical Key (optional)')}
                    <input dir="ltr" value={logicalKey} onChange={e => setLogicalKey(e.target.value)} placeholder="2026-10:master" />
                  </label>
                  <button type="button" className="button secondary" disabled={!selectedFile || busy} onClick={() => void handlePreflight()}>
                    {t('معاينة القالب والفحص', 'Preflight Preview')}
                  </button>
                  <button type="button" className="button primary" disabled={!selectedFile || busy} onClick={() => void handleRegisterAndImport()}>
                    {t('تسجيل واستيراد الدفعة', 'Register & Import')}
                  </button>
                </div>
              ) : (
                <div className="form-stack">
                  <div className="hub-cards">
                    {providers.filter(p => p.provider_type === 'google_drive').map(p => {
                      const badge = connStatusLabel(p.connection_status)
                      return (
                        <div className="hub-kpi" key={p.provider_id}>
                          <div style={{ display: 'flex', justifyContent: 'space-between', gap: '0.5rem', alignItems: 'center' }}>
                            <small>{locale === 'en' ? p.label_en : p.label_ar}</small>
                            <span className={`hub-badge ${badge.cls}`}>{badge.label}</span>
                          </div>
                          <p className="muted" style={{ fontSize: '0.8rem', margin: '0.35rem 0 0' }}>
                            {locale === 'en' ? p.notice_en : p.notice_ar}
                          </p>
                        </div>
                      )
                    })}
                  </div>

                  <div className="hub-form-row">
                    <label className="field">
                      {t('المجلد المصرّح به (للقراءة فقط)', 'Allowlisted Folder (Read-Only)')}
                      <select value={selectedFolderId} onChange={e => setSelectedFolderId(e.target.value)}>
                        <option value="">{t('جميع المجلدات المصرّح بها', 'All allowlisted folders')}</option>
                        {driveFolders.map(f => (
                          <option key={f.folder_id} value={f.folder_id}>
                            {locale === 'en' ? f.name_en : f.name_ar}
                          </option>
                        ))}
                      </select>
                    </label>
                  </div>

                  {driveFiles.length === 0 ? (
                    <p className="muted">
                      {t('لا توجد ملفات مطابقة لهذه الفترة في المجلد المحدد.', 'No matching files in the selected folder for this period.')}
                    </p>
                  ) : (
                    <Table
                      label={t('ملفات Google Drive المصرّح بها', 'Allowlisted Google Drive files')}
                      headers={
                        locale === 'en'
                          ? ['Document & Format', 'Period / Version', 'Sync State', 'Actions']
                          : ['المستند والصيغة', 'الفترة والإصدار', 'حالة المزامنة', 'الإجراءات']
                      }
                    >
                      {driveFiles.map(f => {
                        const badge = syncStateLabel(f.sync_state)
                        return (
                          <tr key={f.file_id}>
                            <td>
                              <div><strong dir="ltr">{f.name}</strong></div>
                              <small className="muted">
                                {f.source_kind === 'google_sheet'
                                  ? t('Google Sheets أصلي (تصدير XLSX للقراءة فقط)', 'Native Google Sheet (read-only XLSX export)')
                                  : t('ملف Excel (.xlsx)', 'Excel Workbook (.xlsx)')}
                                {' · '}<bdi>{f.template_hint}</bdi>
                              </small>
                              {(f.conversion_note_ar || f.conversion_note_en) && (
                                <div className="muted" style={{ fontSize: '0.76rem', marginTop: '0.2rem' }}>
                                  {locale === 'en' ? f.conversion_note_en : f.conversion_note_ar}
                                </div>
                              )}
                            </td>
                            <td>
                              <div className="hub-mono">{f.period_key}</div>
                              <small className="muted"><bdi>{f.version_token}</bdi></small>
                            </td>
                            <td>
                              <span className={`hub-badge ${badge.cls}`}>{badge.label}</span>
                            </td>
                            <td>
                              <div style={{ display: 'flex', gap: '0.4rem', flexWrap: 'wrap' }}>
                                <button
                                  type="button"
                                  className="button secondary"
                                  disabled={busy}
                                  onClick={() => void handleDrivePreview(f.file_id)}
                                >
                                  {t('معاينة القالب', 'Preview')}
                                </button>
                                <button
                                  type="button"
                                  className="button primary"
                                  disabled={busy}
                                  onClick={() => void handleDriveImport(f.file_id)}
                                >
                                  {t('استيراد معتمد', 'Approve & Import')}
                                </button>
                              </div>
                            </td>
                          </tr>
                        )
                      })}
                    </Table>
                  )}
                </div>
              )}

              {preflight && (
                <div className="form-stack">
                  <div className="hub-provenance-box">
                    <strong>{t('نتيجة الفحص الأمني والتعرف على القالب', 'Security Preflight & Template Recognition')}</strong>
                    <dl className="hub-provenance-grid">
                      <div><dt>{t('عائلة القالب', 'Template Family')}</dt><dd className="hub-mono">{preflight.template_recognition.family}</dd></div>
                      <div><dt>{t('درجة الثقة', 'Confidence')}</dt><dd>{Math.round(preflight.template_recognition.confidence * 100)}%</dd></div>
                      <div><dt>{t('الأوراق (ظاهرة / مخفية)', 'Sheets (Visible / Hidden)')}</dt><dd>{preflight.safety.visible_sheet_count} / {preflight.safety.hidden_sheet_count}</dd></div>
                      <div><dt>SHA-256</dt><dd className="hub-mono">{preflight.sha256.slice(0, 16)}…</dd></div>
                    </dl>
                    {preflight.warnings.length > 0 && (
                      <div>
                        <small>{t('تحذيرات هيكلية:', 'Structural warnings:')} </small>
                        {preflight.warnings.map(w => <span key={w} className="hub-badge warning" style={{ marginInlineEnd: '0.35rem' }}>{w}</span>)}
                      </div>
                    )}
                    {preflight.unresolved_aliases.length > 0 && (
                      <div>
                        <strong>{t('أسماء أوراق غير مربوطة بمنشآت:', 'Unresolved worksheet facility aliases:')}</strong>{' '}
                        {preflight.unresolved_aliases.map(al => (
                          <button
                            key={al}
                            type="button"
                            className="text-button"
                            onClick={() => { setAliasRaw(al); setAliasFamily(preflight.template_recognition.family); setTab('registry') }}
                          >
                            {al} ({t('ربط الآن', 'Map now')})
                          </button>
                        ))}
                      </div>
                    )}
                  </div>
                  <Table
                    label={t('هيكل أوراق العمل', 'Worksheet Inventory')}
                    headers={locale === 'ar'
                      ? ['الورقة', 'الحالة', 'الدور', 'الأبعاد', 'الخلايا المدمجة', 'مطابقة المنشأة']
                      : ['Worksheet', 'State', 'Role', 'Size', 'Merges', 'Facility Resolution']}
                  >
                    {preflight.sheets.map(sh => (
                      <tr key={sh.sheet_name}>
                        <td><bdi>{sh.sheet_name}</bdi></td>
                        <td><span className={`hub-badge ${sh.state === 'visible' ? 'valid' : 'neutral'}`}>{sh.state}</span></td>
                        <td className="hub-mono">{sh.role}</td>
                        <td className="hub-mono">{sh.max_row}×{sh.max_col}</td>
                        <td>{num(sh.merged_ranges)}</td>
                        <td>
                          <span className={`hub-badge ${sh.alias_status === 'resolved' ? 'valid' : sh.alias_status === 'not_applicable' ? 'neutral' : 'quarantined'}`}>
                            {sh.resolved_facility_id ?? sh.alias_status}
                          </span>
                        </td>
                      </tr>
                    ))}
                  </Table>
                </div>
              )}
            </div>
          )}

          <div className="panel detail-panel form-stack">
            <h2>{t('٣. الوثائق وإصدارات الاستيراد المسجلة', '3. Registered Source Documents & Versions')}</h2>
            {documents.length === 0 ? (
              <Status>{t('لا توجد وثائق مسجلة لهذه الفترة بعد.', 'No institutional documents registered for this period yet.')}</Status>
            ) : (
              <Table
                label={t('الوثائق المسجلة', 'Registered Documents')}
                headers={locale === 'ar'
                  ? ['المعرّف', 'القالب', 'الإصدار', 'الحالة', 'صالحة', 'تحذيرات', 'معزولة', 'إجراء']
                  : ['Logical Key', 'Template', 'Version', 'Status', 'Valid', 'Warnings', 'Quarantined', 'Action']}
              >
                {documents.map(doc => (
                  <tr key={doc.source_version_id}>
                    <td className="hub-mono">{doc.logical_key}</td>
                    <td className="hub-mono">{doc.template_family}</td>
                    <td>v{doc.version_no}</td>
                    <td><span className={`hub-badge ${doc.version_status === 'extracted' ? 'valid' : 'neutral'}`}>{doc.version_status}</span></td>
                    <td>{num(doc.valid_count ?? 0)}</td>
                    <td>{num(doc.warning_count ?? 0)}</td>
                    <td>{num(doc.quarantined_count ?? 0)}</td>
                    <td>
                      {doc.batch_id && (
                        <button type="button" className="text-button" onClick={() => { setSelectedBatchId(doc.batch_id!); setTab('validation') }}>
                          {t('فحص الدفعة', 'Inspect batch')}
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </Table>
            )}
          </div>
        </div>
      )}

      {tab === 'registry' && (
        <div className="hub-grid">
          <div className="hub-split">
            {canWrite && (
              <form className="panel detail-panel form-stack" onSubmit={e => void handleRegisterAlias(e)}>
                <h2>{t('ربط اسم بديل بمنشأة (منع التصادم)', 'Map Facility Alias (Collision-Protected)')}</h2>
                <label className="field">
                  {t('الاسم الظاهر في ملف الإكسل', 'Raw Alias in Workbook')}
                  <input value={aliasRaw} onChange={e => setAliasRaw(e.target.value)} placeholder={t('مثال: الشمال التجريبي', 'e.g. Synthetic North')} required />
                </label>
                <label className="field">
                  {t('عائلة المصدر', 'Source Family')}
                  <select dir="ltr" value={aliasFamily} onChange={e => setAliasFamily(e.target.value)}>
                    <option value="master_statistical_workbook">master_statistical_workbook</option>
                    <option value="critical_care_analysis">critical_care_analysis</option>
                    <option value="any">any</option>
                  </select>
                </label>
                <label className="field">
                  {t('المنشأة المستهدفة', 'Target Canonical Facility')}
                  <select value={aliasFacilityId} onChange={e => setAliasFacilityId(e.target.value)} required>
                    {facilities.map(f => <option key={f.id} value={f.id}>{f.facility_code} — {locale === 'ar' ? f.name_ar : f.name_en}</option>)}
                  </select>
                </label>
                <button className="button primary" type="submit" disabled={busy}>{t('حفظ الربط', 'Save Alias Mapping')}</button>
              </form>
            )}

            {isAdmin && (
              <form className="panel detail-panel form-stack" onSubmit={e => void handleCreateFacility(e)}>
                <h2>{t('إضافة منشأة تجريبية إلى السجل المؤسسي', 'Register Synthetic Facility')}</h2>
                <label className="field">
                  {t('الكود المؤسسي (ASCII)', 'Facility Code (ASCII)')}
                  <input dir="ltr" value={facCode} onChange={e => setFacCode(e.target.value)} placeholder="SYN-HOSP-EAST" required />
                </label>
                <label className="field">
                  {t('الاسم بالعربية', 'Arabic Name')}
                  <input value={facNameAr} onChange={e => setFacNameAr(e.target.value)} placeholder="مستشفى الشرق التجريبي" required />
                </label>
                <label className="field">
                  {t('الاسم بالإنجليزية', 'English Name')}
                  <input dir="ltr" value={facNameEn} onChange={e => setFacNameEn(e.target.value)} placeholder="Synthetic East Hospital" required />
                </label>
                <button className="button secondary" type="submit" disabled={busy}>{t('إضافة المنشأة', 'Create Facility')}</button>
              </form>
            )}
          </div>

          <div className="panel detail-panel form-stack">
            <h2>{t('سجل المنشآت المصرّح بها', 'Authorized Facility Registry')}</h2>
            <Table
              label={t('سجل المنشآت', 'Facility Registry')}
              headers={locale === 'ar'
                ? ['الكود', 'الاسم بالعربية', 'الاسم بالإنجليزية', 'النوع', 'الأسماء البديلة']
                : ['Code', 'Arabic Name', 'English Name', 'Type', 'Registered Aliases']}
            >
              {facilities.map(f => (
                <tr key={f.id}>
                  <td className="hub-mono">{f.facility_code}</td>
                  <td><bdi>{f.name_ar}</bdi></td>
                  <td dir="ltr">{f.name_en}</td>
                  <td className="hub-mono">{f.facility_type}</td>
                  <td>{f.aliases.map(a => a.raw_alias).join(' · ') || '—'}</td>
                </tr>
              ))}
            </Table>
          </div>
        </div>
      )}

      {tab === 'validation' && (
        <div className="hub-grid">
          <div className="panel detail-panel form-stack">
            <h2>{t('ملخص التحقق والسجلات المعزولة ومستوى الصف', 'Import Validation Summary, Quarantine & Row Grain')}</h2>
            <div className="hub-form-row">
              <label className="field">
                {t('دفعة الاستيراد', 'Import Batch')}
                <select dir="ltr" value={selectedBatchId} onChange={e => setSelectedBatchId(e.target.value)}>
                  {documents.filter(d => d.batch_id).map(d => (
                    <option key={d.batch_id!} value={d.batch_id!}>
                      {d.logical_key} · v{d.version_no} ({d.batch_status})
                    </option>
                  ))}
                </select>
              </label>
              <label className="field">
                {t('حالة التحقق', 'Validation Status')}
                <select value={obsFilter} onChange={e => setObsFilter(e.target.value as typeof obsFilter)}>
                  <option value="all">{t('الكل', 'All')}</option>
                  <option value="valid">{t('صالحة', 'Valid')}</option>
                  <option value="warning">{t('تحذيرات', 'Warnings')}</option>
                  <option value="quarantined">{t('معزولة', 'Quarantined')}</option>
                </select>
              </label>
              <label className="field">
                {t('مستوى السطر (منع الازدواج)', 'Row Grain (Double-Count Guard)')}
                <select value={grainFilter} onChange={e => setGrainFilter(e.target.value as typeof grainFilter)}>
                  <option value="all">{t('الكل', 'All')}</option>
                  <option value="specialty_detail">{t('تفصيل تخصص (specialty_detail)', 'Specialty Detail')}</option>
                  <option value="facility_total">{t('إجمالي منشأة (facility_total)', 'Facility Subtotal')}</option>
                </select>
              </label>
            </div>

            {selectedObs && (
              <div className="hub-provenance-box" aria-label={t('فاحص مصدر الخلية', 'Cell-Level Provenance Inspector')}>
                <strong>{t('تتبع مصدر الخلية (Cell-Level Provenance)', 'Cell-Level Provenance Inspector')}</strong>
                <dl className="hub-provenance-grid">
                  <div><dt>{t('الورقة والخلية', 'Sheet & Cell')}</dt><dd className="hub-mono">{selectedObs.provenance.sheet_name} ! {selectedObs.provenance.cell_ref}</dd></div>
                  <div><dt>{t('القيمة الخام', 'Raw Text')}</dt><dd className="hub-mono">{selectedObs.provenance.raw_text ?? 'NULL'}</dd></div>
                  <div><dt>{t('صيغة إكسل', 'Formula')}</dt><dd className="hub-mono">{selectedObs.provenance.formula_text ?? '—'}</dd></div>
                  <div><dt>{t('حالة القيمة', 'Value State')}</dt><dd className="hub-mono">{selectedObs.value_state}</dd></div>
                  <div><dt>{t('مستوى السطر', 'Row Grain')}</dt><dd className="hub-mono">{selectedObs.row_grain} ({selectedObs.provenance.is_subtotal ? 'subtotal' : 'detail'})</dd></div>
                  <div><dt>{t('رموز الجودة', 'Quality Codes')}</dt><dd className="hub-mono">{selectedObs.quality_codes.join(', ') || 'none'}</dd></div>
                </dl>
              </div>
            )}

            {observations.length === 0 ? (
              <Status>{t('لا توجد ملاحظات مطابقة للتصفية الحالية.', 'No observations match the active filter.')}</Status>
            ) : (
              <Table
                label={t('جدول الملاحظات المستخرجة', 'Extracted Observations')}
                headers={locale === 'ar'
                  ? ['المنشأة', 'الرعاية', 'التخصص', 'المؤشر', 'المستوى', 'القيمة', 'الحالة', 'الخلية']
                  : ['Facility', 'Care', 'Specialty', 'Metric', 'Grain', 'Value', 'State', 'Cell']}
              >
                {observations.map(obs => (
                  <tr key={obs.id}>
                    <td className="hub-mono">{obs.facility_id ?? 'UNMAPPED'}</td>
                    <td>{obs.care_type ?? '—'}</td>
                    <td className="hub-mono">{obs.specialty_code ?? (obs.provenance.is_subtotal ? 'SUBTOTAL' : 'UNMAPPED')}</td>
                    <td className="hub-mono">{obs.metric_key}{obs.coverage_code ? `:${obs.coverage_code}` : ''}</td>
                    <td className="hub-mono">{obs.row_grain}</td>
                    <td className="hub-mono">{obs.numeric_value ?? 'NULL'}</td>
                    <td><span className={`hub-badge ${obs.validation_status}`}>{obs.value_state}</span></td>
                    <td>
                      <button type="button" className="text-button hub-mono" onClick={() => setSelectedObs(obs)}>
                        {obs.provenance.cell_ref}
                      </button>
                    </td>
                  </tr>
                ))}
              </Table>
            )}
          </div>
        </div>
      )}

      {tab === 'reconciliation' && (
        <div className="hub-grid">
          {canWrite && (
            <div className="panel detail-panel form-stack">
              <h2>{t('تشغيل المطابقة عبر المصادر (REC-CC-01)', 'Run Cross-Source Reconciliation (REC-CC-01)')}</h2>
              <div className="hub-form-row">
                <label className="field">
                  {t('المصدر أ (الإحصاء الأم)', 'Source A (Master Workbook)')}
                  <select dir="ltr" value={sourceAId} onChange={e => setSourceAId(e.target.value)}>
                    <option value="">{t('اختر إصداراً…', 'Select version…')}</option>
                    {documents.map(d => (
                      <option key={d.source_version_id} value={d.source_version_id}>
                        {d.logical_key} · v{d.version_no} ({d.template_family})
                      </option>
                    ))}
                  </select>
                </label>
                <label className="field">
                  {t('المصدر ب (ملف تحليل الرعايات)', 'Source B (Critical Care File)')}
                  <select dir="ltr" value={sourceBId} onChange={e => setSourceBId(e.target.value)}>
                    <option value="">{t('اختر إصداراً…', 'Select version…')}</option>
                    {documents.map(d => (
                      <option key={d.source_version_id} value={d.source_version_id}>
                        {d.logical_key} · v{d.version_no} ({d.template_family})
                      </option>
                    ))}
                  </select>
                </label>
                <button type="button" className="button primary" disabled={!sourceAId || !sourceBId || busy} onClick={() => void handleRunReconciliation()}>
                  {t('تنفيذ المطابقة', 'Run REC-CC-01')}
                </button>
              </div>
            </div>
          )}

          <div className="panel detail-panel form-stack">
            <h2>{t('طابور مراجعة تعارضات المصادر', 'Cross-Source Reconciliation Queue')}</h2>
            {issues.length === 0 ? (
              <Status>{t('لا توجد تعارضات مطابقة لهذه الفترة.', 'No reconciliation conflicts for this period.')}</Status>
            ) : (
              <Table
                label={t('تعارضات المطابقة', 'Reconciliation Conflicts')}
                headers={locale === 'ar'
                  ? ['المنشأة', 'التخصص / البند', 'المصدر أ', 'المصدر ب', 'الفرق', 'التوصية', 'الحالة', 'مراجعة']
                  : ['Facility', 'Specialty / Metric', 'Source A', 'Source B', 'Diff', 'Policy Rec.', 'Status', 'Review']}
              >
                {issues.map(iss => (
                  <tr key={iss.id}>
                    <td className="hub-mono">{iss.facility_id ?? '—'}</td>
                    <td className="hub-mono">{iss.specialty_code ?? '—'} · {iss.metric_key}</td>
                    <td className="hub-mono">{iss.value_a ?? 'NULL'} ({iss.source_a_ref.cell_ref ?? '—'})</td>
                    <td className="hub-mono">{iss.value_b ?? 'NULL'} ({iss.source_b_ref.cell_ref ?? '—'})</td>
                    <td className="hub-mono">{iss.abs_diff ?? '—'}{iss.rel_diff_pct !== null ? ` (${iss.rel_diff_pct}%)` : ''}</td>
                    <td className="hub-mono">{iss.policy_recommended_source}</td>
                    <td><span className={`hub-badge ${iss.status}`}>{iss.status}</span></td>
                    <td>
                      <button type="button" className="text-button" onClick={() => void handleInspectIssue(iss.id)}>
                        {t('فحص واتخاذ قرار', 'Inspect & decide')}
                      </button>
                    </td>
                  </tr>
                ))}
              </Table>
            )}

            {selectedIssue && (
              <div className="hub-provenance-box">
                <strong>{t('تفاصيل التعارض وسجل القرارات', 'Conflict Provenance & Decision History')} — {selectedIssue.rule_id}</strong>
                <dl className="hub-provenance-grid">
                  <div><dt>{t('مرجع المصدر أ', 'Source A Cell')}</dt><dd className="hub-mono">{selectedIssue.source_a_ref.sheet_name} ! {selectedIssue.source_a_ref.cell_ref} = {selectedIssue.value_a ?? 'NULL'}</dd></div>
                  <div><dt>{t('مرجع المصدر ب', 'Source B Cell')}</dt><dd className="hub-mono">{selectedIssue.source_b_ref.sheet_name} ! {selectedIssue.source_b_ref.cell_ref} = {selectedIssue.value_b ?? 'NULL'}</dd></div>
                  <div><dt>{t('القيمة المعتمدة', 'Approved Value')}</dt><dd className="hub-mono">{selectedIssue.approved_value ?? '—'} ({selectedIssue.selected_source ?? 'pending'})</dd></div>
                  <div><dt>{t('رقم المراجعة', 'Revision')}</dt><dd>#{selectedIssue.revision_no} · {selectedIssue.status}</dd></div>
                </dl>

                <form className="hub-form-row" onSubmit={e => void handleDecide(e)}>
                  <label className="field">
                    {t('قرار المراجع', 'Reviewer Action')}
                    <select value={decisionAction} onChange={e => setDecisionAction(e.target.value as typeof decisionAction)}>
                      <option value="approve">{t('اعتماد توصية السياسة (الإحصاء الأم)', 'Approve Policy Recommendation')}</option>
                      <option value="select_a">{t('اختيار المصدر أ', 'Select Source A')}</option>
                      <option value="select_b">{t('اختيار المصدر ب', 'Select Source B')}</option>
                      <option value="manual_override">{t('قيمة يدوية مبررة', 'Manual Override')}</option>
                      <option value="clarify">{t('طلب إيضاح من المنشأة', 'Request Clarification')}</option>
                      <option value="escalate">{t('تصعيد للمكتب الفني', 'Escalate')}</option>
                    </select>
                  </label>
                  {decisionAction === 'manual_override' && (
                    <label className="field">
                      {t('القيمة المعتمدة يدوياً', 'Manual Value')}
                      <input dir="ltr" type="number" step="any" min="0" value={manualValue} onChange={e => setManualValue(e.target.value)} required />
                    </label>
                  )}
                  <label className="field" style={{ flex: '2 1 260px' }}>
                    {t('مبرر القرار (إلزامي للتدقيق)', 'Decision Rationale (mandatory)')}
                    <input value={decisionReason} onChange={e => setDecisionReason(e.target.value)} placeholder={t('وثّق سبب اختيار القيمة…', 'Document rationale for audit trail…')} required />
                  </label>
                  <button className="button primary" type="submit" disabled={busy}>{t('تسجيل القرار', 'Record Decision')}</button>
                </form>

                {selectedIssue.decisions && selectedIssue.decisions.length > 0 && (
                  <Table
                    label={t('سجل قرارات المطابقة', 'Decision Audit History')}
                    headers={locale === 'ar'
                      ? ['المراجعة', 'المستخدم', 'الإجراء', 'القيمة', 'السبب']
                      : ['Rev', 'Actor', 'Action', 'Value', 'Reason']}
                  >
                    {selectedIssue.decisions.map(dec => (
                      <tr key={dec.id}>
                        <td>#{dec.revision_no}</td>
                        <td><bdi>{dec.actor_username}</bdi></td>
                        <td className="hub-mono">{dec.action}</td>
                        <td className="hub-mono">{dec.selected_value ?? '—'}</td>
                        <td><bdi>{dec.reason}</bdi></td>
                      </tr>
                    ))}
                  </Table>
                )}
              </div>
            )}
          </div>
        </div>
      )}
    </section>
  )
}
