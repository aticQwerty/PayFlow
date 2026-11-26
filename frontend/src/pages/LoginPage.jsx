import { ArrowLeftRight } from 'lucide-react'
import { useState } from 'react'
import { Navigate, useNavigate } from 'react-router-dom'
import { useAuth } from '../auth.jsx'
import { Field } from '../components/ui.jsx'

export default function LoginPage() {
  const { user, login } = useAuth()
  const navigate = useNavigate()
  const [loginValue, setLoginValue] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [sending, setSending] = useState(false)

  if (user) return <Navigate to="/" replace />

  async function handleSubmit(event) {
    event.preventDefault()
    setError('')
    setSending(true)
    try {
      await login(loginValue.trim(), password)
      navigate('/')
    } catch (err) {
      setError(err.message)
    } finally {
      setSending(false)
    }
  }

  return (
    <div className="login-page">
      <form className="login-card" onSubmit={handleSubmit}>
        <div className="brand brand-login">
          <div className="brand-logo"><ArrowLeftRight size={16} /></div>
          <div className="brand-name">PayFlow</div>
        </div>

        <div>
          <h1>Вхід</h1>
          <p className="muted">Кабінет оператора або інтернет-магазину</p>
        </div>

        <Field label="Логін">
          <input value={loginValue} onChange={(e) => setLoginValue(e.target.value)} autoComplete="username" autoFocus required />
        </Field>
        <Field label="Пароль">
          <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="current-password" required />
        </Field>

        {error && <div className="form-error">{error}</div>}

        <button className="button button-primary button-wide" disabled={sending}>
          {sending ? 'Вхід...' : 'Увійти'}
        </button>
      </form>
    </div>
  )
}
