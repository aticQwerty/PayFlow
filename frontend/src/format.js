// Форматування чисел і дат, назви статусів

export const PAYMENT_STATUS = {
  created: { label: 'Створено', tone: 'gray' },
  processing: { label: 'В обробці', tone: 'blue' },
  paid: { label: 'Оплачено', tone: 'green' },
  declined: { label: 'Відхилено', tone: 'red' },
  partially_refunded: { label: 'Частково повернено', tone: 'amber' },
  refunded: { label: 'Повернено', tone: 'purple' },
}

export const REFUND_STATUS = {
  requested: { label: 'На розгляді', tone: 'amber' },
  completed: { label: 'Виконано', tone: 'green' },
  rejected: { label: 'Відхилено', tone: 'red' },
}

export const PAYOUT_STATUS = {
  created: { label: 'Сформовано', tone: 'gray' },
  sent: { label: 'Надіслано в банк', tone: 'blue' },
  paid: { label: 'Виплачено', tone: 'green' },
}

// Ручні дії оператора з платежем. Ті самі правила перевіряє база
// (функція is_valid_transition), тут вони лише для показу потрібних кнопок
export const PAYMENT_ACTIONS = {
  created: [
    { to: 'processing', label: 'Передати в обробку' },
    { to: 'declined', label: 'Відхилити', danger: true },
  ],
  processing: [
    { to: 'paid', label: 'Підтвердити оплату' },
    { to: 'declined', label: 'Відхилити', danger: true },
  ],
  declined: [{ to: 'processing', label: 'Повторити обробку' }],
}

export const REFUND_REASONS = [
  'Товар повернуто покупцем',
  'Скасування замовлення',
  'Товару немає в наявності',
  'Пошкоджено при доставці',
  'Помилкова оплата',
]

const MONTHS = ['Січень', 'Лютий', 'Березень', 'Квітень', 'Травень', 'Червень',
  'Липень', 'Серпень', 'Вересень', 'Жовтень', 'Листопад', 'Грудень']

const money2 = new Intl.NumberFormat('uk-UA', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
const money0 = new Intl.NumberFormat('uk-UA', { maximumFractionDigits: 0 })
const compact = new Intl.NumberFormat('uk-UA', { notation: 'compact', maximumFractionDigits: 1 })
const count = new Intl.NumberFormat('uk-UA')
const time = new Intl.DateTimeFormat('uk-UA', { hour: '2-digit', minute: '2-digit' })
const dayMonth = new Intl.DateTimeFormat('uk-UA', { day: 'numeric', month: 'short' })
const fullDate = new Intl.DateTimeFormat('uk-UA', { day: '2-digit', month: '2-digit', year: 'numeric' })

export function formatMoney(value, { decimals = true } = {}) {
  const number = Number(value ?? 0)
  return `${(decimals ? money2 : money0).format(number)} ₴`
}

// Сума, яку віднімають: "-92,92 ₴", а нуль без мінуса
export function formatDeduction(value) {
  return Number(value) === 0 ? formatMoney(0) : `-${formatMoney(value)}`
}

// Українська множина: 1 магазин, 2 магазини, 5 магазинів
export function plural(n, one, few, many) {
  const mod10 = n % 10
  const mod100 = n % 100
  if (mod10 === 1 && mod100 !== 11) return one
  if (mod10 >= 2 && mod10 <= 4 && (mod100 < 10 || mod100 >= 20)) return few
  return many
}

export function formatCompactMoney(value) {
  return `${compact.format(Number(value ?? 0))} ₴`
}

export function formatCount(value) {
  return count.format(value ?? 0)
}

export function formatPercent(value, digits = 1) {
  return `${Number(value ?? 0).toFixed(digits).replace('.', ',')}%`
}

function sameDay(a, b) {
  return a.getFullYear() === b.getFullYear() && a.getMonth() === b.getMonth() && a.getDate() === b.getDate()
}

// "Сьогодні, 17:57", "Вчора, 10:20", "14 лист., 09:15" або з роком для минулих років
export function formatDateTime(value) {
  if (!value) return ''
  const date = new Date(value)
  const now = new Date()
  const yesterday = new Date(now)
  yesterday.setDate(now.getDate() - 1)

  if (sameDay(date, now)) return `Сьогодні, ${time.format(date)}`
  if (sameDay(date, yesterday)) return `Вчора, ${time.format(date)}`
  if (date.getFullYear() === now.getFullYear()) return `${dayMonth.format(date)}, ${time.format(date)}`
  return `${fullDate.format(date)}, ${time.format(date)}`
}

export function formatDate(value) {
  return value ? fullDate.format(new Date(value)) : ''
}

export function formatShortDate(value) {
  return value ? dayMonth.format(new Date(value)) : ''
}

// Період виплати: "Жовтень 2026", якщо це рівно один календарний місяць
export function formatPeriod(from, to) {
  const start = new Date(from)
  const end = new Date(to)
  const monthEnd = new Date(start.getFullYear(), start.getMonth() + 1, 0)
  if (start.getDate() === 1 && sameDay(end, monthEnd)) {
    return `${MONTHS[start.getMonth()]} ${start.getFullYear()}`
  }
  return `${formatDate(from)} - ${formatDate(to)}`
}

export function monthLabel(date) {
  return `${MONTHS[date.getMonth()]} ${date.getFullYear()}`
}

export function cardLabel(mask, system) {
  const brand = system === 'Mastercard' ? 'MC' : 'VISA'
  return { brand, last4: mask.slice(-4) }
}

export function initials(name) {
  return name
    .split(' ')
    .filter(Boolean)
    .slice(0, 2)
    .map((word) => word[0].toUpperCase())
    .join('')
}

export function tariffFormula(t) {
  const parts = [formatPercent(t.percent_fee, 2)]
  if (Number(t.fixed_fee) > 0) parts.push(`+ ${formatMoney(t.fixed_fee)}`)
  let text = parts.join(' ')
  if (Number(t.min_fee) > 0) text += `, мін. ${formatMoney(t.min_fee)}`
  return text
}

// Та сама формула, що і в функції calc_fee() у базі
export function calcFee(amount, t) {
  const fee = Math.round((amount * Number(t.percent_fee) / 100 + Number(t.fixed_fee)) * 100) / 100
  return Math.max(fee, Number(t.min_fee))
}
