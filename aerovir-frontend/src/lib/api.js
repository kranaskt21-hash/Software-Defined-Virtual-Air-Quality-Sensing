// Single place that talks to the AeroVir backend. No API keys here — the
// backend holds the Gemini key and calls Gemini on our behalf.
export const API_URL = import.meta.env.VITE_API_URL || '/api'

export async function apiFetch(path, { token, method = 'GET', body, signal } = {}) {
  const res = await fetch(`${API_URL}${path}`, {
    method,
    signal,
    headers: {
      ...(body ? { 'Content-Type': 'application/json' } : {}),
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: body ? JSON.stringify(body) : undefined,
  })
  const text = await res.text()
  let data = null
  try {
    data = text ? JSON.parse(text) : null
  } catch {
    if (!res.ok) throw new Error(`Server error (${res.status}). Is the backend running on port 8000?`)
    throw new Error('Server returned an invalid response')
  }
  if (!res.ok) {
    const detail = data?.detail
    const msg = Array.isArray(detail) ? detail.map((d) => d.msg).join(', ') : detail || data?.error
    const err = new Error(msg || `Request failed (${res.status})`)
    err.status = res.status
    throw err
  }
  return data
}
