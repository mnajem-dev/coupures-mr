import { useState, type FormEvent, type ReactNode } from 'react'
import { login, type User } from '../api'
import { useT } from '../i18n'
import { ErrorMessage } from '../ui'

export default function Login({ onLogin, toggles }: { onLogin: (user: User) => void; toggles: ReactNode }) {
  const { t } = useT()
  const [phone, setPhone] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<unknown>(null)
  const [busy, setBusy] = useState(false)

  // Route 2 : les erreurs (validation_error, account_blocked…) arrivent déjà traduites.
  const submit = async (event: FormEvent) => {
    event.preventDefault()
    setBusy(true)
    setError(null)
    try {
      onLogin(await login(phone, password))
    } catch (e) {
      setError(e)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="page-center">
      <form className="card login" onSubmit={submit}>
        <h1 className="text-display">{t.appName}</h1>
        <p className="text-body muted">{t.loginHint}</p>
        <label className="field">
          <span className="text-small">{t.phone}</span>
          <input
            className="text-body"
            type="tel"
            autoComplete="username"
            required
            dir="ltr"
            value={phone}
            onChange={(e) => setPhone(e.target.value)}
          />
        </label>
        <label className="field">
          <span className="text-small">{t.password}</span>
          <input
            className="text-body"
            type="password"
            autoComplete="current-password"
            required
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
        </label>
        {error !== null && <ErrorMessage error={error} />}
        <button type="submit" className="btn btn-primary text-body-strong" disabled={busy}>
          {busy ? t.loading : t.signIn}
        </button>
        {toggles}
      </form>
    </div>
  )
}
