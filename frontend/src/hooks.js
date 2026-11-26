import { useCallback, useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { api } from './api.js'

// Значення, яке оновлюється із затримкою (для пошуку під час введення)
export function useDebounced(value, delay = 350) {
  const [debounced, setDebounced] = useState(value)
  useEffect(() => {
    const timer = setTimeout(() => setDebounced(value), delay)
    return () => clearTimeout(timer)
  }, [value, delay])
  return debounced
}

// Завантаження даних з API. key змінюється, коли треба перезавантажити
export function useApi(path, params, key = 0) {
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)
  const paramsKey = JSON.stringify(params ?? {})

  useEffect(() => {
    if (!path) return undefined
    let cancelled = false
    setLoading(true)
    setError('')
    api(path, { params: JSON.parse(paramsKey) })
      .then((result) => !cancelled && setData(result))
      .catch((err) => !cancelled && setError(err.message))
      .finally(() => !cancelled && setLoading(false))
    return () => {
      cancelled = true
    }
  }, [path, paramsKey, key])

  return { data, error, loading }
}

// Фільтри сторінки зберігаються в адресі (?status=paid&page=2),
// тому їх видно в посиланні, вони переживають оновлення сторінки і кнопку "Назад"
export function useUrlFilters(defaults) {
  const [params, setParams] = useSearchParams()

  const values = {}
  for (const [key, fallback] of Object.entries(defaults)) {
    values[key] = params.get(key) ?? fallback
  }

  const update = useCallback(
    (changes) => {
      setParams(
        (current) => {
          const next = new URLSearchParams(current)
          for (const [key, value] of Object.entries(changes)) {
            if (value === '' || value === null || value === undefined || value === defaults[key]) next.delete(key)
            else next.set(key, value)
          }
          // будь-яка зміна фільтра повертає на першу сторінку
          if (!('page' in changes)) next.delete('page')
          return next
        },
        { replace: true },
      )
    },
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [setParams],
  )

  return [values, update]
}
