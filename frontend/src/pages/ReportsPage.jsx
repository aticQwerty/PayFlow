import { Download } from 'lucide-react'
import { useAuth } from '../auth.jsx'
import PeriodFilter from '../components/PeriodFilter.jsx'
import TurnoverChart from '../components/TurnoverChart.jsx'
import { EmptyState, PageHeader, Tabs } from '../components/ui.jsx'
import { formatCount, formatMoney, formatPercent } from '../format.js'
import { useApi, useUrlFilters } from '../hooks.js'
import { periodRange } from '../periods.js'

const OPERATOR_TABS = [
  { value: 'merchants', label: 'Оборот по магазинах' },
  { value: 'days', label: 'Оборот по днях' },
  { value: 'reasons', label: 'Причини повернень' },
]
const MERCHANT_TABS = OPERATOR_TABS.slice(1)

// CSV для Excel: роздільник ";" і BOM, щоб кирилиця відкрилась правильно
function downloadCsv(filename, header, rows) {
  const escape = (value) => `"${String(value).replace(/"/g, '""')}"`
  const lines = [header, ...rows].map((row) => row.map(escape).join(';'))
  const blob = new Blob(['﻿' + lines.join('\r\n')], { type: 'text/csv;charset=utf-8' })
  const link = document.createElement('a')
  link.href = URL.createObjectURL(blob)
  link.download = filename
  link.click()
  URL.revokeObjectURL(link.href)
}

const csvNumber = (value) => String(value).replace('.', ',')

export default function ReportsPage() {
  const { user } = useAuth()
  const isOperator = user.role === 'operator'
  const tabs = isOperator ? OPERATOR_TABS : MERCHANT_TABS
  const [f, update] = useUrlFilters({ tab: tabs[0].value, period: 'prev_month', from: '', to: '' })

  const range = periodRange(f.period, f.from, f.to)
  const ready = Boolean(range.date_from && range.date_to)
  const isReasons = f.tab === 'reasons'

  const { data, error, loading } = useApi(
    ready ? (isReasons ? '/reports/refund-reasons' : '/reports/turnover') : null,
    isReasons ? range : { ...range, group: f.tab === 'merchants' ? 'merchant' : 'day' },
  )
  const rows = ready ? data ?? [] : []

  function exportCsv() {
    const name = `payflow_${f.tab}_${range.date_from}_${range.date_to}.csv`
    if (isReasons) {
      downloadCsv(name, ['Причина', 'Кількість', 'Сума'],
        rows.map((r) => [r.reason, r.refund_count, csvNumber(r.refund_amount)]))
    } else {
      downloadCsv(name,
        [f.tab === 'merchants' ? 'Магазин' : 'День', 'Платежів', 'Успішних', 'Відхилено', 'Оборот', 'Комісія', 'Повернення', 'До зарахування'],
        rows.map((r) => [r.label, r.total_count, r.success_count, r.declined_count,
          csvNumber(r.turnover), csvNumber(r.fee_amount), csvNumber(r.refund_amount), csvNumber(r.net_amount)]))
    }
  }

  return (
    <div className="page">
      <PageHeader
        title="Звіти"
        description="Підсумки за обраний період з можливістю вивантаження в Excel"
        actions={(
          <button className="button" onClick={exportCsv} disabled={!rows.length}>
            <Download size={16} /> Експорт CSV
          </button>
        )}
      />

      <Tabs items={tabs} value={f.tab} onChange={(tab) => update({ tab })} />

      <div className="toolbar">
        <PeriodFilter
          period={f.period} from={f.from} to={f.to} allowAll={false}
          onChange={({ period, from, to }) => update({ period, from, to })}
        />
      </div>

      {error && <div className="form-error">{error}</div>}
      {!ready && <div className="muted">Оберіть дати початку і кінця періоду</div>}

      {ready && !isReasons && <TurnoverReport rows={rows} byDay={f.tab === 'days'} loading={loading} />}
      {ready && isReasons && <ReasonsReport rows={rows} loading={loading} />}
    </div>
  )
}

function sum(rows, field) {
  return rows.reduce((total, row) => total + Number(row[field]), 0)
}

function TurnoverReport({ rows, byDay, loading }) {
  const totals = {
    total: sum(rows, 'total_count'),
    success: sum(rows, 'success_count'),
    declined: sum(rows, 'declined_count'),
    turnover: sum(rows, 'turnover'),
    fee: sum(rows, 'fee_amount'),
    refund: sum(rows, 'refund_amount'),
    net: sum(rows, 'net_amount'),
  }

  return (
    <>
      <div className="kpi-grid">
        <div className="card kpi"><div className="kpi-label">Оборот</div><div className="kpi-value">{formatMoney(totals.turnover, { decimals: false })}</div></div>
        <div className="card kpi"><div className="kpi-label">Успішних платежів</div><div className="kpi-value">{formatCount(totals.success)}</div></div>
        <div className="card kpi"><div className="kpi-label">Комісія PayFlow</div><div className="kpi-value">{formatMoney(totals.fee, { decimals: false })}</div></div>
        <div className="card kpi"><div className="kpi-label">До зарахування магазинам</div><div className="kpi-value">{formatMoney(totals.net, { decimals: false })}</div></div>
      </div>

      {byDay && rows.length > 0 && (
        <div className="card">
          <TurnoverChart data={rows.map((r) => ({ day: r.key, turnover: r.turnover, success_count: r.success_count }))} height={220} />
        </div>
      )}

      <div className={`card table-card ${loading ? 'is-loading' : ''}`}>
        <table className="table">
          <thead>
            <tr>
              <th>{byDay ? 'День' : 'Магазин'}</th>
              <th className="num">Платежів</th>
              <th className="num">Відхилено</th>
              <th className="num">Оборот</th>
              <th className="num">Комісія</th>
              <th className="num">Повернення</th>
              <th className="num">До зарахування</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.key}>
                <td className={byDay ? 'nowrap' : 'strong'}>{r.label}</td>
                <td className="num">{formatCount(r.total_count)}</td>
                <td className="num muted">{r.total_count ? formatPercent((r.declined_count / r.total_count) * 100) : '-'}</td>
                <td className="num nowrap">{formatMoney(r.turnover)}</td>
                <td className="num nowrap muted">{formatMoney(r.fee_amount)}</td>
                <td className="num nowrap muted">{formatMoney(r.refund_amount)}</td>
                <td className="num nowrap strong">{formatMoney(r.net_amount)}</td>
              </tr>
            ))}
          </tbody>
          {rows.length > 0 && (
            <tfoot>
              <tr>
                <td>Разом</td>
                <td className="num">{formatCount(totals.total)}</td>
                <td className="num">{totals.total ? formatPercent((totals.declined / totals.total) * 100) : '-'}</td>
                <td className="num nowrap">{formatMoney(totals.turnover)}</td>
                <td className="num nowrap">{formatMoney(totals.fee)}</td>
                <td className="num nowrap">{formatMoney(totals.refund)}</td>
                <td className="num nowrap">{formatMoney(totals.net)}</td>
              </tr>
            </tfoot>
          )}
        </table>
        {!loading && rows.length === 0 && <EmptyState title="За цей період платежів немає" />}
      </div>
    </>
  )
}

function ReasonsReport({ rows, loading }) {
  const totalAmount = sum(rows, 'refund_amount')
  return (
    <div className={`card table-card ${loading ? 'is-loading' : ''}`}>
      <table className="table">
        <thead>
          <tr>
            <th>Причина повернення</th>
            <th className="num">Кількість</th>
            <th className="num">Сума</th>
            <th>Частка від суми</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => {
            const share = totalAmount ? (Number(r.refund_amount) / totalAmount) * 100 : 0
            return (
              <tr key={r.reason}>
                <td className="strong">{r.reason}</td>
                <td className="num">{formatCount(r.refund_count)}</td>
                <td className="num nowrap">{formatMoney(r.refund_amount)}</td>
                <td>
                  <div className="share">
                    <div className="share-bar"><div style={{ width: `${share}%` }} /></div>
                    <span className="muted small">{formatPercent(share)}</span>
                  </div>
                </td>
              </tr>
            )
          })}
        </tbody>
      </table>
      {!loading && rows.length === 0 && <EmptyState title="За цей період повернень немає" />}
    </div>
  )
}
