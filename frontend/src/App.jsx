/**
 * Purpose: Role-aware application shell, page routing, dashboard refresh, and login/logout handling.
 */

import { useCallback, useEffect, useState } from 'react'
import { Activity, Monitor } from 'lucide-react'
import DashboardPage from './pages/DashboardPage'
import EmployeeDashboardPage from './pages/EmployeeDashboardPage'
import EmployeeAttendancePage from './pages/EmployeeAttendancePage'
import LoginPage from './pages/LoginPage'
import ManagementPage from './pages/ManagementPage'
import ProfilePage from './pages/ProfilePage'
import ReportsPage from './pages/ReportsPage'
import { EmptyState, LoadingState, Toast } from './components/Feedback'
import Sidebar from './components/Sidebar'
import Topbar from './components/Topbar'
import useAuth from './context/useAuth'
import { dashboardService, apiPaths } from './services/attendance'
import { pageLabels } from './services/format'
import './App.css'

export default function App() {
  const {
    authenticated,
    authLoading,
    profile,
    signIn,
    signUpAdmin,
    signOut,
    updateProfile,
    changePassword,
  } = useAuth()
  const [page, setPage] = useState('dashboard')
  const [dashboard, setDashboard] = useState(null)
  const [dashboardLoading, setDashboardLoading] = useState(false)
  const [dashboardError, setDashboardError] = useState('')
  const [toast, setToast] = useState(null)
  const [refreshKey, setRefreshKey] = useState(0)
  const [mobileNav, setMobileNav] = useState(false)

  const isEmployee = profile?.role === 'Employee'
  const currentPage = isEmployee
    ? ['myday', 'attendance', 'profile'].includes(page)
      ? page
      : 'myday'
    : page
  const dateLabel = new Intl.DateTimeFormat('en-IN', {
    weekday: 'long',
    month: 'long',
    day: 'numeric',
    year: 'numeric',
    timeZone: 'Asia/Kolkata',
  }).format(new Date())

  const notify = useCallback((message, type = 'success') => {
    setToast({ message, type })
  }, [])

  const closeToast = useCallback(() => setToast(null), [])

  const loadDashboard = useCallback(async () => {
    setDashboardLoading(true)
    setDashboardError('')
    try {
      const { data } = await dashboardService.get()
      setDashboard(data)
    } catch (error) {
      setDashboardError(error.response?.data?.detail || error.message)
    } finally {
      setDashboardLoading(false)
    }
  }, [])

  useEffect(() => {
    if (!authenticated || currentPage !== 'dashboard') return undefined
    const timeout = window.setTimeout(() => { void loadDashboard() }, 0)
    const interval = window.setInterval(() => { void loadDashboard() }, 60000)
    return () => {
      window.clearTimeout(timeout)
      window.clearInterval(interval)
    }
  }, [authenticated, currentPage, loadDashboard, refreshKey])

  async function handleLogin(username, password) {
    const loggedInProfile = await signIn(username, password)
    if (!loggedInProfile) throw new Error('Signed in, but the account profile could not be loaded.')
    const attendanceMessages = {
      attendance_confirmed: 'Office attendance started automatically.',
      outside_office: 'Office Wi-Fi was not detected; attendance did not start.',
      unregistered_device: 'This laptop is not registered to an employee.',
      device_mismatch: 'This laptop is registered to a different employee.',
      monitor_disabled: 'Local Wi-Fi monitoring is disabled.',
      monitor_error: 'Wi-Fi attendance could not be started. Contact your administrator.',
    }
    if (attendanceMessages[loggedInProfile.attendance_status]) {
      notify(
        attendanceMessages[loggedInProfile.attendance_status],
        loggedInProfile.attendance_status === 'attendance_confirmed'
          ? 'success'
          : 'error',
      )
    }
    setPage(loggedInProfile.role === 'Employee' ? 'myday' : 'dashboard')
  }

  async function handleAdminRegistration(
    username,
    email,
    password,
    confirmPassword,
  ) {
    await signUpAdmin(username, email, password, confirmPassword)
    await handleLogin(username, password)
  }

  async function handleLogout() {
    const warning = await signOut()
    setDashboard(null)
    setPage('dashboard')
    if (warning) notify(warning, 'error')
  }

  if (authLoading) return <main className="app-shell"><LoadingState /></main>
  if (!authenticated) return (
    <>
      <LoginPage
        onLogin={handleLogin}
        onRegisterAdmin={handleAdminRegistration}
      />
      <Toast toast={toast} onClose={closeToast} />
    </>
  )

  return (
    <div className="app-shell">
      {!isEmployee && (
        <Sidebar
          page={currentPage}
          profile={profile}
          mobileNav={mobileNav}
          onNavigate={(nextPage) => {
            setPage(nextPage)
            setMobileNav(false)
          }}
          onLogout={handleLogout}
          onClose={() => setMobileNav(false)}
        />
      )}
      <main className={isEmployee ? 'main-content employee-main-content' : 'main-content'}>
        <Topbar
          page={currentPage}
          profile={profile}
          dateLabel={dateLabel}
          onOpenNav={() => setMobileNav(true)}
          onProfile={() => setPage('profile')}
          onNavigate={(nextPage) => setPage(nextPage)}
          onLogout={handleLogout}
        />
        <div className="page-content">
          {!isEmployee && (
            <div className="page-heading">
              <div>
                <span className="page-overline">WORKFORCE OVERVIEW</span>
                <h1>{pageLabels[currentPage]}</h1>
                <p>
                  {currentPage === 'dashboard'
                    ? 'Here’s what’s happening across your team today.'
                    : `Monitor and manage your ${currentPage === 'events' ? 'network activity' : currentPage}.`}
                </p>
              </div>
              <button
                className="secondary-button refresh-button"
                onClick={() => currentPage === 'dashboard'
                  ? void loadDashboard()
                  : setRefreshKey((key) => key + 1)}
              >
                <Activity size={15} /> Refresh data
              </button>
            </div>
          )}
          {currentPage === 'dashboard' && (
            <DashboardPage
              data={dashboard}
              loading={dashboardLoading}
              error={dashboardError}
              onRetry={loadDashboard}
            />
          )}
          {isEmployee && currentPage === 'myday' && (
            <EmployeeDashboardPage
              profile={profile}
              refreshKey={refreshKey}
            />
          )}
          {isEmployee && currentPage === 'attendance' && (
            <EmployeeAttendancePage
              profile={profile}
              refreshKey={refreshKey}
            />
          )}
          {apiPaths[currentPage] && !isEmployee && (
            <ManagementPage
              key={currentPage}
              resource={currentPage}
              canManage={profile?.role === 'Admin' || profile?.role === 'Manager'}
              refreshKey={refreshKey}
              notify={notify}
            />
          )}
          {currentPage === 'reports' && <ReportsPage refreshKey={refreshKey} />}
          {currentPage === 'profile' && (
            <ProfilePage
              profile={profile}
              onUpdateProfile={updateProfile}
              onChangePassword={changePassword}
              notify={notify}
            />
          )}
          {!pageLabels[currentPage] && currentPage !== 'myday' && <EmptyState title="Page not found" />}
          {!isEmployee && (
            <footer className="page-footer">
              <span><Monitor size={14} /> HRM</span>
              <span><i className="live-dot" /> API connected · Asia/Kolkata</span>
            </footer>
          )}
        </div>
      </main>
      <Toast toast={toast} onClose={closeToast} />
    </div>
  )
}
