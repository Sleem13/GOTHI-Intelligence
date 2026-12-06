import type { Run } from './api'
import { dateTime, Dates, Icon, n, pct, valueText } from './ui'

export function Dashboard({ run, openQuality }: { run: Run; openQuality: () => void }) {
  const { metrics, quality, scope } = run
  const period = metrics.period
  const latest = metrics.latest_day
  return <>
    <section className="scope-bar" aria-label="نطاق التحليل">
      <div><Icon name="calendar"/><div><span>الفترة المحددة</span><Dates scope={scope}/></div></div>
      <div><Icon name="overview"/><div><span>الوحدات المتوقعة</span><div className="unit-list">
        {scope.expected_units.map(unit => <bdi key={unit}>{unit}</bdi>)}
      </div></div></div>
    </section>

    <section className="metrics" aria-label="المؤشرات">
      <article className="metric panel">
        <span className="icon-box"><Icon name="activity"/></span>
        <h2>الإشغال المرجّح</h2>
        <p className="metric-value">{pct(period.occupancy_pct)}</p>
        <p>{valueText(period.occupied_bed_days)} من {valueText(period.bed_days)} يوم سرير</p>
      </article>
      <article className="metric panel">
        <span className="icon-box"><Icon name="check"/></span>
        <h2>اكتمال البيانات</h2>
        <p className="metric-value">{pct(metrics.completeness_pct)}</p>
        <p>{n(metrics.valid_unit_days)} من {n(metrics.expected_unit_days)} يوم وحدة متوقع</p>
      </article>
      <article className="metric panel">
        <span className="icon-box gold"><Icon name="warning"/></span>
        <h2>أيام الأسرة المتاحة</h2><p className="metric-value">{valueText(period.bed_days)}</p>
      </article>
      <article className="metric panel"><span className="icon-box"><Icon name="calendar"/></span>
        <h2>أيام الأسرة المشغولة</h2><p className="metric-value">{valueText(period.occupied_bed_days)}</p>
      </article>
    </section>

    <div className="dashboard-grid">
      <section className="panel detail-panel">
        <div className="panel-heading"><h2>ملخص الفترة</h2><Icon name="activity"/></div>
        <dl className="summary">
          <div><dt>السعة التراكمية (أيام سرير)</dt><dd>{valueText(period.bed_days)}</dd></div>
          <div><dt>الإشغال التراكمي (أيام سرير)</dt><dd>{valueText(period.occupied_bed_days)}</dd></div>
          <div><dt>نسبة الإشغال المرجّح</dt><dd>{pct(period.occupancy_pct)}</dd></div>
        </dl>
        <p className="muted">{n(quality.quarantined_rows)} سجل معزول · {n(quality.issue_count)} مشكلة تحقق. تُحسب المؤشرات من السجلات الصالحة ضمن النطاق المحدد.</p>
      </section>
      <section className="panel detail-panel">
        <div className="panel-heading"><h2>آخر يوم في النطاق</h2><bdi className="small">{scope.end}</bdi></div>
        <dl className="summary">
          <div><dt>الأسرة المشغولة من السعة المبلّغة</dt><dd>{valueText(latest.occupied)} من {valueText(latest.beds)}</dd></div>
          <div><dt>نسبة الإشغال</dt><dd>{pct(latest.occupancy_pct)}</dd></div>
          <div><dt>الوحدات التي أبلغت</dt><dd>{n(latest.reporting_units)} من {n(scope.expected_units.length)}</dd></div>
        </dl>
        <button className="text-button" onClick={openQuality}>عرض جودة البيانات <Icon name="left"/></button>
      </section>
    </div>

    <section className="run-meta" aria-label="تفاصيل التشغيل">
      <p><Icon name="flask"/> مسودة تتطلب مراجعة بشرية</p>
      <dl>
        <div><dt>معرّف التشغيل</dt><dd><bdi>{run.id}</bdi></dd></div>
        <div><dt>وقت الإنشاء</dt><dd>{dateTime(run.created_at)} بتوقيت القاهرة</dd></div>
        <div><dt>إصدار المخطط</dt><dd><bdi>{run.schema_version}</bdi></dd></div>
        <div><dt>المصدر</dt><dd><bdi>{run.source.generator_version ?? run.source.kind.toUpperCase()}</bdi></dd></div>
        {run.source.sha256 && <div className="digest"><dt>بصمة المصدر</dt><dd><bdi>{run.source.sha256}</bdi></dd></div>}
      </dl>
    </section>
  </>
}
