import {
  ArrowLeftRight, BarChart3, CreditCard, LayoutDashboard, LogOut, Percent, Store, Undo2, Wallet,
} from 'lucide-react'
import { NavLink, Outlet, useNavigate } from 'react-router-dom'
import { useAuth } from '../auth.jsx'
import { initials } from '../format.js'

const MENU = {
  operator: [
    { items: [{ to: '/', label: 'Огляд', icon: LayoutDashboard, end: true }] },
    {
      title: 'Операції',
      items: [
        { to: '/payments', label: 'Платежі', icon: CreditCard },
        { to: '/refunds', label: 'Повернення', icon: Undo2 },
        { to: '/payouts', label: 'Виплати', icon: Wallet },
      ],
    },
    {
      title: 'Керування',
      items: [
        { to: '/merchants', label: 'Магазини', icon: Store },
        { to: '/tariffs', label: 'Тарифи', icon: Percent },
      ],
    },
    { title: 'Аналітика', items: [{ to: '/reports', label: 'Звіти', icon: BarChart3 }] },
  ],
  merchant: [
    { items: [{ to: '/', label: 'Огляд', icon: LayoutDashboard, end: true }] },
    {
      title: 'Операції',
      items: [
        { to: '/payments', label: 'Платежі', icon: CreditCard },
        { to: '/refunds', label: 'Повернення', icon: Undo2 },
        { to: '/payouts', label: 'Виплати', icon: Wallet },
      ],
    },
    {
      title: 'Магазин',
      items: [
        { to: '/reports', label: 'Звіти', icon: BarChart3 },
        { to: '/profile', label: 'Профіль', icon: Store },
      ],
    },
  ],
}

const ROLE_LABELS = { operator: 'Оператор PayFlow', merchant: 'Кабінет магазину' }

export default function Layout() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()

  async function handleLogout() {
    await logout()
    navigate('/login')
  }

  return (
    <div className="app">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-logo"><ArrowLeftRight size={16} /></div>
          <div>
            <div className="brand-name">PayFlow</div>
            <div className="brand-role">{ROLE_LABELS[user.role]}</div>
          </div>
        </div>

        <nav className="nav">
          {MENU[user.role].map((group, index) => (
            <div className="nav-group" key={index}>
              {group.title && <div className="nav-title">{group.title}</div>}
              {group.items.map(({ to, label, icon: Icon, end }) => (
                <NavLink key={to} to={to} end={end} className="nav-link">
                  <Icon size={17} strokeWidth={1.8} />
                  {label}
                </NavLink>
              ))}
            </div>
          ))}
        </nav>

        <div className="sidebar-user">
          <div className="avatar">{initials(user.display_name)}</div>
          <div className="sidebar-user-text">
            <div className="user-name" title={user.display_name}>{user.display_name}</div>
            <div className="muted small">{user.login}</div>
          </div>
          <button className="icon-button" onClick={handleLogout} title="Вийти">
            <LogOut size={16} />
          </button>
        </div>
      </aside>

      <main className="content">
        <Outlet />
      </main>
    </div>
  )
}
