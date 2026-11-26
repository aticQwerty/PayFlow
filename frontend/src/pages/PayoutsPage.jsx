import { Plus } from 'lucide-react'
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '../api.js'
import { useAuth } from '../auth.jsx'
import {
  Badge, Drawer, EmptyState, Field, Modal, PageHeader, Pagination, SkeletonRows, Tabs,
} from '../components/ui.jsx'
import {
  PAYOUT_STATUS, formatCount, formatDateTime, formatDeduction, formatMoney, formatPeriod, monthLabel, plural,
} from '../format.js'
import { useApi, useUrlFilters } from '../hooks.js'
import { toISODate } from '../periods.js'
import { useToast } from '../toast.jsx'

const PAGE_SIZE = 25

const TABS = [
  { value: 'all', label: 'Усі' },
  { value: 'created', label: 'Сформовані' },
  { value: 'sent', label: 'Надіслані' },
  { value: 'paid', label: 'Виплачені' },
]

const NEXT_ACTION = {
  created: { status: 'sent', label: 'Надіслати в банк' },
  sent: { status: 'paid', label: 'Підтвердити виплату' },
}

export default function PayoutsPage() {
  const { user } = useAuth()
  const isOperator = user.role === 'operator'
  const [f, update] = useUrlFilters({ tab: 'all', merchant_id: '', page: '1' })
  const [reloadKey, setReloadKey] = useState(0)
  const [selected, setSelected] = useState(null)
  const [generateOpen, setGenerateOpen] = useState(false)

  const page = Number(f.page) || 1
  const { data, error, loading } = useApi('/payouts', {
    status: f.tab === 'all' ? '' : f.tab,
    merchant_id: f.merchant_id,
    page,
    page_size: PAGE_SIZE,
  }, reloadKey)
  const { data: merchants } = useApi(isOperator ? '/merchants/short' : null)

  const reload = () => setReloadKey((k) => k + 1)

  return (
    <div className="page">
      <PageHeader
        title="Виплати"
        description={isOperator
          ? 'Щомісячні перерахування коштів магазинам за мінусом комісії і повернень'
          : 'Перерахування коштів на рахунок вашого магазину'}
        actions={isOperator && (
          <button className="button button-primary" onClick={() => setGenerateOpen(true)}>
            <Plus size={16} /> Сформувати виплати
          </button>
        )}
      />

      <Tabs items={TABS} value={f.tab} onChange={(tab) => update({ tab })} />

      {isOperator && (
        <div className="toolbar">
          <select value={f.merchant_id} onChange={(e) => update({ merchant_id: e.target.value })}>
            <option value="">Усі магазини</option>
            {merchants?.map((m) => <option key={m.merchant_id} value={m.merchant_id}>{m.name}</option>)}
          </select>
        </div>
      )}

      {error && <div className="form-error">{error}</div>}

      <div className="card table-card">
        <table className="table">
          <thead>
            <tr>
              <th>Період</th>
              {isOperator && <th>Магазин</th>}
              <th className="num">Платежів</th>
              <th className="num">Оборот</th>
              <th className="num">Комісія</th>
              <th className="num">Повернення</th>
              <th className="num">До виплати</th>
              <th>Статус</th>
            </tr>
          </thead>
          <tbody className={loading && data ? 'is-loading' : ''}>
            {!data && loading && <SkeletonRows columns={8} />}
            {data?.items.map((p) => (
              <tr key={p.payout_id} className="clickable" onClick={() => setSelected(p.payout_id)}>
                <td className="nowrap strong">{formatPeriod(p.period_from, p.period_to)}</td>
                {isOperator && <td className="truncate">{p.merchant_name}</td>}
                <td className="num">{formatCount(p.payments_count)}</td>
                <td className="num nowrap">{formatMoney(p.gross_amount)}</td>
                <td className="num nowrap muted">{formatDeduction(p.fee_amount)}</td>
                <td className="num nowrap muted">{formatDeduction(p.refund_amount)}</td>
                <td className="num nowrap strong">{formatMoney(p.net_amount)}</td>
                <td><Badge status={p.status} map={PAYOUT_STATUS} /></td>
              </tr>
            ))}
          </tbody>
        </table>
        {data && data.items.length === 0 && <EmptyState title="Виплат не знайдено" />}
      </div>

      {data && data.total > 0 && (
        <Pagination page={page} pageSize={PAGE_SIZE} total={data.total} onChange={(p) => update({ page: String(p) })} />
      )}

      {selected && (
        <PayoutDrawer payoutId={selected} isOperator={isOperator} onClose={() => setSelected(null)} onChanged={reload} />
      )}
      {generateOpen && (
        <GenerateModal merchants={merchants ?? []} onClose={() => setGenerateOpen(false)} onDone={reload} />
      )}
    </div>
  )
}

function PayoutDrawer({ payoutId, isOperator, onClose, onChanged }) {
  const toast = useToast()
  const navigate = useNavigate()
  const [reloadKey, setReloadKey] = useState(0)
  const [sending, setSending] = useState(false)
  const { data: p } = useApi(`/payouts/${payoutId}`, null, reloadKey)
  const loaded = p && p.payout_id === payoutId
  const next = loaded ? NEXT_ACTION[p.status] : null

  async function changeStatus() {
    setSending(true)
    try {
      await api(`/payouts/${payoutId}/status`, { method: 'POST', body: { status: next.status } })
      toast(`Статус виплати: ${PAYOUT_STATUS[next.status].label}`)
      setReloadKey((k) => k + 1)
      onChanged()
    } catch (err) {
      toast(err.message, 'error')
    } finally {
      setSending(false)
    }
  }

  function openPayments() {
    const query = new URLSearchParams({ period: 'custom', from: p.period_from, to: p.period_to })
    if (isOperator) query.set('merchant_id', p.merchant_id)
    navigate(`/payments?${query}`)
  }

  return (
    <Drawer
      title={loaded ? formatPeriod(p.period_from, p.period_to) : 'Завантаження...'}
      subtitle={loaded ? `Виплата #${p.payout_id} · ${p.merchant_name}` : ''}
      onClose={onClose}
      width={440}
    >
      {loaded && (
        <>
          <div className="drawer-summary">
            <div className="drawer-amount">{formatMoney(p.net_amount)}</div>
            <Badge status={p.status} map={PAYOUT_STATUS} />
          </div>

          {isOperator && next && (
            <div className="drawer-actions">
              <button className="button button-small button-primary" disabled={sending} onClick={changeStatus}>
                {next.label}
              </button>
            </div>
          )}

          <section className="drawer-section">
            <h3>Розрахунок</h3>
            <dl className="props">
              <dt>Оборот ({formatCount(p.payments_count)} {plural(p.payments_count, 'платіж', 'платежі', 'платежів')})</dt>
              <dd className="num">{formatMoney(p.gross_amount)}</dd>
              <dt>Комісія PayFlow</dt><dd className="num">{formatDeduction(p.fee_amount)}</dd>
              <dt>Повернення покупцям</dt><dd className="num">{formatDeduction(p.refund_amount)}</dd>
            </dl>
            <div className="props-sum">
              <span>До виплати</span>
              <span className="num">{formatMoney(p.net_amount)}</span>
            </div>
          </section>

          <section className="drawer-section">
            <h3>Деталі</h3>
            <dl className="props">
              <dt>Магазин</dt><dd>{p.merchant_name}</dd>
              <dt>Сформовано</dt><dd>{formatDateTime(p.created_at)}</dd>
            </dl>
            <button className="link-button" onClick={openPayments}>Переглянути платежі за період</button>
          </section>
        </>
      )}
    </Drawer>
  )
}

function lastMonths(count) {
  const now = new Date()
  return Array.from({ length: count }, (_, i) => new Date(now.getFullYear(), now.getMonth() - 1 - i, 1))
}

function GenerateModal({ merchants, onClose, onDone }) {
  const toast = useToast()
  const months = lastMonths(12)
  const [month, setMonth] = useState(toISODate(months[0]))
  const [merchantId, setMerchantId] = useState('')
  const [error, setError] = useState('')
  const [sending, setSending] = useState(false)

  async function submit(event) {
    event.preventDefault()
    setSending(true)
    setError('')
    try {
      const result = await api('/payouts/generate', {
        method: 'POST',
        body: { month, merchant_id: merchantId ? Number(merchantId) : null },
      })
      toast(result.created
        ? `Сформовано виплат: ${result.created}` + (result.skipped ? `, пропущено: ${result.skipped}` : '')
        : 'Нових виплат немає: за цей місяць вони вже сформовані')
      onDone()
      onClose()
    } catch (err) {
      setError(err.message)
      setSending(false)
    }
  }

  return (
    <Modal
      title="Сформувати виплати"
      onClose={onClose}
      footer={(
        <>
          <button className="button" onClick={onClose}>Скасувати</button>
          <button className="button button-primary" form="generate-form" disabled={sending}>Сформувати</button>
        </>
      )}
    >
      <form id="generate-form" className="form" onSubmit={submit}>
        <Field label="Місяць" hint="Доступні тільки місяці, що вже закінчились">
          <select value={month} onChange={(e) => setMonth(e.target.value)}>
            {months.map((m) => <option key={toISODate(m)} value={toISODate(m)}>{monthLabel(m)}</option>)}
          </select>
        </Field>
        <Field label="Магазин">
          <select value={merchantId} onChange={(e) => setMerchantId(e.target.value)}>
            <option value="">Усі активні магазини</option>
            {merchants.map((m) => <option key={m.merchant_id} value={m.merchant_id}>{m.name}</option>)}
          </select>
        </Field>
        <p className="muted small">
          У виплату потраплять оплачені платежі за місяць, які ще не були виплачені.
          Сума до виплати рахується функцією create_payout() у базі даних.
        </p>
        {error && <div className="form-error">{error}</div>}
      </form>
    </Modal>
  )
}
