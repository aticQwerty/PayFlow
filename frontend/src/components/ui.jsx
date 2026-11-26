// Невеликі спільні компоненти інтерфейсу

import { ArrowDown, ArrowUp, ChevronLeft, ChevronRight, X } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { cardLabel, formatCount } from '../format.js'

export function PageHeader({ title, description, actions }) {
  return (
    <header className="page-header">
      <div>
        <h1>{title}</h1>
        {description && <p className="muted">{description}</p>}
      </div>
      {actions && <div className="page-actions">{actions}</div>}
    </header>
  )
}

export function Badge({ status, map }) {
  const item = map[status] ?? { label: status, tone: 'gray' }
  return (
    <span className={`badge tone-${item.tone}`}>
      <span className="badge-dot" />
      {item.label}
    </span>
  )
}

export function Tabs({ items, value, onChange }) {
  return (
    <div className="tabs" role="tablist">
      {items.map((item) => (
        <button
          key={item.value}
          role="tab"
          aria-selected={value === item.value}
          className={`tab ${value === item.value ? 'is-active' : ''}`}
          onClick={() => onChange(item.value)}
        >
          {item.label}
          {item.count !== undefined && <span className="tab-count">{formatCount(item.count)}</span>}
        </button>
      ))}
    </div>
  )
}

export function Segmented({ items, value, onChange }) {
  return (
    <div className="segmented">
      {items.map((item) => (
        <button
          key={item.value}
          className={value === item.value ? 'is-active' : ''}
          onClick={() => onChange(item.value)}
        >
          {item.label}
        </button>
      ))}
    </div>
  )
}

export function Pagination({ page, pageSize, total, onChange }) {
  const pages = Math.max(1, Math.ceil(total / pageSize))
  const first = total === 0 ? 0 : (page - 1) * pageSize + 1
  const last = Math.min(page * pageSize, total)
  return (
    <footer className="pagination">
      <span className="muted">
        {formatCount(first)}-{formatCount(last)} з {formatCount(total)}
      </span>
      <div className="pagination-buttons">
        <button className="button button-small" disabled={page <= 1} onClick={() => onChange(page - 1)}>
          <ChevronLeft size={16} /> Назад
        </button>
        <button className="button button-small" disabled={page >= pages} onClick={() => onChange(page + 1)}>
          Далі <ChevronRight size={16} />
        </button>
      </div>
    </footer>
  )
}

export function SortHeader({ label, field, sort, onSort, className = '' }) {
  const active = sort.replace('-', '') === field
  const desc = sort.startsWith('-')
  const next = active && desc ? field : `-${field}`
  return (
    <th className={className}>
      <button className={`sort-button ${active ? 'is-active' : ''}`} onClick={() => onSort(next)}>
        {label}
        {active && (desc ? <ArrowDown size={13} /> : <ArrowUp size={13} />)}
      </button>
    </th>
  )
}

export function CardMethod({ mask, system }) {
  const { brand, last4 } = cardLabel(mask, system)
  return (
    <span className="card-method">
      <span className={`card-brand brand-${brand.toLowerCase()}`}>{brand}</span>
      <span className="muted">•••• {last4}</span>
    </span>
  )
}

export function EmptyState({ title, text }) {
  return (
    <div className="empty-state">
      <div className="empty-title">{title}</div>
      {text && <div className="muted">{text}</div>}
    </div>
  )
}

export function SkeletonRows({ columns, rows = 8 }) {
  return Array.from({ length: rows }, (_, i) => (
    <tr key={i} className="skeleton-row">
      {Array.from({ length: columns }, (__, j) => (
        <td key={j}><span className="skeleton" /></td>
      ))}
    </tr>
  ))
}

// Бокова панель справа: список під нею лишається видимим
export function Drawer({ title, subtitle, onClose, children, width = 480 }) {
  useEffect(() => {
    const onKey = (e) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])

  return (
    <>
      <div className="drawer-backdrop" onClick={onClose} />
      <aside className="drawer" style={{ width }} role="dialog">
        <div className="drawer-header">
          <div>
            {subtitle && <div className="muted small">{subtitle}</div>}
            <h2>{title}</h2>
          </div>
          <button className="icon-button" onClick={onClose} title="Закрити (Esc)">
            <X size={18} />
          </button>
        </div>
        <div className="drawer-body">{children}</div>
      </aside>
    </>
  )
}

export function Modal({ title, onClose, children, footer }) {
  useEffect(() => {
    const onKey = (e) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])

  return (
    <div className="modal-backdrop" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div className="modal" role="dialog">
        <div className="modal-header">
          <h2>{title}</h2>
          <button className="icon-button" onClick={onClose} title="Закрити">
            <X size={18} />
          </button>
        </div>
        <div className="modal-body">{children}</div>
        {footer && <div className="modal-footer">{footer}</div>}
      </div>
    </div>
  )
}

// Кнопка з випадаючою панеллю (для фільтра суми)
export function Popover({ label, active, children }) {
  const [open, setOpen] = useState(false)
  const ref = useRef(null)

  useEffect(() => {
    if (!open) return undefined
    const onClick = (e) => ref.current && !ref.current.contains(e.target) && setOpen(false)
    document.addEventListener('mousedown', onClick)
    return () => document.removeEventListener('mousedown', onClick)
  }, [open])

  return (
    <div className="popover-wrap" ref={ref}>
      <button className={`filter-button ${active ? 'is-active' : ''}`} onClick={() => setOpen(!open)}>
        {label}
      </button>
      {open && <div className="popover">{children(() => setOpen(false))}</div>}
    </div>
  )
}

export function Field({ label, hint, children }) {
  return (
    <label className="field">
      <span className="field-label">{label}</span>
      {children}
      {hint && <span className="field-hint">{hint}</span>}
    </label>
  )
}
