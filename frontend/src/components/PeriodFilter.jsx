import { PERIODS } from '../periods.js'

// Вибір періоду: готові варіанти або свої дати
export default function PeriodFilter({ period, from, to, onChange, allowAll = true }) {
  const options = allowAll ? PERIODS : PERIODS.filter((p) => p.value !== 'all')
  return (
    <div className="period-filter">
      <select value={period} onChange={(e) => onChange({ period: e.target.value, from: '', to: '' })}>
        {options.map((p) => <option key={p.value} value={p.value}>{p.label}</option>)}
      </select>
      {period === 'custom' && (
        <>
          <input type="date" value={from} max={to || undefined} onChange={(e) => onChange({ period, from: e.target.value, to })} />
          <span className="muted">-</span>
          <input type="date" value={to} min={from || undefined} onChange={(e) => onChange({ period, from, to: e.target.value })} />
        </>
      )}
    </div>
  )
}
