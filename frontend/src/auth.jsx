import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { api } from './api.js'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(true)

  // при відкритті сторінки перевіряємо, чи є активна сесія
  useEffect(() => {
    api('/auth/me')
      .then(setUser)
      .catch(() => setUser(null))
      .finally(() => setLoading(false))

    const onUnauthorized = () => setUser(null)
    window.addEventListener('payflow:unauthorized', onUnauthorized)
    return () => window.removeEventListener('payflow:unauthorized', onUnauthorized)
  }, [])

  const login = useCallback(async (loginValue, password) => {
    const data = await api('/auth/login', {
      method: 'POST',
      body: { login: loginValue, password },
    })
    setUser(data)
    return data
  }, [])

  const logout = useCallback(async () => {
    await api('/auth/logout', { method: 'POST' }).catch(() => {})
    setUser(null)
  }, [])

  return (
    <AuthContext.Provider value={{ user, loading, login, logout }}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  return useContext(AuthContext)
}
