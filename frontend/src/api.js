async function request(path, options) {
  const response = await fetch(`/api${path}`, options)
  if (!response.ok) {
    const body = await response.json().catch(() => null)
    const detail = typeof body?.detail === 'string' ? body.detail : null
    throw new Error(detail ?? 'The backend did not respond. Is it running?')
  }
  return response.status === 204 ? null : response.json()
}

export const getStatements = () => request('/statements')
export const getAccounts = () => request('/accounts')

export function getDashboard({ month, accountId }) {
  const params = new URLSearchParams()
  if (month) params.set('month', month)
  if (accountId) params.set('account_id', accountId)
  return request(`/dashboard?${params}`)
}

export const getCategories = () => request('/categories')

export const setCategory = (transactionId, category) =>
  request(`/transactions/${transactionId}/category`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ category }),
  })

export const setTheme = (theme) =>
  request('/theme', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ theme }),
  })

export const getInvestments = (accountId) =>
  request(`/investments${accountId ? `?account_id=${accountId}` : ''}`)

export function uploadStatement(file) {
  const body = new FormData()
  body.append('file', file)
  return request('/statements', { method: 'POST', body })
}

export const retryStatement = (id) => request(`/statements/${id}/parse`, { method: 'POST' })
export const getDiagnosis = (id) => request(`/statements/${id}/diagnosis`)
export const reportUrl = (id) => `/api/statements/${id}/report`
export const deleteAllStatements = () => request('/statements', { method: 'DELETE' })
export const deleteStatement = (id) => request(`/statements/${id}`, { method: 'DELETE' })
