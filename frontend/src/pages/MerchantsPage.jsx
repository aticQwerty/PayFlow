import { Search } from 'lucide-react'
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '../api.js'
import { Badge, Drawer, EmptyState, Field, PageHeader, SkeletonRows, Tabs } from '../components/ui.jsx'
import { formatCount, formatDate, formatMoney, formatPercent, tariffFormula } from '../format.js'
import { useApi } from '../hooks.js'
import { useToast } from '../toast.jsx'

const ACTIVE_STATUS = {
  true: { label: 'Активний', tone: 'green' },
  false: { label: 'Відключено', tone: 'gray' },
}

export default function MerchantsPage() {
  const [reloadKey, setReloadKey] = useState(0)
  const { data, error, loading } = useApi('/merchants', null, reloadKey)
  const [search, setSearch] = useState('')
  const [tab, setTab] = useState('all')
  const [selected, setSelected] = useState(null)

  // магазинів небагато, тому пошук і фільтр робимо на клієнті без запитів
  const query = search.trim().toLowerCase()
  const items = (data ?? []).filter((m) =>
    (tab === 'all' || String(m.is_active) === tab)
    && (!query || m.name.toLowerCase().includes(query) || (m.website ?? '').toLowerCase().includes(query)))

  const activeCount = (data ?? []).filter((m) => m.is_active).length
  const tabs = [
    { value: 'all', label: 'Усі', count: data?.length },
    { value: 'true', label: 'Активні', count: data ? activeCount : undefined },
    { value: 'false', label: 'Відключені', count: data ? data.length - activeCount : undefined },
  ]

  return (
    <div className="page">
      <PageHeader title="Магазини" description="Інтернет-магазини, підключені до PayFlow, і їхні показники за весь час" />

      <Tabs items={tabs} value={tab} onChange={setTab} />

      <div className="toolbar">
        <label className="search">
          <Search size={16} />
          <input placeholder="Назва або сайт магазину" value={search} onChange={(e) => setSearch(e.target.value)} />
        </label>
      </div>

      {error && <div className="form-error">{error}</div>}

      <div className="card table-card">
        <table className="table">
          <thead>
            <tr>
              <th>Магазин</th>
              <th>Тариф</th>
              <th className="num">Платежів</th>
              <th className="num">Оборот</th>
              <th className="num">Відхилено</th>
              <th className="num">Повернення</th>
              <th>Статус</th>
            </tr>
          </thead>
          <tbody>
            {loading && !data && <SkeletonRows columns={7} />}
            {items.map((m) => (
              <tr key={m.merchant_id} className="clickable" onClick={() => setSelected(m.merchant_id)}>
                <td>
                  <div className="strong">{m.name}</div>
                  <div className="muted small">{m.website?.replace('https://', '')}</div>
                </td>
                <td>{m.tariff_name}</td>
                <td className="num">{formatCount(m.total_count)}</td>
                <td className="num nowrap strong">{formatMoney(m.turnover, { decimals: false })}</td>
                <td className="num">{m.decline_rate !== null ? formatPercent(m.decline_rate) : '-'}</td>
                <td className="num nowrap muted">{formatMoney(m.refund_amount, { decimals: false })}</td>
                <td><Badge status={String(m.is_active)} map={ACTIVE_STATUS} /></td>
              </tr>
            ))}
          </tbody>
        </table>
        {data && items.length === 0 && <EmptyState title="Магазинів не знайдено" />}
      </div>

      {selected && (
        <MerchantDrawer merchantId={selected} onClose={() => setSelected(null)} onChanged={() => setReloadKey((k) => k + 1)} />
      )}
    </div>
  )
}

function MerchantDrawer({ merchantId, onClose, onChanged }) {
  const toast = useToast()
  const navigate = useNavigate()
  const { data: m } = useApi(`/merchants/${merchantId}`)
  const { data: tariffs } = useApi('/tariffs')
  const loaded = m && m.merchant_id === merchantId

  return (
    <Drawer title={loaded ? m.name : 'Завантаження...'} subtitle={loaded ? `ЄДРПОУ ${m.tax_code}` : ''} onClose={onClose}>
      {loaded && tariffs && (
        <MerchantForm
          key={m.merchant_id}
          merchant={m}
          tariffs={tariffs}
          onSaved={() => {
            toast('Дані магазину збережено')
            onChanged()
          }}
          onError={(message) => toast(message, 'error')}
          onOpenPayments={() => navigate(`/payments?merchant_id=${m.merchant_id}`)}
        />
      )}
    </Drawer>
  )
}

function MerchantForm({ merchant, tariffs, onSaved, onError, onOpenPayments }) {
  const [form, setForm] = useState({
    tariff_id: merchant.tariff.tariff_id,
    is_active: merchant.is_active,
    website: merchant.website ?? '',
    contact_name: merchant.contact_name ?? '',
    phone: merchant.phone ?? '',
    email: merchant.email ?? '',
  })
  const [sending, setSending] = useState(false)
  const set = (name) => (e) => setForm({ ...form, [name]: e.target.type === 'checkbox' ? e.target.checked : e.target.value })
  const tariff = tariffs.find((t) => t.tariff_id === Number(form.tariff_id))

  async function submit(event) {
    event.preventDefault()
    setSending(true)
    try {
      await api(`/merchants/${merchant.merchant_id}`, {
        method: 'PATCH',
        body: { ...form, tariff_id: Number(form.tariff_id) },
      })
      onSaved()
    } catch (err) {
      onError(err.message)
    } finally {
      setSending(false)
    }
  }

  return (
    <form className="form" onSubmit={submit}>
      <section className="drawer-section">
        <h3>Реквізити</h3>
        <dl className="props">
          <dt>IBAN</dt><dd className="mono">{merchant.iban ?? '-'}</dd>
          <dt>Підключено</dt><dd>{formatDate(merchant.created_at)}</dd>
        </dl>
        <button type="button" className="link-button" onClick={onOpenPayments}>Платежі магазину</button>
      </section>

      <section className="drawer-section">
        <h3>Умови обслуговування</h3>
        <Field label="Тариф" hint={tariff ? tariffFormula(tariff) : ''}>
          <select value={form.tariff_id} onChange={set('tariff_id')}>
            {tariffs.map((t) => <option key={t.tariff_id} value={t.tariff_id}>{t.name}</option>)}
          </select>
        </Field>
        <label className="checkbox">
          <input type="checkbox" checked={form.is_active} onChange={set('is_active')} />
          Магазин активний і може приймати платежі
        </label>
      </section>

      <section className="drawer-section">
        <h3>Контакти</h3>
        <div className="form">
          <Field label="Сайт"><input value={form.website} onChange={set('website')} /></Field>
          <Field label="Контактна особа"><input value={form.contact_name} onChange={set('contact_name')} /></Field>
          <div className="form-row">
            <Field label="Телефон"><input value={form.phone} onChange={set('phone')} /></Field>
            <Field label="Email"><input type="email" value={form.email} onChange={set('email')} /></Field>
          </div>
        </div>
      </section>

      <div className="form-buttons">
        <button className="button button-primary" disabled={sending}>Зберегти зміни</button>
      </div>
    </form>
  )
}
