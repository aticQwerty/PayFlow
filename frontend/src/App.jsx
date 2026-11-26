import { Navigate, Route, Routes } from 'react-router-dom'
import { useAuth } from './auth.jsx'
import Layout from './components/Layout.jsx'
import DashboardPage from './pages/DashboardPage.jsx'
import LoginPage from './pages/LoginPage.jsx'
import MerchantsPage from './pages/MerchantsPage.jsx'
import PaymentsPage from './pages/PaymentsPage.jsx'
import PayoutsPage from './pages/PayoutsPage.jsx'
import ProfilePage from './pages/ProfilePage.jsx'
import RefundsPage from './pages/RefundsPage.jsx'
import ReportsPage from './pages/ReportsPage.jsx'
import TariffsPage from './pages/TariffsPage.jsx'

function RequireAuth({ role, children }) {
  const { user, loading } = useAuth()
  if (loading) return <div className="page-loading">Завантаження...</div>
  if (!user) return <Navigate to="/login" replace />
  if (role && user.role !== role) return <Navigate to="/" replace />
  return children
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route element={<RequireAuth><Layout /></RequireAuth>}>
        <Route index element={<DashboardPage />} />
        <Route path="payments" element={<PaymentsPage />} />
        <Route path="refunds" element={<RefundsPage />} />
        <Route path="payouts" element={<PayoutsPage />} />
        <Route path="reports" element={<ReportsPage />} />
        <Route path="merchants" element={<RequireAuth role="operator"><MerchantsPage /></RequireAuth>} />
        <Route path="tariffs" element={<RequireAuth role="operator"><TariffsPage /></RequireAuth>} />
        <Route path="profile" element={<RequireAuth role="merchant"><ProfilePage /></RequireAuth>} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}
