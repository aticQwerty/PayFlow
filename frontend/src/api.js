// Обгортка над fetch для запитів до бекенду

export class ApiError extends Error {
  constructor(message, status) {
    super(message)
    this.status = status
  }
}

function buildUrl(path, params) {
  const url = '/api' + path
  if (!params) return url

  const query = new URLSearchParams()
  for (const [key, value] of Object.entries(params)) {
    if (value === undefined || value === null || value === '') continue
    if (Array.isArray(value)) value.forEach((item) => query.append(key, item))
    else query.append(key, value)
  }
  const text = query.toString()
  return text ? `${url}?${text}` : url
}

export async function api(path, { method = 'GET', body, params } = {}) {
  const response = await fetch(buildUrl(path, params), {
    method,
    headers: body ? { 'Content-Type': 'application/json' } : undefined,
    body: body ? JSON.stringify(body) : undefined,
    credentials: 'same-origin',
  })

  // сесія закінчилась: повідомляємо застосунок, щоб він повернув на сторінку входу
  if (response.status === 401 && path !== '/auth/login') {
    window.dispatchEvent(new Event('payflow:unauthorized'))
  }

  const data = await response.json().catch(() => null)

  if (!response.ok) {
    const detail = data?.detail
    const message = typeof detail === 'string' ? detail : 'Перевірте введені дані'
    throw new ApiError(message, response.status)
  }
  return data
}
