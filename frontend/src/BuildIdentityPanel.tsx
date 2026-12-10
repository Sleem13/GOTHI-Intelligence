import { useEffect, useState } from 'react'
import {
  evaluateCompatibility,
  fetchBackendVersion,
  FRONTEND_BUILD_INFO,
} from './buildInfo'
import type { BackendBuildIdentity } from './buildInfo'
import { useLocale } from './i18n'

export function BuildIdentityPanel() {
  const { locale, t } = useLocale()
  const [backend, setBackend] = useState<BackendBuildIdentity | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    const controller = new AbortController()
    fetchBackendVersion(controller.signal).then(res => {
      if (!controller.signal.aborted) {
        setBackend(res)
        setLoading(false)
      }
    })
    return () => controller.abort()
  }, [])

  const compat = evaluateCompatibility(FRONTEND_BUILD_INFO, backend)
  const badgeClass =
    compat.state === 'compatible' ? 'ok' : compat.state === 'mismatch' ? 'danger' : 'warn'
  const badgeLabel =
    compat.state === 'compatible'
      ? t('متوافق', 'Compatible')
      : compat.state === 'mismatch'
        ? t('عدم تطابق الإصدار', 'Version Mismatch')
        : t('غير متحقق', 'Unverified')

  const fmtVal = (val: string | undefined) =>
    !val || val === 'unavailable' ? t('غير متاح', 'Unavailable') : val

  return (
    <section className="inst-panel" aria-label={t('هوية البناء والتشغيل', 'Build & Runtime Identity')}>
      <div className="inst-panel-head">
        <div>
          <span className="inst-eyebrow">{t('التحقق من الإصدار النشط', 'Active Build Verification')}</span>
          <h3>{t('هوية البناء والتوافق بين الواجهة والخادم', 'Application Build Identity & Compatibility')}</h3>
        </div>
        <span className={`inst-pill ${badgeClass}`}>
          {loading ? t('جارٍ التحقق…', 'Checking…') : badgeLabel}
        </span>
      </div>

      <p className="muted">{locale === 'en' ? compat.reasonEn : compat.reasonAr}</p>

      <dl className="cc-prov-metrics">
        <div>
          <dt>{t('إصدار التطبيق', 'Application Version')}</dt>
          <dd><bdi>{backend?.app_version ?? FRONTEND_BUILD_INFO.appVersion}</bdi></dd>
        </div>
        <div>
          <dt>{t('فرع Git النشط', 'Active Git Branch')}</dt>
          <dd><bdi>{fmtVal(backend?.git_branch ?? FRONTEND_BUILD_INFO.gitBranch)}</bdi></dd>
        </div>
        <div>
          <dt>{t('معرّف التثبيت (Commit SHA)', 'Git Commit SHA')}</dt>
          <dd title={backend?.git_commit ?? FRONTEND_BUILD_INFO.gitCommit}>
            <bdi>{fmtVal(backend?.git_commit_short ?? FRONTEND_BUILD_INFO.gitCommitShort)}</bdi>
          </dd>
        </div>
        <div>
          <dt>{t('توقيت البناء', 'Build Timestamp')}</dt>
          <dd><bdi>{fmtVal(FRONTEND_BUILD_INFO.buildTimestamp)}</bdi></dd>
        </div>
        <div>
          <dt>{t('معرّف بناء الواجهة', 'Frontend Build ID')}</dt>
          <dd><bdi>{fmtVal(FRONTEND_BUILD_INFO.frontendBuildId)}</bdi></dd>
        </div>
        <div>
          <dt>{t('معرّف تشغيل الخادم', 'Backend Runtime ID')}</dt>
          <dd><bdi>{fmtVal(backend?.backend_runtime_id)}</bdi></dd>
        </div>
      </dl>
    </section>
  )
}
