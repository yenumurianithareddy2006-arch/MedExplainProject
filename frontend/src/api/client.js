const API_BASE = import.meta.env.VITE_API_BASE_URL || '/api'

export function getToken() {
  return localStorage.getItem('medexplain_token')
}

export function setToken(token) {
  if (token) {
    localStorage.setItem('medexplain_token', token)
  } else {
    localStorage.removeItem('medexplain_token')
  }
}

async function request(path, options = {}) {
  const token = getToken()
  const headers = { ...(options.headers || {}) }

  if (token) {
    headers.Authorization = `Bearer ${token}`
  }
  const isFormData = options.body instanceof FormData
  if (!isFormData && options.body && !headers['Content-Type']) {
    headers['Content-Type'] = 'application/json'
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
    body: isFormData || typeof options.body === 'string' ? options.body : options.body ? JSON.stringify(options.body) : undefined,
  })

  if (res.status === 204) {
    return null
  }

  const contentType = res.headers.get('content-type') || ''
  if (!res.ok) {
    let message = `Request failed (${res.status})`
    if (contentType.includes('application/json')) {
      const errData = await res.json().catch(() => ({}))
      if (typeof errData.detail === 'string') {
        message = errData.detail
      } else if (Array.isArray(errData.detail)) {
        message = errData.detail.map((d) => d.msg).join('; ')
      }
    } else {
      const text = await res.text().catch(() => '')
      if (text) message = text
    }
    const err = new Error(message)
    err.status = res.status
    throw err
  }

  if (contentType.includes('application/json')) {
    return res.json()
  }
  return res
}

export const api = {
  // Auth
  register: (data) => request('/auth/register', { method: 'POST', body: data }),
  login: (data) => request('/auth/login', { method: 'POST', body: data }),
  me: () => request('/auth/me'),
  updateProfile: (data) => request('/auth/profile', { method: 'PUT', body: data }),
  systemStatus: () => request('/auth/status'),

  // Dashboard
  dashboard: () => request('/dashboard'),
  loadDemo: () => request('/dashboard/demo', { method: 'POST' }),

  // Reports
  uploadReport: (formData) => request('/reports/upload', { method: 'POST', body: formData }),
  listReports: ({ search = '', reportType = '' } = {}) => {
    const qs = new URLSearchParams()
    if (search) qs.set('search', search)
    if (reportType) qs.set('report_type', reportType)
    const str = qs.toString()
    return request(`/reports${str ? `?${str}` : ''}`)
  },
  getReport: (id) => request(`/reports/${id}`),
  deleteReport: (id) => request(`/reports/${id}`, { method: 'DELETE' }),
  updateParameter: (reportId, paramId, data) =>
    request(`/reports/${reportId}/parameters/${paramId}`, { method: 'PUT', body: data }),
  addParameter: (reportId, data) =>
    request(`/reports/${reportId}/parameters`, { method: 'POST', body: data }),
  explainReport: (reportId, { language, mode, forceRefresh = false }) =>
    request(`/reports/${reportId}/explain`, {
      method: 'POST',
      body: { language, mode, force_refresh: forceRefresh },
    }),
  downloadReportPdf: async (reportId, lang = 'en') => {
    const token = getToken()
    const res = await fetch(`${API_BASE}/reports/${reportId}/pdf?lang=${lang}`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    })
    if (!res.ok) throw new Error('Failed to generate PDF report.')
    const blob = await res.blob()
    const disp = res.headers.get('content-disposition') || ''
    const match = disp.match(/filename="?([^"]+)"?/)
    const filename = match ? match[1] : `MedExplain_Report_${reportId}_${lang}.pdf`
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = filename
    document.body.appendChild(a)
    a.click()
    a.remove()
    URL.revokeObjectURL(url)
  },

  // Chat / RAG
  getChatHistory: (reportId) => request(`/chat/${reportId}`),
  sendChat: (reportId, { message, language }) =>
    request(`/chat/${reportId}`, { method: 'POST', body: { message, language } }),
  clearChat: (reportId) => request(`/chat/${reportId}`, { method: 'DELETE' }),

  // Comparison
  compareReports: ({ reportIds, language }) =>
    request('/compare', { method: 'POST', body: { report_ids: reportIds, language } }),

  // Medicines & Reminders
  listMedicines: () => request('/medicines'),
  createMedicine: (data) => request('/medicines', { method: 'POST', body: data }),
  updateMedicine: (id, data) => request(`/medicines/${id}`, { method: 'PUT', body: data }),
  deleteMedicine: (id) => request(`/medicines/${id}`, { method: 'DELETE' }),
  getTodaySchedule: (targetDate = '') =>
    request(`/medicines/schedule/today${targetDate ? `?target_date=${targetDate}` : ''}`),
  logDose: (data) => request('/medicines/doses/log', { method: 'POST', body: data }),
  getWeeklyAdherence: () => request('/medicines/adherence/weekly'),
}
