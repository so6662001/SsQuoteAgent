const API_BASE = '/api'

export async function sendMessage(payload) {
  const res = await fetch(`${API_BASE}/chat/message`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
  if (!res.ok) throw new Error(`请求失败: ${res.status}`)
  return res.json()
}

export async function getSession(sessionId) {
  const res = await fetch(`${API_BASE}/chat/session/${sessionId}`)
  if (!res.ok) throw new Error(`请求失败: ${res.status}`)
  return res.json()
}

export async function getCategories() {
  const res = await fetch(`${API_BASE}/categories/`)
  if (!res.ok) throw new Error(`请求失败: ${res.status}`)
  return res.json()
}
