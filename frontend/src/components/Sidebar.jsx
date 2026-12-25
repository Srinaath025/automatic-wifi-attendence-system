/**
 * Purpose: Reusable React UI component for Sidebar.
 */

import {
  BarChart3, CalendarDays, ChevronDown,
  LayoutDashboard, LogOut, Users, Wifi, X,
} from 'lucide-react'
import { initials } from '../services/format'

const navGroups = [
  { label: 'OVERVIEW', links: [{ id: 'dashboard', name: 'Dashboard', icon: LayoutDashboard }] },
  {
    label: 'WORKFORCE',
    links: [
      { id: 'employees', name: 'Employees', icon: Users },
      { id: 'attendance', name: 'Attendance', icon: CalendarDays },
    ],
  },
  { label: 'INSIGHTS', links: [{ id: 'reports', name: 'Reports', icon: BarChart3 }] },
]

export default function Sidebar({
  page,
  profile,
  mobileNav,
  onNavigate,
  onLogout,
  onClose,
}) {
  const isEmployee = profile?.role === 'Employee'
  const groups = isEmployee
    ? [{
        label: 'MY WORK',
        links: navGroups[1].links.filter(({ id }) => id === 'attendance'),
      }]
    : navGroups

  return (
    <>
      <aside className={`sidebar ${mobileNav ? 'sidebar-open' : ''}`}>
        <div className="brand">
          <div className="brand-mark"><Wifi size={20} /></div>
          <div><strong>Orbit</strong><span>ATTENDANCE</span></div>
          <button className="mobile-close icon-button" onClick={onClose} aria-label="Close navigation"><X size={18} /></button>
        </div>
        <nav className="main-nav" aria-label="Main navigation">
          {groups.map((group) => (
            <div className="nav-group" key={group.label}>
              <div className="nav-label">{group.label}</div>
              {group.links.map(({ id, name, icon: Icon }) => (
                <button
                  key={id}
                  className={`nav-link ${page === id ? 'active' : ''}`}
                  onClick={() => onNavigate(id)}
                >
                  <Icon size={17} />
                  <span>{name}</span>
                  {id === 'events' && <i className="nav-live" />}
                </button>
              ))}
            </div>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <button className={`account-card ${page === 'profile' ? 'account-active' : ''}`} onClick={() => onNavigate('profile')}>
            <span className="account-avatar">{initials(profile?.first_name ? `${profile.first_name} ${profile.last_name}` : profile?.username)}</span>
            <span className="account-text">
              <strong>{profile?.first_name ? `${profile.first_name} ${profile.last_name}`.trim() : profile?.username || 'Account'}</strong>
              <small>{profile?.email || profile?.role}</small>
            </span>
            <ChevronDown size={15} />
          </button>
          <button className="logout-link" onClick={onLogout}><LogOut size={15} /> Sign out</button>
        </div>
      </aside>
      {mobileNav && <button className="nav-scrim" aria-label="Close navigation" onClick={onClose} />}
    </>
  )
}
