import { useEffect, useState } from 'react'
import type { FormEvent, ReactNode } from 'react'
import { ApiError, explainError, setCsrf } from './api'
import { getSession, login, logout } from './governanceApi'
import type { Session } from './governanceApi'
import { Failure, Icon, Status } from './ui'

export function SessionGate({ children }: { children: (session: Session, signOut: () => Promise<void>) => ReactNode }) {
  const [session, setSession] = useState<Session | null | undefined>()
  const [error, setError] = useState<string>()
  const [visible, setVisible] = useState(false)
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    const pending = new AbortController()
    const clear = () => { setCsrf(); setSession(null) }
    window.addEventListener('gothi:session-expired', clear)
    void getSession(pending.signal).then(
      current => { if (!pending.signal.aborted) { setCsrf(current.csrf); setSession(current) } },
      failure => {
        if (pending.signal.aborted) return
        if (!(failure instanceof ApiError && failure.status === 401)) setError(explainError(failure))
        clear()
      },
    )
    return () => { pending.abort(); window.removeEventListener('gothi:session-expired', clear) }
  }, [])

  async function signIn(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const data = new FormData(event.currentTarget)
    setBusy(true)
    setError(undefined)
    try {
      const current = await login(String(data.get('username')), String(data.get('password')))
      setCsrf(current.csrf)
      setSession(current)
      setVisible(false)
    } catch (failure) {
      setError(explainError(failure))
    } finally {
      setBusy(false)
    }
  }

  async function signOut() {
    await logout()
    setCsrf()
    setSession(null)
  }

  if (session === undefined) return <Status>جارٍ التحقق من الجلسة…</Status>
  if (session) return children(session, signOut)
  return <main className="login-shell">
    <div className="login-frame"><section className="access-card">
      <span className="login-lock"><Icon name="quality"/></span>
      <h1>تسجيل الدخول</h1>
      <p className="muted">أدخل بيانات حسابك للوصول إلى مساحة العمل.</p>
      <form className="form-stack" onSubmit={signIn}>
        <label className="field">اسم المستخدم<input name="username" dir="ltr" required autoComplete="username" maxLength={40}/></label>
        <div className="password-field"><label className="field">كلمة المرور<input name="password" dir="ltr" required type={visible ? 'text' : 'password'}
          autoComplete="current-password" maxLength={128}/></label>
          <button className="visibility" type="button" aria-label={visible ? 'إخفاء كلمة المرور' : 'إظهار كلمة المرور'}
            aria-pressed={visible} onClick={() => setVisible(value => !value)}>{visible ? 'إخفاء' : 'إظهار'}</button></div>
        {error && <Failure>{error}</Failure>}
        <button className="button primary" disabled={busy}>{busy ? 'جارٍ تسجيل الدخول…' : 'دخول'}</button>
      </form>
    </section><section className="login-brand">
      <div className="login-emblem" aria-hidden="true"><i/><i/><i/></div><div className="signature"><img className="gothi-emblem" src="/gothi-emblem.png" alt="شعار الهيئة العامة للمستشفيات والمعاهد التعليمية" width="48" height="48"/><bdi>GOTHI Intelligence</bdi></div>
      <div><h2>المنظومة الذكية للتحليل المؤسسي ودعم اتخاذ القرار</h2>
        <p lang="en" dir="ltr">Governed Institutional Intelligence Platform</p></div>
      <p className="login-foot" lang="en" dir="ltr">Institutional Analytics • Governed Copilot • Evidence-Based Decision Support</p>
    </section></div>
  </main>
}
