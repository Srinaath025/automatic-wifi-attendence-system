/**
 * Purpose: Typed endpoint wrappers for dashboard, reports, profile, and CRUD requests.
 */

import api from './api'

export const apiPaths = {
  employees: '/employees/',
  attendance: '/attendance/',
}

export const dashboardService = {
  get: () => api.get('/dashboard/'),
}

export const reportsService = {
  get: (period) => api.get('/reports/', { params: { period } }),
  download: (period) => api.get('/reports/', {
    params: { period, export: 'csv' },
    responseType: 'blob',
  }),
}

export const workspaceService = {
  getProfile: () => api.get('/profile/'),
}

export const recordsService = {
  list: (path, params) => api.get(path, { params }),
  create: (path, data) => api.post(path, data),
  update: (path, id, data) => api.patch(`${path}${id}/`, data),
  remove: (path, id) => api.delete(`${path}${id}/`),
}
