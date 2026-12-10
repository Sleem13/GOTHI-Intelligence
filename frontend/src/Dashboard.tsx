import type { Run } from './api'
import { useLocale } from './i18n'
import { Dates, Icon } from './ui'

export function Dashboard({ run, openQuality }: { run: Run; openQuality: () => void }) {
  const { t, num, pct, val, dt } = useLocale()
  const { metrics, quality, scope } = run
  const period = metrics.period
  const latest = metrics.latest_day
  return <>
    <section className="scope-bar" aria-label={t('نطاق التحليل', 'Analysis scope')}>
      <div><Icon name="calendar"/><div><span>{t('الفترة المحددة', 'Selected period')}</span><Dates scope={scope}/></div></div>
      <div><Icon name="overview"/><div><span>{t('الوحدات المتوقعة', 'Expected units')}</span><div className="unit-list">
        {scope.expected_units.map(unit => <bdi key={unit}>{unit}</bdi>)}
      </div></div></div>
    </section>

    <section className="metrics" aria-label={t('المؤشرات', 'Indicators')}>
      <article className="metric panel">
        <span className="icon-box"><Icon name="activity"/></span>
        <h2>{t('الإشغال المرجّح', 'Weighted Occupancy')}</h2>
        <p className="metric-value">{pct(period.occupancy_pct)}</p>
        <p>{val(period.occupied_bed_days)} {t('من', 'of')} {val(period.bed_days)} {t('يوم سرير', 'bed-days')}</p>
      </article>
      <article className="metric panel">
        <span className="icon-box"><Icon name="check"/></span>
        <h2>{t('اكتمال البيانات', 'Data Completeness')}</h2>
        <p className="metric-value">{pct(metrics.completeness_pct)}</p>
        <p>{num(metrics.valid_unit_days)} {t('من', 'of')} {num(metrics.expected_unit_days)} {t('يوم وحدة متوقع', 'expected unit-days')}</p>
      </article>
      <article className="metric panel">
        <span className="icon-box gold"><Icon name="warning"/></span>
        <h2>{t('أيام الأسرة المتاحة', 'Available Bed-Days')}</h2><p className="metric-value">{val(period.bed_days)}</p>
      </article>
      <article className="metric panel"><span className="icon-box"><Icon name="calendar"/></span>
        <h2>{t('أيام الأسرة المشغولة', 'Occupied Bed-Days')}</h2><p className="metric-value">{val(period.occupied_bed_days)}</p>
      </article>
    </section>

    <div className="dashboard-grid">
      <section className="panel detail-panel">
        <div className="panel-heading"><h2>{t('ملخص الفترة', 'Period Summary')}</h2><Icon name="activity"/></div>
        <dl className="summary">
          <div><dt>{t('السعة التراكمية (أيام سرير)', 'Cumulative capacity (bed-days)')}</dt><dd>{val(period.bed_days)}</dd></div>
          <div><dt>{t('الإشغال التراكمي (أيام سرير)', 'Cumulative occupancy (bed-days)')}</dt><dd>{val(period.occupied_bed_days)}</dd></div>
          <div><dt>{t('نسبة الإشغال المرجّح', 'Weighted occupancy rate')}</dt><dd>{pct(period.occupancy_pct)}</dd></div>
        </dl>
        <p className="muted">
          {t(
            `${num(quality.quarantined_rows)} سجل معزول · ${num(quality.issue_count)} مشكلة تحقق. تُحسب المؤشرات من السجلات الصالحة ضمن النطاق المحدد.`,
            `${num(quality.quarantined_rows)} quarantined rows · ${num(quality.issue_count)} validation issues. Metrics are computed strictly from valid rows within scope.`,
          )}
        </p>
      </section>
      <section className="panel detail-panel">
        <div className="panel-heading"><h2>{t('آخر يوم في النطاق', 'Latest Day in Scope')}</h2><bdi className="small">{scope.end}</bdi></div>
        <dl className="summary">
          <div><dt>{t('الأسرة المشغولة من السعة المبلّغة', 'Occupied of reported beds')}</dt><dd>{val(latest.occupied)} {t('من', 'of')} {val(latest.beds)}</dd></div>
          <div><dt>{t('نسبة الإشغال', 'Occupancy rate')}</dt><dd>{pct(latest.occupancy_pct)}</dd></div>
          <div><dt>{t('الوحدات التي أبلغت', 'Reporting units')}</dt><dd>{num(latest.reporting_units)} {t('من', 'of')} {num(scope.expected_units.length)}</dd></div>
        </dl>
        <button className="text-button" onClick={openQuality}>{t('عرض جودة البيانات', 'View data quality')} <Icon name="left"/></button>
      </section>
    </div>

    <section className="run-meta" aria-label={t('تفاصيل التشغيل', 'Run details')}>
      <p><Icon name="flask"/> {t('مسودة تتطلب مراجعة بشرية', 'Draft requiring human review')}</p>
      <dl>
        <div><dt>{t('معرّف التشغيل', 'Run ID')}</dt><dd><bdi>{run.id}</bdi></dd></div>
        <div><dt>{t('وقت الإنشاء', 'Created at')}</dt><dd>{dt(run.created_at)} {t('بتوقيت القاهرة', '(Cairo time)')}</dd></div>
        <div><dt>{t('إصدار المخطط', 'Schema version')}</dt><dd><bdi>{run.schema_version}</bdi></dd></div>
        <div><dt>{t('المصدر', 'Source')}</dt><dd><bdi>{run.source.generator_version ?? run.source.kind.toUpperCase()}</bdi></dd></div>
        {run.source.sha256 && <div className="digest"><dt>{t('بصمة المصدر', 'Source SHA-256')}</dt><dd><bdi>{run.source.sha256}</bdi></dd></div>}
      </dl>
    </section>
  </>
}
