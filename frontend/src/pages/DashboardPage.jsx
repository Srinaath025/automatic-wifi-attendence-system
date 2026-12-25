/**
 * Purpose: Page-level React view for DashboardPage.
 */

import { lazy, Suspense } from 'react'
import { Check, Smartphone, Users, Wifi } from 'lucide-react'
import MetricCard from '../components/MetricCard'
import PanelHeader from '../components/PanelHeader'
import { EmptyState, ErrorState, LoadingState } from '../components/Feedback'
import { formatTime } from '../services/format'

const TrendChart = lazy(() => import('../components/AnalyticsCharts.jsx').then((module) => ({ default: module.TrendChart })))
const DepartmentChart = lazy(() => import('../components/AnalyticsCharts.jsx').then((module) => ({ default: module.DepartmentChart })))

export default function DashboardPage({ data, loading, error, onRetry }) {
  if (loading) return <LoadingState />
  if (error) return <ErrorState message={error} onRetry={onRetry} />
  if (!data) return <EmptyState title="No dashboard data" />

  const departments = data.departments || []
  const trend = (data.trend || []).map((item) => ({
    ...item,
    label: new Intl.DateTimeFormat('en-IN', {
      weekday: 'short',
      timeZone: 'Asia/Kolkata',
    }).format(new Date(`${item.date}T12:00:00+05:30`)),
  }))
  const activity = data.recent_activity || []

  return (
    <>
      <div className="metric-grid">
        <MetricCard icon={Users} label="Total employees" value={data.total_employees} footnote="Active workforce" tone="blue" />
        <MetricCard icon={Check} label="Present today" value={data.present_today} footnote={`${data.incomplete_today ?? 0} incomplete · ${data.absent_today ?? 0} absent`} tone="green" />
        <MetricCard icon={Wifi} label="Currently connected" value={data.currently_connected} footnote="Live active sessions" tone="violet" />
        <MetricCard icon={Smartphone} label="Registered devices" value={data.registered_devices} footnote={`${data.average_working_hours ?? 0}h avg. today`} tone="amber" />
      </div>
      <div className="dashboard-grid">
        <section className="panel trend-panel">
          <PanelHeader title="Attendance trend" caption="Daily attendance · last 7 days" />
          <Suspense fallback={<LoadingState />}><TrendChart data={trend} /></Suspense>
        </section>
        <section className="panel department-panel">
          <PanelHeader title="By department" caption="Attendance breakdown today" />
          {departments.length
            ? <Suspense fallback={<LoadingState />}><DepartmentChart departments={departments} total={data.total_employees} /></Suspense>
            : <EmptyState title="No department data" />}
        </section>
      </div>
      <section className="panel activity-panel">
        <PanelHeader
          title="Recent activity"
          caption="Latest device attendance events"
          action={<button className="text-button" type="button">Live updates <i className="live-dot" /></button>}
        />
        {activity.length ? (
          <div className="activity-list">
            {activity.map((item) => (
              <div className="activity-row" key={item.id}>
                <div className={`activity-icon ${item.event_type === 'CONNECTED' ? 'connected' : item.event_type === 'DISCONNECTED' ? 'disconnected' : ''}`}><Wifi size={16} /></div>
                <div className="activity-person"><strong>{item.employee}</strong><span>{item.employee_id || item.device}</span></div>
                <span className={`status-pill ${item.event_type === 'CONNECTED' ? 'present' : item.event_type === 'DISCONNECTED' ? 'absent' : 'neutral'}`}>{item.event_type.toLowerCase()}</span>
                <span className="activity-time">{formatTime(item.event_time)}</span>
              </div>
            ))}
          </div>
        ) : <EmptyState title="No recent activity" />}
      </section>
    </>
  )
}
