/**
 * Purpose: Axios client, JWT storage, token refresh, and unauthorized-event handling.
 */

import axios from 'axios'

const baseURL = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000/api'
const api = axios.create({ baseURL, headers: { 'Content-Type': 'application/json' } })
const authApi = axios.create({ baseURL, headers: { 'Content-Type': 'application/json' } })

api.interceptors.request.use((config) => {
  const token = sessionStorage.getItem('attendance.access')
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

let refreshRequest
api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const request = error.config
    if (error.response?.status !== 401 || !request || request._retry) {
      return Promise.reject(error)
    }

    const refresh = sessionStorage.getItem('attendance.refresh')
    if (!refresh) {
      window.dispatchEvent(new Event('attendance:unauthorized'))
      return Promise.reject(error)
    }

    request._retry = true
    try {
      refreshRequest ||= authApi.post('/token/refresh/', { refresh })
      const { data } = await refreshRequest
      sessionStorage.setItem('attendance.access', data.access)
      if (data.refresh) sessionStorage.setItem('attendance.refresh', data.refresh)
      refreshRequest = undefined
      request.headers.Authorization = `Bearer ${data.access}`
      return api(request)
    } catch (refreshError) {
      refreshRequest = undefined
      clearTokens()
      window.dispatchEvent(new Event('attendance:unauthorized'))
      return Promise.reject(refreshError)
    }
  },
)

export function saveTokens({ access, refresh }) {
  sessionStorage.setItem('attendance.access', access)
  sessionStorage.setItem('attendance.refresh', refresh)
}

export function clearTokens() {
  sessionStorage.removeItem('attendance.access')
  sessionStorage.removeItem('attendance.refresh')
}

export function isAuthenticated() {
  return Boolean(sessionStorage.getItem('attendance.access'))
}

export async function login(username, password) {
  const { data } = await authApi.post('/token/', { username, password })
  saveTokens(data)
  return data
}

export async function registerAdmin(username, email, password, confirmPassword) {
  const { data } = await authApi.post('/admin/register/', {
    username,
    email,
    password,
    confirm_password: confirmPassword,
  })
  return data
}

export default api
