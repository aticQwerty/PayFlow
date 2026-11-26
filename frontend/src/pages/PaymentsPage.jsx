import { Search } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useAuth } from '../auth.jsx'
import PaymentDrawer from '../components/PaymentDrawer.jsx'
import PeriodFilter from '../components/PeriodFilter.jsx'
import {
  Badge, CardMethod, EmptyState, PageHeader, Pagination, Popover, SkeletonRows, SortHeader, Tabs,
} from '../components/ui.jsx'
import { PAYMENT_STATUS, formatDateTime, formatMoney } from '../format.js'
import { useApi, useDebounced, useUrlFilters } from '../hooks.js'
import { periodRange } from '../periods.js'

const PAGE_SIZE = 25

// вкладки об'єднують кілька статусів, як у платіжних кабінетах
const TABS = [
  { value: 'all', label: 'Усі', statuses: [] },
  { value: 'paid', label: 'Оплачені', statuses: ['paid'] },
  { value: 'pending', label: 'В обробці', statuses: ['created', 'processing'] },
  { value: 'declined', label: 'Відхилені', statuses: ['declined'] },
  { value: 'refunds', label: 'З поверненням', statuses: ['partially_refunded', 'refunded'] },
]

const DEFAULTS = {
  tab: 'all', search: '', merchant_id: '', period: 'all', from: '', to: '',
  amount_min: '', amount_max: '', sort: '-created_at', page: '1',
}

export default function PaymentsPage() {
  const { user } = useAuth()
  const isOperator = user.role === 'operator'
  const [f, update] = useUrlFilters(DEFAULTS)
  const [selectedId, setSelectedId] = useState(null)
  const [reloadKey, setReloadKey] = useState(0)

  // пошук: поле змінюється одразу, а запит іде після паузи у введенні
  const [searchInput, setSearchInput] = useState(f.search)
  const debouncedSearch = useDebounced(searchInput)
  useEffect(() => {
    if (debouncedSearch !== f.search) update({ search: debouncedSearch })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [debouncedSearch])

  const tab = TABS.find((t) => t.value === f.tab) ?? TABS[0]
  const range = periodRange(f.period, f.from, f.to)
  const page = Number(f.page) || 1

  const { data, error, loading } = useApi('/payments', {
    status: tab.statuses,
    search: f.search,
    merchant_id: f.merchant_id,
    ...range,
    amount_min: f.amount_min,
    amount_max: f.amount_max,
    sort: f.sort,
    page,
    page_size: PAGE_SIZE,
  }, reloadKey)
  const { data: merchants } = useApi(isOperator ? '/merchants/short' : null)

  const counts = data?.status_counts ?? {}
  const tabItems = TABS.map((t) => ({
    ...t,
    count: (t.statuses.length ? t.statuses : Object.keys(counts)).reduce((sum, s) => sum + (counts[s] ?? 0), 0),
  }))

  const hasFilters = f.search || f.merchant_id || f.period !== 'all' || f.amount_min || f.amount_max

  return (
    <div className="page">
      <PageHeader
        title="Платежі"
        description={isOperator ? 'Платежі всіх підключених магазинів' : 'Платежі покупців вашого магазину'}
      />

      <Tabs items={data ? tabItems : TABS} value={tab.value} onChange={(value) => update({ tab: value })} />

      <div className="toolbar">
        <label className="search">
          <Search size={16} />
          <input
            placeholder="Номер замовлення або email"
            value={searchInput}
            onChange={(e) => setSearchInput(e.target.value)}
          />
        </label>

        <PeriodFilter
          period={f.period} from={f.from} to={f.to}
          onChange={({ period, from, to }) => update({ period, from, to })}
        />

        {isOperator && (
          <select value={f.merchant_id} onChange={(e) => update({ merchant_id: e.target.value })}>
            <option value="">Усі магазини</option>
            {merchants?.map((m) => <option key={m.merchant_id} value={m.merchant_id}>{m.name}</option>)}
          </select>
        )}

        <AmountFilter min={f.amount_min} max={f.amount_max} onApply={(min, max) => update({ amount_min: min, amount_max: max })} />

        {hasFilters && (
          <button
            className="link-button"
            onClick={() => {
              setSearchInput('')
              update({ search: '', merchant_id: '', period: 'all', from: '', to: '', amount_min: '', amount_max: '' })
            }}
          >
            Скинути фільтри
          </button>
        )}
      </div>

      {error && <div className="form-error">{error}</div>}

      <div className="card table-card">
        <table className="table">
          <thead>
            <tr>
              <SortHeader label="Сума" field="amount" sort={f.sort} onSort={(sort) => update({ sort })} className="num" />
              <th>Статус</th>
              <th>Замовлення</th>
              {isOperator ? <th>Магазин</th> : <th className="num">Комісія</th>}
              <th>Покупець</th>
              <th>Картка</th>
              <SortHeader label="Дата" field="created_at" sort={f.sort} onSort={(sort) => update({ sort })} />
            </tr>
          </thead>
          <tbody className={loading && data ? 'is-loading' : ''}>
            {!data && loading && <SkeletonRows columns={7} />}
            {data?.items.map((p) => (
              <tr
                key={p.payment_id}
                tabIndex={0}
                className={`clickable ${selectedId === p.payment_id ? 'is-selected' : ''}`}
                onClick={() => setSelectedId(p.payment_id)}
                onKeyDown={(e) => e.key === 'Enter' && setSelectedId(p.payment_id)}
              >
                <td className="num strong nowrap">{formatMoney(p.amount)}</td>
                <td><Badge status={p.status} map={PAYMENT_STATUS} /></td>
                <td className="mono nowrap">{p.order_ref}</td>
                {isOperator
                  ? <td className="truncate">{p.merchant_name}</td>
                  : <td className="num muted nowrap">{formatMoney(p.fee)}</td>}
                <td className="truncate">{p.customer_email}</td>
                <td className="nowrap"><CardMethod mask={p.card_mask} system={p.payment_system} /></td>
                <td className="muted nowrap">{formatDateTime(p.created_at)}</td>
              </tr>
            ))}
          </tbody>
        </table>
        {data && data.items.length === 0 && (
          <EmptyState title="Платежів не знайдено" text="Спробуйте змінити або скинути фільтри" />
        )}
      </div>

      {data && data.total > 0 && (
        <Pagination page={page} pageSize={PAGE_SIZE} total={data.total} onChange={(p) => update({ page: String(p) })} />
      )}

      {selectedId && (
        <PaymentDrawer
          paymentId={selectedId}
          onClose={() => setSelectedId(null)}
          onChanged={() => setReloadKey((k) => k + 1)}
        />
      )}
    </div>
  )
}

function AmountFilter({ min, max, onApply }) {
  const [from, setFrom] = useState(min)
  const [to, setTo] = useState(max)
  const active = min || max
  const label = active ? `Сума: ${min || '0'} - ${max || '...'} ₴` : 'Сума'

  return (
    <Popover label={label} active={active}>
      {(close) => (
        <form
          className="popover-form"
          onSubmit={(e) => {
            e.preventDefault()
            onApply(from, to)
            close()
          }}
        >
          <div className="popover-title">Сума платежу, ₴</div>
          <div className="range-inputs">
            <input type="number" min="0" placeholder="від" value={from} onChange={(e) => setFrom(e.target.value)} />
            <span className="muted">-</span>
            <input type="number" min="0" placeholder="до" value={to} onChange={(e) => setTo(e.target.value)} />
          </div>
          <div className="form-buttons">
            <button type="button" className="button button-small" onClick={() => { setFrom(''); setTo(''); onApply('', ''); close() }}>
              Очистити
            </button>
            <button className="button button-small button-primary">Застосувати</button>
          </div>
        </form>
      )}
    </Popover>
  )
}
