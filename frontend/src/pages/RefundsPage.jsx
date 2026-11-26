import { Search } from 'lucide-react'
import { useEffect, useState } from 'react'
import { api } from '../api.js'
import { useAuth } from '../auth.jsx'
import PaymentDrawer from '../components/PaymentDrawer.jsx'
import { Badge, EmptyState, PageHeader, Pagination, SkeletonRows, Tabs } from '../components/ui.jsx'
import { REFUND_STATUS, formatDateTime, formatMoney } from '../format.js'
import { useApi, useDebounced, useUrlFilters } from '../hooks.js'
import { useToast } from '../toast.jsx'

const PAGE_SIZE = 25

const TABS = [
  { value: 'requested', label: 'На розгляді' },
  { value: 'completed', label: 'Виконані' },
  { value: 'rejected', label: 'Відхилені' },
  { value: 'all', label: 'Усі' },
]

const DEFAULTS = { tab: 'requested', search: '', merchant_id: '', page: '1' }

export default function RefundsPage() {
  const { user } = useAuth()
  const toast = useToast()
  const isOperator = user.role === 'operator'
  const [f, update] = useUrlFilters(DEFAULTS)
  const [reloadKey, setReloadKey] = useState(0)
  const [paymentId, setPaymentId] = useState(null)
  const [busyId, setBusyId] = useState(null)

  const [searchInput, setSearchInput] = useState(f.search)
  const debouncedSearch = useDebounced(searchInput)
  useEffect(() => {
    if (debouncedSearch !== f.search) update({ search: debouncedSearch })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [debouncedSearch])

  const page = Number(f.page) || 1
  const { data, error, loading } = useApi('/refunds', {
    status: f.tab === 'all' ? '' : f.tab,
    search: f.search,
    merchant_id: f.merchant_id,
    page,
    page_size: PAGE_SIZE,
  }, reloadKey)
  const { data: merchants } = useApi(isOperator ? '/merchants/short' : null)

  const counts = data?.status_counts ?? {}
  const tabItems = TABS.map((t) => ({
    ...t,
    count: t.value === 'all' ? Object.values(counts).reduce((a, b) => a + b, 0) : counts[t.value] ?? 0,
  }))

  async function process(event, refundId, approve) {
    event.stopPropagation()
    setBusyId(refundId)
    try {
      await api(`/refunds/${refundId}/process`, { method: 'POST', body: { approve } })
      toast(approve ? 'Повернення виконано' : 'Повернення відхилено')
      setReloadKey((k) => k + 1)
    } catch (err) {
      toast(err.message, 'error')
    } finally {
      setBusyId(null)
    }
  }

  const showActions = isOperator && f.tab === 'requested'

  return (
    <div className="page">
      <PageHeader
        title="Повернення"
        description={isOperator
          ? 'Запити магазинів на повернення коштів покупцям'
          : 'Ваші запити на повернення коштів. Створити запит можна в картці платежу'}
      />

      <Tabs items={data ? tabItems : TABS} value={f.tab} onChange={(tab) => update({ tab })} />

      <div className="toolbar">
        <label className="search">
          <Search size={16} />
          <input placeholder="Номер замовлення або email" value={searchInput} onChange={(e) => setSearchInput(e.target.value)} />
        </label>
        {isOperator && (
          <select value={f.merchant_id} onChange={(e) => update({ merchant_id: e.target.value })}>
            <option value="">Усі магазини</option>
            {merchants?.map((m) => <option key={m.merchant_id} value={m.merchant_id}>{m.name}</option>)}
          </select>
        )}
      </div>

      {error && <div className="form-error">{error}</div>}

      <div className="card table-card">
        <table className="table">
          <thead>
            <tr>
              <th className="num">Сума</th>
              <th>Статус</th>
              <th>Замовлення</th>
              <th>Причина</th>
              <th>Створено</th>
              {showActions && <th className="actions-col" />}
            </tr>
          </thead>
          <tbody className={loading && data ? 'is-loading' : ''}>
            {!data && loading && <SkeletonRows columns={6} />}
            {data?.items.map((r) => (
              <tr key={r.refund_id} className="clickable" onClick={() => setPaymentId(r.payment_id)}>
                <td className="num nowrap">
                  <div className="strong">{formatMoney(r.amount)}</div>
                  <div className="muted small">з {formatMoney(r.payment_amount)}</div>
                </td>
                <td><Badge status={r.status} map={REFUND_STATUS} /></td>
                <td>
                  <div className="mono">{r.order_ref}</div>
                  <div className="muted small truncate">{isOperator ? r.merchant_name : r.customer_email}</div>
                </td>
                <td className="truncate">{r.reason}</td>
                <td className="muted nowrap">{formatDateTime(r.created_at)}</td>
                {showActions && (
                  <td className="actions-col">
                    <div className="row-actions">
                      <button className="button button-small" disabled={busyId === r.refund_id}
                        onClick={(e) => process(e, r.refund_id, false)}>Відхилити</button>
                      <button className="button button-small button-primary" disabled={busyId === r.refund_id}
                        onClick={(e) => process(e, r.refund_id, true)}>Підтвердити</button>
                    </div>
                  </td>
                )}
              </tr>
            ))}
          </tbody>
        </table>
        {data && data.items.length === 0 && (
          <EmptyState
            title={f.tab === 'requested' ? 'Немає запитів на розгляді' : 'Повернень не знайдено'}
            text={f.tab === 'requested' ? 'Усі запити оброблено' : null}
          />
        )}
      </div>

      {data && data.total > 0 && (
        <Pagination page={page} pageSize={PAGE_SIZE} total={data.total} onChange={(p) => update({ page: String(p) })} />
      )}

      {paymentId && (
        <PaymentDrawer paymentId={paymentId} onClose={() => setPaymentId(null)} onChanged={() => setReloadKey((k) => k + 1)} />
      )}
    </div>
  )
}
