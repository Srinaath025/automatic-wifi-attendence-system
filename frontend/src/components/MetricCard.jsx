/**
 * Purpose: Reusable React UI component for MetricCard.
 */

export default function MetricCard({
  icon: Icon,
  label,
  value,
  footnote,
  tone = 'blue',
  className = '',
}) {
  return (
    <article className={`metric-card ${className}`.trim()}>
      <div className={`metric-icon ${tone}`}><Icon size={19} /></div>
      <div className="metric-label">{label}</div>
      <div className="metric-value">{value ?? '—'}</div>
      <div className="metric-footnote">{footnote}</div>
    </article>
  )
}
