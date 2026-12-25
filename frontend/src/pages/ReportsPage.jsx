/**
 * Purpose: Page-level React view for ReportsPage.
 */

import { lazy, Suspense, useEffect, useState } from 'react'
import { Download } from 'lucide-react'
import { LoadingState, ErrorState } from '../components/Feedback'
import PanelHeader from '../components/PanelHeader'
import { reportsService } from '../services/attendance'
import { formatDate } from '../services/format'

const ReportChart = lazy(() => import('../components/AnalyticsCharts.jsx').then((module) => ({ default: module.ReportChart })))

export default function ReportsPage({ refreshKey }) {
  const [period, setPeriod] = useState('daily')
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  const [exporting, setExporting] = useState(false)
  const [exportError, setExportError] = useState('')
  const lateArrivals = data?.records.reduce(
    (total, row) => total + row.late_days,
    0,
  ) || 0

  useEffect(() => {
    let active = true
    reportsService.get(period).then(({ data: result }) => {
      if (active) {
        setData(result)
        setError('')
      }
    }).catch((requestError) => {
      if (active) setError(requestError.response?.data?.detail || requestError.message)
    })
    return () => { active = false }
  }, [period, refreshKey])

  async function exportReport() {
    setExporting(true)
    setExportError('')
    try {
      const { data: file } = await reportsService.download(period)
      const url = URL.createObjectURL(file)
      const link = document.createElement('a')
      link.href = url
      link.download = `attendance-${period}-report.csv`
      document.body.append(link)
      link.click()
      link.remove()
      URL.revokeObjectURL(url)
    } catch (requestError) {
      setExportError(requestError.response?.data?.detail || requestError.message)
    } finally {
      setExporting(false)
    }
  }

  return (
    <section className="panel report-panel">
      <PanelHeader
        title="Attendance reports"
        caption="View workforce attendance over time"
        action={(
          <div className="report-actions">
            <select aria-label="Report period" value={period} onChange={(event) => setPeriod(event.target.value)}>
              <option value="daily">Daily · 7 days</option>
              <option value="weekly">Weekly · 8 weeks</option>
              <option value="monthly">Monthly · 12 months</option>
            </select>
            <button className="secondary-button" onClick={exportReport} disabled={exporting || !data}>
              <Download size={14} /> {exporting ? 'Exporting…' : 'Export CSV'}
            </button>
          </div>
        )}
      />
      {exportError && <ErrorState message={exportError} />}
      {error ? <ErrorState message={error} /> : !data ? <LoadingState /> : (
        <>
          <div className="report-summary">
            <div><span>Active employees</span><strong>{data.active_employees}</strong></div>
            <div><span>Reporting period</span><strong>{formatDate(data.start_date)} – {formatDate(data.end_date)}</strong></div>
            <div><span>Late arrivals</span><strong>{lateArrivals}</strong></div>
          </div>
          <Suspense fallback={<LoadingState />}><ReportChart data={data.records} /></Suspense>
          <div className="table-scroll">
            <table>
              <thead><tr><th>Period</th><th>Present employee-days</th><th>Absent employee-days</th><th>Incomplete</th><th>Late arrivals</th><th>Working hours</th></tr></thead>
              <tbody>
                {data.records.map((row) => (
                  <tr key={row.label}>
                    <td>{row.label}</td>
                    <td>{row.present_days}</td>
                    <td>{row.absent_days}</td>
                    <td>{row.incomplete_days}</td>
                    <td>{row.late_days}</td>
                    <td>{(row.working_seconds / 3600).toFixed(1)} hrs</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </section>
  )
}
