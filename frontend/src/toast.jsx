import { CheckCircle2, XCircle } from 'lucide-react'
import { createContext, useCallback, useContext, useState } from 'react'

const ToastContext = createContext(() => {})

// Короткі повідомлення в кутку екрана після дій ("Статус змінено")
export function ToastProvider({ children }) {
  const [toasts, setToasts] = useState([])

  const show = useCallback((text, type = 'success') => {
    const id = Date.now() + Math.random()
    setToasts((list) => [...list, { id, text, type }])
    setTimeout(() => setToasts((list) => list.filter((t) => t.id !== id)), 3500)
  }, [])

  return (
    <ToastContext.Provider value={show}>
      {children}
      <div className="toasts">
        {toasts.map((t) => (
          <div key={t.id} className={`toast toast-${t.type}`}>
            {t.type === 'success' ? <CheckCircle2 size={16} /> : <XCircle size={16} />}
            {t.text}
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  )
}

export function useToast() {
  return useContext(ToastContext)
}
