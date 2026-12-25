/**
 * Purpose: Reusable React UI component for Feedback.
 */

import { Activity, X } from 'lucide-react'
import { useEffect } from 'react'

export function LoadingState() {
  return <div className="loading-state"><span className="spinner" /> Loading live data…</div>
}

export function ErrorState({ message, onRetry }) {
  return (
    <div className="error-state">
      <strong>Couldn't load this data</strong>
      <span>{message}</span>
      {onRetry && <button className="secondary-button" onClick={onRetry}>Try again</button>}
    </div>
  )
}

export function EmptyState({ title }) {
  return <div className="empty-state"><Activity size={19} /><span>{title}</span></div>
}

export function Toast({ toast, onClose }) {
  useEffect(() => {
    if (!toast) return undefined
    const timeout = window.setTimeout(onClose, 3600)
    return () => window.clearTimeout(timeout)
  }, [toast, onClose])

  if (!toast) return null
  return (
    <div role={toast.type === 'error' ? 'alert' : 'status'} className={`toast ${toast.type}`}>
      <span>{toast.message}</span>
      <button onClick={onClose} aria-label="Dismiss notification"><X size={16} /></button>
    </div>
  )
}
