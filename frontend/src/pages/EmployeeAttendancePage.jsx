/**
 * Purpose: Page-level React view for EmployeeAttendancePage.
 */

import { useCallback, useEffect, useMemo, useState } from 'react'
import { CalendarDays, Clock3, Timer } from 'lucide-react'
import MetricCard from '../components/MetricCard'
import PanelHeader from '../components/PanelHeader'
import { EmptyState, ErrorState, LoadingState } from '../components/Feedback'
import api from '../services/api'
import {
  formatCompactDuration,
  formatDate,
  formatDuration,
  formatTime,
} from '../services/format'

function indiaDateParts() {
  return Object.fromEntries(
    new Intl.DateTimeFormat('en-CA', {
      timeZone: 'Asia/Kolkata',
      year: 'numeric',
      month: '2-digit',
      day: '2-digit',
    }).formatToParts(new Date()).map(({ type, value }) => [type, value]),
  )
}

function recordList(response) {
  const data = response.data
  return Array.isArray(data) ? data : data.results || []
}

export default function EmployeeAttendancePage({ refreshKey }) {
  const currentDate = indiaDateParts()
  const [month, setMonth] = useState(`${currentDate.year}-${currentDate.month}`)
  const [records, setRecords] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const load = useCallback(async (silent = false) => {
    if (!silent) setLoading(true)
    setError('')
    try {
      const response = await api.get('/attendance/', {
        params: {
          month: Number(month.slice(5, 7)),
          year: Number(month.slice(0, 4)),
          page_size: 100,
        },
      })
      setRecords(recordList(response))
    } catch (requestError) {
      setError(
        requestError.response?.data?.detail
          || requestError.message
          || 'Could not load attendance.',
      )
    } finally {
      setLoading(false)
    }
  }, [month])

  useEffect(() => {
    const timeout = window.setTimeout(() => { void load() }, 0)
    const interval = window.setInterval(() => { void load(true) }, 1000)
    return () => {
      window.clearTimeout(timeout)
      window.clearInterval(interval)
    }
  }, [load, refreshKey])

  const presentDays = useMemo(
    () => records.filter(
      (record) => ['PRESENT', 'INCOMPLETE'].includes(record.status),
    ).length,
    [records],
  )
  const lateDays = useMemo(
    () => records.filter((record) => record.is_late).length,
    [records],
  )
  const monthlySeconds = useMemo(
    () => records.reduce(
      (total, record) => total + Number(record.total_working_seconds || 0),
      0,
    ),
    [records],
  )
  const averageSeconds = presentDays ? monthlySeconds / presentDays : 0

  if (loading) return <LoadingState />
  if (error) return <ErrorState message={error} onRetry={load} />

  return (
    <div className="employee-attendance-page">
      <div className="employee-attendance-heading">
        <div>
          <h1>My Attendance</h1>
          <p>Your clock-in history, hours worked, and punctuality.</p>
        </div>
        <label>
          Month
          <input
            aria-label="Attendance month"
            type="month"
            value={month}
            onChange={(event) => {
              if (event.target.value) setMonth(event.target.value)
            }}
          />
        </label>
      </div>

      <div className="metric-grid employee-attendance-metrics">
        <MetricCard icon={CalendarDays} label="Days present" value={presentDays} footnote="Selected month" tone="green" />
        <MetricCard icon={Clock3} label="Late arrivals" value={lateDays} footnote="Selected month" tone="amber" />
        <MetricCard icon={Timer} label="Hours worked" value={formatCompactDuration(monthlySeconds)} footnote="Selected month" tone="blue" />
        <MetricCard icon={Clock3} label="Avg / day" value={formatCompactDuration(averageSeconds)} footnote="Per present day" tone="violet" />
      </div>

      <section className="panel employee-month-panel">
        <PanelHeader title="Monthly attendance" caption="Your attendance history" />
        {records.length ? (
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>Date</th>
                  <th>Status</th>
                  <th>Clock-in</th>
                  <th>Clock-out</th>
                  <th>Worked</th>
                  <th>Recorded from</th>
                </tr>
              </thead>
              <tbody>
                {records.map((record) => (
                  <tr key={record.id}>
                    <td>{formatDate(record.date)}</td>
                    <td>
                      <span className={`status-pill ${record.is_late ? 'late' : record.status === 'PRESENT' ? 'present' : record.status === 'ABSENT' ? 'absent' : 'neutral'}`}>
                        {record.is_late ? 'Late' : record.status === 'INCOMPLETE' ? 'On duty' : record.status}
                      </span>
                    </td>
                    <td>{formatTime(record.first_login)}</td>
                    <td>{formatTime(record.last_logout)}</td>
                    <td>{formatDuration(record.total_working_seconds)}</td>
                    <td>Automatic Wi-Fi</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <EmptyState title="No attendance records for this month" />
        )}
      </section>
    </div>
  )
}
