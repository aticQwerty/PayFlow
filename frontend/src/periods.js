// Готові періоди для фільтрів і звітів

export const PERIODS = [
  { value: 'all', label: 'Весь час' },
  { value: 'today', label: 'Сьогодні' },
  { value: '7d', label: 'Останні 7 днів' },
  { value: '30d', label: 'Останні 30 днів' },
  { value: 'month', label: 'Цей місяць' },
  { value: 'prev_month', label: 'Минулий місяць' },
  { value: 'custom', label: 'Свій період' },
]

// дата у форматі YYYY-MM-DD за місцевим часом (toISOString дав би дату в UTC)
export function toISODate(date) {
  const y = date.getFullYear()
  const m = String(date.getMonth() + 1).padStart(2, '0')
  const d = String(date.getDate()).padStart(2, '0')
  return `${y}-${m}-${d}`
}

export function periodRange(period, customFrom = '', customTo = '') {
  const today = new Date()
  const daysAgo = (n) => {
    const d = new Date(today)
    d.setDate(today.getDate() - n)
    return d
  }

  switch (period) {
    case 'today':
      return { date_from: toISODate(today), date_to: toISODate(today) }
    case '7d':
      return { date_from: toISODate(daysAgo(6)), date_to: toISODate(today) }
    case '30d':
      return { date_from: toISODate(daysAgo(29)), date_to: toISODate(today) }
    case 'month':
      return { date_from: toISODate(new Date(today.getFullYear(), today.getMonth(), 1)), date_to: toISODate(today) }
    case 'prev_month':
      return {
        date_from: toISODate(new Date(today.getFullYear(), today.getMonth() - 1, 1)),
        date_to: toISODate(new Date(today.getFullYear(), today.getMonth(), 0)),
      }
    case 'custom':
      return { date_from: customFrom, date_to: customTo }
    default:
      return { date_from: '', date_to: '' }
  }
}
