import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { formatCompactMoney, formatCount, formatMoney, formatShortDate } from '../format.js'

function ChartTooltip({ active, payload }) {
  if (!active || !payload?.length) return null
  const point = payload[0].payload
  return (
    <div className="chart-tooltip">
      <div className="muted small">{formatShortDate(point.day)}</div>
      <div className="strong">{formatMoney(point.turnover)}</div>
      <div className="muted small">{formatCount(point.success)} успішних платежів</div>
    </div>
  )
}

// Графік обороту по днях
export default function TurnoverChart({ data, height = 260 }) {
  const rows = data.map((d) => ({ day: d.day, turnover: Number(d.turnover), success: d.success_count }))
  return (
    <ResponsiveContainer width="100%" height={height}>
      <AreaChart data={rows} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
        <defs>
          <linearGradient id="turnoverFill" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#4f46e5" stopOpacity={0.16} />
            <stop offset="100%" stopColor="#4f46e5" stopOpacity={0} />
          </linearGradient>
        </defs>
        <CartesianGrid stroke="#eef0f3" vertical={false} />
        <XAxis
          dataKey="day" tickFormatter={formatShortDate} minTickGap={28}
          tick={{ fontSize: 12, fill: '#6b7280' }} axisLine={false} tickLine={false}
        />
        <YAxis
          tickFormatter={formatCompactMoney} width={72}
          tick={{ fontSize: 12, fill: '#6b7280' }} axisLine={false} tickLine={false}
        />
        <Tooltip content={<ChartTooltip />} cursor={{ stroke: '#c7c9f5' }} />
        <Area type="monotone" dataKey="turnover" stroke="#4f46e5" strokeWidth={2} fill="url(#turnoverFill)" animationDuration={500} />
      </AreaChart>
    </ResponsiveContainer>
  )
}
