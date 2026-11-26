import { useEffect, useState } from 'react'
import { api } from '../api.js'
import { Field, PageHeader } from '../components/ui.jsx'
import { calcFee, formatDate, formatMoney, tariffFormula } from '../format.js'
import { useApi } from '../hooks.js'
import { useToast } from '../toast.jsx'

export default function ProfilePage() {
  const toast = useToast()
  const { data: m, error } = useApi('/merchants/me')
  const [form, setForm] = useState(null)
  const [sending, setSending] = useState(false)

  useEffect(() => {
    if (m) {
      setForm({
        website: m.website ?? '',
        contact_name: m.contact_name ?? '',
        phone: m.phone ?? '',
        email: m.email ?? '',
      })
    }
  }, [m])

  const set = (name) => (e) => setForm({ ...form, [name]: e.target.value })

  async function submit(event) {
    event.preventDefault()
    setSending(true)
    try {
      await api('/merchants/me', { method: 'PATCH', body: form })
      toast('Контакти збережено')
    } catch (err) {
      toast(err.message, 'error')
    } finally {
      setSending(false)
    }
  }

  if (error) return <div className="page"><div className="form-error">{error}</div></div>
  if (!m || !form) return <div className="page"><PageHeader title="Профіль магазину" /></div>

  return (
    <div className="page page-narrow">
      <PageHeader title="Профіль магазину" description={m.name} />

      <div className="profile-grid">
        <div className="card">
          <div className="card-header"><h2>Реквізити</h2></div>
          <dl className="props">
            <dt>Назва</dt><dd>{m.name}</dd>
            <dt>ЄДРПОУ</dt><dd className="mono">{m.tax_code}</dd>
            <dt>IBAN для виплат</dt><dd className="mono">{m.iban ?? '-'}</dd>
            <dt>Підключено до PayFlow</dt><dd>{formatDate(m.created_at)}</dd>
          </dl>
          <p className="muted small">Щоб змінити реквізити, зверніться до оператора PayFlow.</p>
        </div>

        <div className="card">
          <div className="card-header"><h2>Тариф "{m.tariff.name}"</h2></div>
          <div className="tariff-formula">{tariffFormula(m.tariff)}</div>
          <p className="muted small">
            Наприклад, з платежу {formatMoney(1000, { decimals: false })} комісія становить {formatMoney(calcFee(1000, m.tariff))}.
          </p>
        </div>
      </div>

      <form className="card form" onSubmit={submit}>
        <div className="card-header"><h2>Контакти</h2></div>
        <Field label="Сайт магазину"><input value={form.website} onChange={set('website')} /></Field>
        <Field label="Контактна особа"><input value={form.contact_name} onChange={set('contact_name')} /></Field>
        <div className="form-row">
          <Field label="Телефон"><input value={form.phone} onChange={set('phone')} /></Field>
          <Field label="Email для повідомлень"><input type="email" value={form.email} onChange={set('email')} /></Field>
        </div>
        <div className="form-buttons">
          <button className="button button-primary" disabled={sending}>Зберегти</button>
        </div>
      </form>
    </div>
  )
}
