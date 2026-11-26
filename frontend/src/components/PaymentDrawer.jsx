import { useState } from 'react'
import { api } from '../api.js'
import { useAuth } from '../auth.jsx'
import {
  PAYMENT_ACTIONS, PAYMENT_STATUS, REFUND_REASONS, REFUND_STATUS, formatDateTime, formatDeduction, formatMoney,
} from '../format.js'
import { useApi } from '../hooks.js'
import { useToast } from '../toast.jsx'
import { Badge, CardMethod, Drawer, Field } from './ui.jsx'

export default function PaymentDrawer({ paymentId, onClose, onChanged }) {
  const { user } = useAuth()
  const toast = useToast()
  const [reloadKey, setReloadKey] = useState(0)
  const { data: payment, error } = useApi(`/payments/${paymentId}`, null, reloadKey)
  const [mode, setMode] = useState(null) // null | {type: 'status', action} | {type: 'refund'}

  const isOperator = user.role === 'operator'
  const loaded = payment && payment.payment_id === paymentId

  function afterChange(message) {
    toast(message)
    setMode(null)
    setReloadKey((k) => k + 1)
    onChanged?.()
  }

  async function processRefund(refundId, approve) {
    try {
      await api(`/refunds/${refundId}/process`, { method: 'POST', body: { approve } })
      afterChange(approve ? 'Повернення виконано' : 'Повернення відхилено')
    } catch (err) {
      toast(err.message, 'error')
    }
  }

  const actions = isOperator && loaded ? PAYMENT_ACTIONS[payment.status] ?? [] : []
  const canRefund = loaded && Number(payment.refundable_amount) > 0
  const net = loaded ? Number(payment.amount) - Number(payment.fee) - Number(payment.refunded_amount) : 0

  return (
    <Drawer
      title={loaded ? payment.order_ref : 'Завантаження...'}
      subtitle={loaded ? `Платіж #${payment.payment_id} · ${payment.merchant_name}` : `Платіж #${paymentId}`}
      onClose={onClose}
    >
      {error && <div className="form-error">{error}</div>}
      {loaded && (
        <>
          <div className="drawer-summary">
            <div className="drawer-amount">{formatMoney(payment.amount)}</div>
            <Badge status={payment.status} map={PAYMENT_STATUS} />
          </div>

          {(actions.length > 0 || canRefund) && !mode && (
            <div className="drawer-actions">
              {actions.map((action) => (
                <button
                  key={action.to}
                  className={`button button-small ${action.danger ? 'button-danger' : ''}`}
                  onClick={() => setMode({ type: 'status', action })}
                >
                  {action.label}
                </button>
              ))}
              {canRefund && (
                <button className="button button-small" onClick={() => setMode({ type: 'refund' })}>
                  Повернути кошти
                </button>
              )}
            </div>
          )}

          {mode?.type === 'status' && (
            <StatusForm payment={payment} action={mode.action} onCancel={() => setMode(null)} onDone={afterChange} />
          )}
          {mode?.type === 'refund' && (
            <RefundForm payment={payment} isOperator={isOperator} onCancel={() => setMode(null)} onDone={afterChange} />
          )}

          <section className="drawer-section">
            <h3>Розрахунок</h3>
            <dl className="props">
              <dt>Сума платежу</dt><dd className="num">{formatMoney(payment.amount)}</dd>
              <dt>Комісія PayFlow</dt><dd className="num">{formatDeduction(payment.fee)}</dd>
              <dt>Повернено покупцю</dt><dd className="num">{formatDeduction(payment.refunded_amount)}</dd>
            </dl>
            <div className="props-sum">
              <span>До зарахування магазину</span>
              <span className="num">{formatMoney(net)}</span>
            </div>
          </section>

          <section className="drawer-section">
            <h3>Деталі</h3>
            <dl className="props">
              <dt>Покупець</dt><dd>{payment.customer_name || '-'}</dd>
              <dt>Email</dt><dd>{payment.customer_email}</dd>
              <dt>Картка</dt><dd><CardMethod mask={payment.card_mask} system={payment.payment_system} /></dd>
              <dt>Створено</dt><dd>{formatDateTime(payment.created_at)}</dd>
              <dt>Призначення</dt><dd>{payment.description || '-'}</dd>
            </dl>
          </section>

          {payment.refunds.length > 0 && (
            <section className="drawer-section">
              <h3>Повернення</h3>
              <ul className="refund-list">
                {payment.refunds.map((r) => (
                  <li key={r.refund_id}>
                    <div className="refund-row">
                      <b>{formatMoney(r.amount)}</b>
                      <Badge status={r.status} map={REFUND_STATUS} />
                    </div>
                    <div className="muted small">{r.reason} · {formatDateTime(r.created_at)}</div>
                    {isOperator && r.status === 'requested' && (
                      <div className="refund-buttons">
                        <button className="button button-small button-primary" onClick={() => processRefund(r.refund_id, true)}>
                          Підтвердити
                        </button>
                        <button className="button button-small" onClick={() => processRefund(r.refund_id, false)}>
                          Відхилити
                        </button>
                      </div>
                    )}
                  </li>
                ))}
              </ul>
            </section>
          )}

          <section className="drawer-section">
            <h3>Історія</h3>
            <ol className="timeline">
              {[...payment.history].reverse().map((h, index) => (
                <li key={index} className={`timeline-item tone-${PAYMENT_STATUS[h.new_status]?.tone}`}>
                  <div>
                    {h.old_status
                      ? <>Статус змінено на <b>{PAYMENT_STATUS[h.new_status]?.label}</b></>
                      : <>Платіж створено</>}
                  </div>
                  <div className="muted small">
                    {formatDateTime(h.changed_at)} · {h.changed_by_login ?? 'система'}
                  </div>
                  {h.comment && <div className="timeline-comment">{h.comment}</div>}
                </li>
              ))}
            </ol>
          </section>
        </>
      )}
    </Drawer>
  )
}

function StatusForm({ payment, action, onCancel, onDone }) {
  const [comment, setComment] = useState('')
  const [error, setError] = useState('')
  const [sending, setSending] = useState(false)

  async function submit(event) {
    event.preventDefault()
    setSending(true)
    setError('')
    try {
      await api(`/payments/${payment.payment_id}/status`, {
        method: 'POST',
        body: { status: action.to, comment: comment.trim() || null },
      })
      onDone(`Статус змінено: ${PAYMENT_STATUS[action.to].label}`)
    } catch (err) {
      setError(err.message)
      setSending(false)
    }
  }

  return (
    <form className="inline-form" onSubmit={submit}>
      <div className="inline-form-title">{action.label}</div>
      <Field label="Коментар" hint="Збережеться в історії платежу">
        <input value={comment} maxLength={255} onChange={(e) => setComment(e.target.value)} autoFocus />
      </Field>
      {error && <div className="form-error">{error}</div>}
      <div className="form-buttons">
        <button type="button" className="button button-small" onClick={onCancel}>Скасувати</button>
        <button className={`button button-small ${action.danger ? 'button-danger-solid' : 'button-primary'}`} disabled={sending}>
          Підтвердити
        </button>
      </div>
    </form>
  )
}

function RefundForm({ payment, isOperator, onCancel, onDone }) {
  const [amount, setAmount] = useState(payment.refundable_amount)
  const [reason, setReason] = useState(REFUND_REASONS[0])
  const [otherReason, setOtherReason] = useState('')
  const [error, setError] = useState('')
  const [sending, setSending] = useState(false)

  async function submit(event) {
    event.preventDefault()
    setSending(true)
    setError('')
    try {
      await api(`/payments/${payment.payment_id}/refunds`, {
        method: 'POST',
        body: { amount, reason: reason === 'other' ? otherReason.trim() : reason },
      })
      onDone('Запит на повернення створено')
    } catch (err) {
      setError(err.message)
      setSending(false)
    }
  }

  return (
    <form className="inline-form" onSubmit={submit}>
      <div className="inline-form-title">Повернення коштів покупцю</div>
      <Field label="Сума, ₴" hint={`Можна повернути до ${formatMoney(payment.refundable_amount)}`}>
        <input
          type="number" step="0.01" min="0.01" max={payment.refundable_amount}
          value={amount} onChange={(e) => setAmount(e.target.value)} required
        />
      </Field>
      <Field label="Причина">
        <select value={reason} onChange={(e) => setReason(e.target.value)}>
          {REFUND_REASONS.map((r) => <option key={r}>{r}</option>)}
          <option value="other">Інша причина...</option>
        </select>
      </Field>
      {reason === 'other' && (
        <input placeholder="Опишіть причину" value={otherReason} minLength={3} maxLength={255}
          onChange={(e) => setOtherReason(e.target.value)} required />
      )}
      {!isOperator && (
        <p className="muted small">Кошти повернуться покупцю після перевірки запиту оператором PayFlow.</p>
      )}
      {error && <div className="form-error">{error}</div>}
      <div className="form-buttons">
        <button type="button" className="button button-small" onClick={onCancel}>Скасувати</button>
        <button className="button button-small button-primary" disabled={sending}>Створити запит</button>
      </div>
    </form>
  )
}
