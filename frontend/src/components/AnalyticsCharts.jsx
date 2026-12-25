/**
 * Purpose: Reusable React UI component for AnalyticsCharts.
 */

import {
  Area,
  AreaChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'

const chartColors = ['#4f46e5', '#0ea5e9', '#10b981', '#f59e0b', '#a855f7', '#f97316']

export function TrendChart({ data }) {
  return (
    <div className="chart-wrap">
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={data} margin={{ top: 8, right: 8, left: -22, bottom: 0 }}>
          <defs>
            <linearGradient id="trendFill" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#4f46e5" stopOpacity={0.18} />
              <stop offset="95%" stopColor="#4f46e5" stopOpacity={0} />
            </linearGradient>
          </defs>
          <CartesianGrid vertical={false} stroke="#edf0f5" />
          <XAxis dataKey="label" axisLine={false} tickLine={false} tick={{ fill: '#8992a3', fontSize: 12 }} />
          <YAxis allowDecimals={false} axisLine={false} tickLine={false} tick={{ fill: '#8992a3', fontSize: 12 }} />
          <Tooltip contentStyle={{ border: '1px solid #e9edf3', borderRadius: 10, boxShadow: '0 8px 25px #19274712' }} />
          <Area type="monotone" dataKey="present" name="Present" stroke="#4f46e5" strokeWidth={2.5} fill="url(#trendFill)" />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  )
}

export function DepartmentChart({ departments, total }) {
  return (
    <div className="department-chart">
      <div className="donut">
        <ResponsiveContainer width="100%" height="100%">
          <PieChart>
            <Pie data={departments} dataKey="total" nameKey="department" innerRadius={51} outerRadius={68} paddingAngle={3} stroke="none">
              {departments.map((item, index) => <Cell key={item.department} fill={chartColors[index % chartColors.length]} />)}
            </Pie>
            <Tooltip />
          </PieChart>
        </ResponsiveContainer>
        <div className="donut-center"><strong>{total}</strong><span>people</span></div>
      </div>
      <div className="legend">
        {departments.map((item, index) => (
          <div className="legend-item" key={item.department}>
            <span className="legend-label"><i style={{ background: chartColors[index % chartColors.length] }} />{item.department || 'Unassigned'}</span>
            <strong>{item.present}/{item.total}</strong>
          </div>
        ))}
      </div>
    </div>
  )
}

export function ReportChart({ data }) {
  return (
    <div className="chart-wrap report-chart">
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={data} margin={{ top: 12, right: 12, left: -20, bottom: 0 }}>
          <defs>
            <linearGradient id="reportFill" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#0ea5e9" stopOpacity={0.18} />
              <stop offset="95%" stopColor="#0ea5e9" stopOpacity={0} />
            </linearGradient>
          </defs>
          <CartesianGrid vertical={false} stroke="#edf0f5" />
          <XAxis dataKey="label" axisLine={false} tickLine={false} tick={{ fill: '#8992a3', fontSize: 12 }} />
          <YAxis allowDecimals={false} axisLine={false} tickLine={false} tick={{ fill: '#8992a3', fontSize: 12 }} />
          <Tooltip />
          <Area type="monotone" dataKey="present_days" name="Present days" stroke="#0ea5e9" strokeWidth={2.5} fill="url(#reportFill)" />
          <Area type="monotone" dataKey="late_days" name="Late arrivals" stroke="#f59e0b" strokeWidth={2} fill="none" />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  )
}
