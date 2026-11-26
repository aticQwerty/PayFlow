import { ArrowRight } from 'lucide-react'
import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useAuth } from '../auth.jsx'
import PaymentDrawer from '../components/PaymentDrawer.jsx'
import TurnoverChart from '../components/TurnoverChart.jsx'
import { Badge, PageHeader, Segmented } from '../components/ui.jsx'
import {
  PAYMENT_STATUS, formatCount, formatDateTime, formatMoney, formatPercent, plural,
} from '../format.js'
import { useApi } from '../hooks.js'

const RANGES = [
  { value: 7, label: '7 днів' },
  { value: 30, label: '30 днів' },
  { value: 90, label: '90 днів' },
]

function change(current, previous) {
  if (!previous) return null
  return ((current - previous) / previous) * 100
}

function Kpi({ label, value, delta, points = false, inverted = false }) {
  // delta: зміна у % (або у відсоткових пунктах, якщо points)
  let tone = 'neutral'
  if (delta !== null && Math.abs(delta) >= 0.05) {
    const good = inverted ? delta < 0 : delta > 0
    tone = good ? 'up' : 'down'
  }
  const sign = delta > 0 ? '+' : delta < 0 ? '-' : ''
  return (
    <div className="card kpi">
      <div className="kpi-label">{label}</div>
      <div className="kpi-value">{value}</div>
      {delta !== null && (
        <div className={`kpi-delta delta-${tone}`}>
          {sign}{formatPercent(Math.abs(delta))}{points ? ' в.п.' : ''}{' '}
          <span className="muted">до попереднього періоду</span>
        </div>
      )}
    </div>
  )
}

export default function DashboardPage() {
  const { user } = useAuth()
  const navigate = useNavigate()
  const isOperator = user.role === 'operator'
  const [days, setDays] = useState(30)
  const [selectedId, setSelectedId] = useState(null)
  const { data, error } = useApi('/dashboard', { days })

  if (error) return <div className="page"><div className="form-error">{error}</div></div>
  if (!data) return <div className="page"><PageHeader title="Огляд" /><div className="muted">Завантаження...</div></div>

  const cur = data.current
  const prev = data.previous
  const declineRate = cur.total_count ? (cur.declined_count / cur.total_count) * 100 : 0
  const prevDeclineRate = prev.total_count ? (prev.declined_count / prev.total_count) * 100 : 0
  const net = Number(cur.turnover) - Number(cur.fee_amount) - Number(cur.refund_amount)
  const prevNet = Number(prev.turnover) - Number(prev.fee_amount) - Number(prev.refund_amount)

  return (
    <div className="page">
      <PageHeader
        title={isOperator ? 'Огляд' : `Вітаємо, ${user.display_name}`}
        description={isOperator ? 'Показники всіх магазинів PayFlow' : 'Показники вашого магазину'}
        actions={<Segmented items={RANGES} value={days} onChange={setDays} />}
      />

      <div className="kpi-grid">
        <Kpi label="Оборот" value={formatMoney(cur.turnover, { decimals: false })}
          delta={change(Number(cur.turnover), Number(prev.turnover))} />
        <Kpi label="Успішні платежі" value={formatCount(cur.success_count)}
          delta={change(cur.success_count, prev.success_count)} />
        <Kpi label="Частка відхилених" value={formatPercent(declineRate)}
          delta={prev.total_count ? declineRate - prevDeclineRate : null} points inverted />
        {isOperator
          ? <Kpi label="Комісія PayFlow" value={formatMoney(cur.fee_amount, { decimals: false })}
              delta={change(Number(cur.fee_amount), Number(prev.fee_amount))} />
          : <Kpi label="До зарахування" value={formatMoney(net, { decimals: false })}
              delta={change(net, prevNet)} />}
      </div>

      <div className="dashboard-grid">
        <div className="card">
          <div className="card-header">
            <h2>Оборот по днях</h2>
            <span className="muted small">Успішні платежі за {days} днів</span>
          </div>
          <TurnoverChart data={data.series} />
        </div>

        <div className="dashboard-side">
          {data.pending_refunds > 0 && (
            <Link to="/refunds?tab=requested" className="card attention">
              <div>
                <div className="attention-title">
                  {formatCount(data.pending_refunds)} {plural(data.pending_refunds, 'повернення', 'повернення', 'повернень')} на розгляді
                </div>
                <div className="muted small">
                  {isOperator ? 'Потрібно підтвердити або відхилити' : 'Очікують перевірки оператором'}
                </div>
              </div>
              <ArrowRight size={18} />
            </Link>
          )}

          {isOperator ? (
            <div className="card">
              <div className="card-header">
                <h2>Топ магазинів</h2>
                <Link to="/merchants" className="link-button small">Усі</Link>
              </div>
              <ol className="rank-list">
                {data.top_merchants.map((m, i) => (
                  <li key={m.merchant_id} onClick={() => navigate(`/payments?merchant_id=${m.merchant_id}`)}>
                    <span className="rank">{i + 1}</span>
                    <span className="truncate">{m.merchant_name}</span>
                    <span className="strong nowrap">{formatMoney(m.turnover, { decimals: false })}</span>
                  </li>
                ))}
              </ol>
            </div>
          ) : (
            <div className="card">
              <div className="card-header"><h2>Повернення за період</h2></div>
              <div className="kpi-value">{formatMoney(cur.refund_amount)}</div>
              <div className="muted small">Комісія PayFlow: {formatMoney(cur.fee_amount)}</div>
            </div>
          )}
        </div>
      </div>

      <div className="card table-card">
        <div className="card-header card-header-padded">
          <h2>Останні платежі</h2>
          <Link to="/payments" className="link-button small">Усі платежі <ArrowRight size={14} /></Link>
        </div>
        <table className="table">
          <tbody>
            {data.recent_payments.map((p) => (
              <tr key={p.payment_id} className="clickable" onClick={() => setSelectedId(p.payment_id)}>
                <td className="num strong nowrap">{formatMoney(p.amount)}</td>
                <td><Badge status={p.status} map={PAYMENT_STATUS} /></td>
                <td className="mono nowrap">{p.order_ref}</td>
                {isOperator && <td className="truncate">{p.merchant_name}</td>}
                <td className="truncate">{p.customer_email}</td>
                <td className="muted nowrap">{formatDateTime(p.created_at)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {selectedId && <PaymentDrawer paymentId={selectedId} onClose={() => setSelectedId(null)} />}
    </div>
  )
}
