/**
 * Purpose: Reusable React UI component for Topbar.
 */

import { Bell, CalendarDays, ChevronDown, ChevronRight, LogOut, Menu, Wifi } from 'lucide-react'
import { initials, pageLabels } from '../services/format'

export default function Topbar({
  page,
  profile,
  dateLabel,
  onOpenNav,
  onProfile,
  onNavigate,
  onLogout,
}) {
  const displayName = profile?.first_name
    ? `${profile.first_name} ${profile.last_name}`
    : profile?.username

  if (profile?.role === 'Employee') {
    const employeeName = profile.employee?.full_name || displayName
    const employeeId = profile.employee?.employee_id
    return (
      <header className="employee-topbar">
        <div className="employee-brand">
          <div className="brand-mark"><Wifi size={19} /></div>
          <div><strong>HRM</strong><span>EMPLOYEE WORKSPACE</span></div>
        </div>
        <nav className="employee-nav" aria-label="Employee navigation">
          <button className={page === 'myday' ? 'active' : ''} onClick={() => onNavigate('myday')}>My Day</button>
          <button className={page === 'attendance' ? 'active' : ''} onClick={() => onNavigate('attendance')}>Attendance</button>
          <button className={page === 'profile' ? 'active' : ''} onClick={() => onNavigate('profile')}>Profile</button>
        </nav>
        <div className="employee-topbar-actions">
          <button className="employee-account" onClick={onProfile}>
            <span><strong>{employeeName}</strong><small>{employeeId || profile.role}</small></span>
            <i>{initials(employeeName)}</i>
          </button>
          <button className="employee-logout icon-button" onClick={onLogout} aria-label="Sign out"><LogOut size={17} /></button>
        </div>
      </header>
    )
  }

  return (
    <header className="topbar">
      <button className="mobile-menu icon-button" onClick={onOpenNav} aria-label="Open navigation"><Menu size={20} /></button>
      <div className="breadcrumb">
        <span>Workspace</span>
        <ChevronRight size={15} />
        <strong>{pageLabels[page]}</strong>
      </div>
      <div className="topbar-actions">
        <div className="topbar-date"><CalendarDays size={15} />{dateLabel}</div>
        <button className="icon-button notification-button" aria-label="Notifications"><Bell size={18} /><i /></button>
        <span className="topbar-divider" />
        <button className="topbar-user" onClick={onProfile}>
          <span className="account-avatar small">{initials(displayName)}</span>
          <ChevronDown size={14} />
        </button>
      </div>
    </header>
  )
}
