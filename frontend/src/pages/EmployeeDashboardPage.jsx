/**
 * Purpose: Page-level React view for EmployeeDashboardPage.
 */

import { useCallback, useEffect, useRef, useState } from 'react'
import { CalendarDays, Clock3, LogOut, Wifi } from 'lucide-react'
import { ErrorState, LoadingState } from '../components/Feedback'
import api from '../services/api'
import { formatCompactDuration, formatTime } from '../services/format'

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

const reasonOptions = [
  { value: 'BREAK', label: 'Break' },
  { value: 'LUNCH', label: 'Lunch' },
  { value: 'PERMISSION', label: 'Permission' },
  { value: 'EMERGENCY_PERMISSION', label: 'Emergency permission' },
  { value: 'PERSONAL', label: 'Personal reason' },
  { value: 'OTHER', label: 'Other reason' },
]

const reasonLabels = Object.fromEntries(
  reasonOptions.map(({ value, label }) => [value, label]),
)
reasonLabels.DAY_COMPLETE = 'Day complete'

export default function EmployeeDashboardPage({ profile, refreshKey }) {
  const currentDate = indiaDateParts()
  const today = `${currentDate.year}-${currentDate.month}-${currentDate.day}`
  const [record, setRecord] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [now, setNow] = useState(null)
  const [promptStep, setPromptStep] = useState('choice')
  const [selectedReason, setSelectedReason] = useState('')
  const [reasonDetail, setReasonDetail] = useState('')
  const [submittingReason, setSubmittingReason] = useState(false)
  const [reasonError, setReasonError] = useState('')
  const [submittedSessionId, setSubmittedSessionId] = useState(null)
  const promptSessionIdRef = useRef(undefined)

  const load = useCallback(async (silent = false) => {
    if (!silent) setLoading(true)
    setError('')
    try {
      const response = await api.get('/attendance/', {
        params: { date: today, page_size: 100 },
      })
      const nextRecord = recordList(response)[0] || null
      const nextSessionId = nextRecord?.sessions?.length
        ? nextRecord.sessions[nextRecord.sessions.length - 1].id
        : null
      if (promptSessionIdRef.current !== nextSessionId) {
        promptSessionIdRef.current = nextSessionId
        setPromptStep('choice')
        setSelectedReason('')
        setReasonDetail('')
        setReasonError('')
      }
      setRecord(nextRecord)
    } catch (requestError) {
      setError(requestError.response?.data?.detail || requestError.message)
    } finally {
      setLoading(false)
    }
  }, [today])

  useEffect(() => {
    const timeout = window.setTimeout(() => { void load() }, 0)
    const interval = window.setInterval(() => { void load(true) }, 1000)
    return () => {
      window.clearTimeout(timeout)
      window.clearInterval(interval)
    }
  }, [load, refreshKey])

  useEffect(() => {
    const updateClock = () => setNow(Date.now())
    updateClock()
    const interval = window.setInterval(updateClock, 1000)
    return () => window.clearInterval(interval)
  }, [])

  const openSession = record?.sessions?.find((session) => !session.is_closed)
  const lastSeen = Date.parse(openSession?.device_last_seen_at || '')
  const graceSeconds = Number(profile?.session_grace_seconds || 0)
  const elapsedSinceHeartbeat = Number.isFinite(lastSeen)
    ? Math.max(0, Math.floor(((now || 0) - lastSeen) / 1000))
    : 0
  const networkIsFresh = Boolean(
    openSession
    && (graceSeconds === 0
      || !Number.isFinite(lastSeen)
      || elapsedSinceHeartbeat < graceSeconds),
  )
  const liveSeconds = Number(record?.total_working_seconds || 0)
    + (networkIsFresh ? elapsedSinceHeartbeat : 0)
  const pendingReasonSession = record?.sessions
    ? [...record.sessions].reverse().find((session) => (
      !session.reason_recorded_at
      && (session.is_closed || !networkIsFresh)
      && submittedSessionId !== session.id
    ))
    : null

  async function submitReason(reason, detail = '') {
    if (!pendingReasonSession) return
    setSubmittingReason(true)
    setReasonError('')
    try {
      await api.post(`/sessions/${pendingReasonSession.id}/reason/`, {
        reason,
        reason_detail: detail,
        is_day_complete: reason === 'DAY_COMPLETE',
      })
      setSubmittedSessionId(pendingReasonSession.id)
      setPromptStep('choice')
      await load(true)
    } catch (requestError) {
      setReasonError(
        requestError.response?.data?.reason_detail?.[0]
          || requestError.response?.data?.detail
          || requestError.message
          || 'Could not save the reason.',
      )
    } finally {
      setSubmittingReason(false)
    }
  }

  function chooseReason(reason) {
    setSelectedReason(reason)
    setReasonError('')
    if (reason === 'PERSONAL' || reason === 'OTHER') {
      setPromptStep('detail')
    } else if (reason === 'DAY_COMPLETE') {
      setPromptStep('confirm')
    } else {
      void submitReason(reason)
    }
  }
  const employeeName = profile?.employee?.full_name
    || [profile?.first_name, profile?.last_name].filter(Boolean).join(' ')
    || profile?.username
    || 'there'
  const greetingHour = now ? Number(new Intl.DateTimeFormat('en-GB', {
    timeZone: 'Asia/Kolkata',
    hour: '2-digit',
    hourCycle: 'h23',
  }).format(new Date(now))) : 0
  const greeting = greetingHour < 12
    ? 'Good morning'
    : greetingHour < 17 ? 'Good afternoon' : 'Good evening'
  const todayLabel = now ? new Intl.DateTimeFormat('en-IN', {
    weekday: 'long',
    month: 'long',
    day: 'numeric',
    year: 'numeric',
    timeZone: 'Asia/Kolkata',
  }).format(new Date(now)) : 'Loading date…'
  const currentTime = now ? new Intl.DateTimeFormat('en-IN', {
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: true,
    timeZone: 'Asia/Kolkata',
  }).format(new Date(now)) : '—'

  if (loading) return <LoadingState />
  if (error) return <ErrorState message={error} onRetry={load} />

  return (
    <div className="employee-dashboard">
      <div className="employee-greeting">
        <div>
          <h1>{greeting}, {employeeName}!</h1>
          <p>{todayLabel} · 10:00–18:00 (15 min grace)</p>
        </div>
        <span className={`status-pill ${networkIsFresh ? 'present' : 'neutral'}`}>
          {networkIsFresh ? 'Office connected' : 'No active office session'}
        </span>
      </div>
      <div className="employee-live-grid">
        <section className="employee-live-card">
          <span>Current time</span>
          <strong>{currentTime}</strong>
          <small>{record?.first_login ? `On duty since ${formatTime(record.first_login)}` : 'Waiting for authorized office Wi-Fi'}</small>
        </section>
        <section className="employee-live-card employee-live-duration">
          <span>Working for</span>
          <strong>{formatCompactDuration(liveSeconds)}</strong>
          <small>Updates automatically from network presence</small>
        </section>
        <section className="employee-network-card">
          <div className="employee-network-title">
            <Wifi size={20} />
            <div><strong>{networkIsFresh ? 'Office connected' : 'Office network not detected'}</strong><span>Automatic attendance status</span></div>
          </div>
          <p>
            {networkIsFresh
              ? 'Your registered device is confirmed on the authorized office network.'
              : 'Connect your registered device to the authorized office Wi-Fi. Attendance does not start from sign-in alone.'}
          </p>
          <div className="employee-network-details">
            <span><CalendarDays size={15} /> Clock-in {formatTime(record?.first_login)}</span>
            <span><LogOut size={15} /> Clock-out {record?.last_logout ? formatTime(record.last_logout) : 'Pending'}</span>
          </div>
        </section>
      </div>
      <section className="employee-auto-note">
        <Clock3 size={18} />
        <div>
          <strong>Automatic clock-in and clock-out</strong>
          <p>No manual action is required. The session closes after the configured disconnection grace period.</p>
        </div>
      </section>
      {record?.day_complete && (
        <section className="employee-day-complete">
          <strong>Day complete</strong>
          <p>Your attendance is closed for today. Reconnecting to office Wi-Fi will reopen the day and create a new session.</p>
        </section>
      )}
      <section className="employee-session-history">
        <div className="employee-session-history-header">
          <div>
            <strong>Today’s attendance history</strong>
            <span>Each Wi-Fi session is listed separately.</span>
          </div>
          <span>{record?.sessions?.length || 0} session(s)</span>
        </div>
        <div className="employee-session-list">
          {record?.sessions?.length ? record.sessions.map((session, index) => (
            <div className="employee-session-row" key={session.id}>
              <div>
                <span>Session {index + 1}</span>
                <strong>{formatTime(session.login_time)} – {formatTime(session.logout_time)}</strong>
              </div>
              <span>{formatCompactDuration(session.working_seconds)}</span>
              <span className="employee-session-reason">
                {session.end_reason
                  ? reasonLabels[session.end_reason] || session.end_reason
                  : session.is_closed ? 'Reason pending' : 'Active'}
                {session.reason_detail ? ` · ${session.reason_detail}` : ''}
              </span>
            </div>
          )) : (
            <p className="employee-session-empty">No attendance sessions yet today.</p>
          )}
        </div>
      </section>
      {pendingReasonSession && (
        <div className="reason-dialog-backdrop" role="presentation">
          <div className="reason-dialog" role="dialog" aria-modal="true" aria-labelledby="reason-dialog-title">
            <div className="reason-dialog-icon"><Wifi size={22} /></div>
            {promptStep === 'choice' && (
              <>
                <h2 id="reason-dialog-title">Office Wi-Fi disconnected</h2>
                <p>What happened? Choose a reason so your attendance history stays accurate.</p>
                <div className="reason-options">
                  {reasonOptions.map((option) => (
                    <button
                      type="button"
                      key={option.value}
                      disabled={submittingReason}
                      onClick={() => chooseReason(option.value)}
                    >
                      {option.label}
                    </button>
                  ))}
                </div>
              </>
            )}
            {promptStep === 'detail' && (
              <>
                <h2 id="reason-dialog-title">
                  {selectedReason === 'PERSONAL' ? 'Personal reason' : 'Other reason'}
                </h2>
                <p>Please type what happened.</p>
                <textarea
                  value={reasonDetail}
                  maxLength={255}
                  required
                  onChange={(event) => setReasonDetail(event.target.value)}
                />
                <div className="reason-dialog-actions">
                  <button type="button" className="secondary-button" onClick={() => setPromptStep('choice')}>Back</button>
                  <button
                    type="button"
                    className="primary-button"
                    disabled={submittingReason || !reasonDetail.trim()}
                    onClick={() => void submitReason(selectedReason, reasonDetail)}
                  >
                    Save reason
                  </button>
                </div>
              </>
            )}
            {promptStep === 'confirm' && (
              <>
                <h2 id="reason-dialog-title">Complete your day?</h2>
                <p>Confirming will clock you out. Reconnecting to office Wi-Fi will reopen the day and start another session.</p>
                <div className="reason-dialog-actions">
                  <button type="button" className="secondary-button" onClick={() => setPromptStep('choice')}>Go back</button>
                  <button
                    type="button"
                    className="primary-button"
                    disabled={submittingReason}
                    onClick={() => void submitReason('DAY_COMPLETE')}
                  >
                    Yes, complete my day
                  </button>
                </div>
              </>
            )}
            {reasonError && <div role="alert" className="alert error-alert">{reasonError}</div>}
          </div>
        </div>
      )}
    </div>
  )
}
