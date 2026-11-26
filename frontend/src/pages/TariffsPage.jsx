import { useState } from 'react'
import { api } from '../api.js'
import { Badge, Field, Modal, PageHeader } from '../components/ui.jsx'
import { calcFee, formatCount, formatMoney, plural, tariffFormula } from '../format.js'
import { useApi } from '../hooks.js'
import { useToast } from '../toast.jsx'

const ACTIVE = {
  true: { label: 'Діє', tone: 'green' },
  false: { label: 'Архівний', tone: 'gray' },
}

const EXAMPLES = [100, 1000, 10000]

export default function TariffsPage() {
  const [reloadKey, setReloadKey] = useState(0)
  const { data, error } = useApi('/tariffs', null, reloadKey)
  const [editing, setEditing] = useState(null)

  return (
    <div className="page">
      <PageHeader title="Тарифи" description="Комісія PayFlow з кожного успішного платежу" />
      {error && <div className="form-error">{error}</div>}

      <div className="tariff-grid">
        {data?.map((t) => (
          <div key={t.tariff_id} className="card tariff-card">
            <div className="tariff-head">
              <h2>{t.name}</h2>
              <Badge status={String(t.is_active)} map={ACTIVE} />
            </div>
            <div className="tariff-formula">{tariffFormula(t)}</div>
            <div className="muted small">{formatCount(t.merchants_count)} {plural(t.merchants_count, 'магазин', 'магазини', 'магазинів')} на тарифі</div>

            <table className="mini-table">
              <tbody>
                {EXAMPLES.map((amount) => (
                  <tr key={amount}>
                    <td className="muted">Платіж {formatMoney(amount, { decimals: false })}</td>
                    <td className="num">комісія {formatMoney(calcFee(amount, t))}</td>
                  </tr>
                ))}
              </tbody>
            </table>

            <button className="button button-small" onClick={() => setEditing(t)}>Змінити умови</button>
          </div>
        ))}
      </div>

      {editing && (
        <TariffModal tariff={editing} onClose={() => setEditing(null)} onSaved={() => setReloadKey((k) => k + 1)} />
      )}
    </div>
  )
}

function TariffModal({ tariff, onClose, onSaved }) {
  const toast = useToast()
  const [form, setForm] = useState({
    percent_fee: tariff.percent_fee,
    fixed_fee: tariff.fixed_fee,
    min_fee: tariff.min_fee,
    is_active: tariff.is_active,
  })
  const [error, setError] = useState('')
  const [sending, setSending] = useState(false)
  const set = (name) => (e) => setForm({ ...form, [name]: e.target.type === 'checkbox' ? e.target.checked : e.target.value })

  async function submit(event) {
    event.preventDefault()
    setSending(true)
    setError('')
    try {
      await api(`/tariffs/${tariff.tariff_id}`, { method: 'PATCH', body: form })
      toast(`Тариф "${tariff.name}" оновлено`)
      onSaved()
      onClose()
    } catch (err) {
      setError(err.message)
      setSending(false)
    }
  }

  return (
    <Modal
      title={`Тариф "${tariff.name}"`}
      onClose={onClose}
      footer={(
        <>
          <button className="button" onClick={onClose}>Скасувати</button>
          <button className="button button-primary" form="tariff-form" disabled={sending}>Зберегти</button>
        </>
      )}
    >
      <form id="tariff-form" className="form" onSubmit={submit}>
        <div className="form-row form-row-3">
          <Field label="Відсоток, %">
            <input type="number" step="0.01" min="0" max="99.99" value={form.percent_fee} onChange={set('percent_fee')} required />
          </Field>
          <Field label="Фіксована, ₴">
            <input type="number" step="0.01" min="0" value={form.fixed_fee} onChange={set('fixed_fee')} required />
          </Field>
          <Field label="Мінімум, ₴">
            <input type="number" step="0.01" min="0" value={form.min_fee} onChange={set('min_fee')} required />
          </Field>
        </div>
        <label className="checkbox">
          <input type="checkbox" checked={form.is_active} onChange={set('is_active')} />
          Тариф діє для нових підключень
        </label>
        <p className="muted small">
          Нові умови застосуються тільки до нових платежів. Комісія вже проведених платежів
          збережена в самому платежі і не перераховується.
        </p>
        {error && <div className="form-error">{error}</div>}
      </form>
    </Modal>
  )
}
