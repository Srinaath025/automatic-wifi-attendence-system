/**
 * Purpose: Shared labels and display-format helpers.
 */

const dateOptions = {
  month: 'short',
  day: 'numeric',
  year: 'numeric',
  timeZone: 'Asia/Kolkata',
}

const timeOptions = {
  hour: 'numeric',
  minute: '2-digit',
  timeZone: 'Asia/Kolkata',
}

export const pageLabels = {
  dashboard: 'Dashboard',
  employees: 'Employee management',
  attendance: 'Attendance records',
  reports: 'Reports & analytics',
  profile: 'My profile',
}

export function formatTime(value) {
  return value ? new Intl.DateTimeFormat('en-IN', timeOptions).format(new Date(value)) : '—'
}

export function formatDate(value) {
  return value ? new Intl.DateTimeFormat('en-IN', dateOptions).format(new Date(value)) : '—'
}

export function formatDuration(seconds = 0) {
  const parsedSeconds = Number(seconds)
  const totalSeconds = Number.isFinite(parsedSeconds)
    ? Math.max(0, Math.floor(parsedSeconds))
    : 0
  const hours = Math.floor(totalSeconds / 3600)
  const minutes = Math.floor((totalSeconds % 3600) / 60)
  const remainingSeconds = totalSeconds % 60
  const hourLabel = hours === 1 ? 'hour' : 'hours'
  const minuteLabel = minutes === 1 ? 'minute' : 'minutes'
  const secondLabel = remainingSeconds === 1 ? 'second' : 'seconds'

  return `${hours} ${hourLabel} ${minutes} ${minuteLabel} ${remainingSeconds} ${secondLabel}`
}

export function formatCompactDuration(seconds = 0) {
  const parsedSeconds = Number(seconds)
  const totalSeconds = Number.isFinite(parsedSeconds)
    ? Math.max(0, Math.floor(parsedSeconds))
    : 0
  const hours = Math.floor(totalSeconds / 3600)
  const minutes = Math.floor((totalSeconds % 3600) / 60)
  const remainingSeconds = totalSeconds % 60

  return `${hours}h ${minutes}m ${remainingSeconds}s`
}

export function initials(value = '') {
  return value.split(/\s+/).slice(0, 2).map((part) => part[0]).join('').toUpperCase()
}
