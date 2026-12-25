/**
 * Purpose: Page-level React view for ProfilePage.
 */

import { useState } from 'react'
import { EmptyState, ErrorState, LoadingState } from '../components/Feedback'
import { initials } from '../services/format'

function errorMessage(error) {
  const details = error.response?.data
  if (typeof details === 'string') return details
  if (details && typeof details === 'object') {
    return Object.values(details).flat().join(' ')
  }
  return error.message || 'The request could not be completed.'
}

export default function ProfilePage({
  profile,
  loading,
  error,
  onUpdateProfile,
  onChangePassword,
  notify,
}) {
  const [profileForm, setProfileForm] = useState(() => ({
    first_name: profile?.first_name || '',
    last_name: profile?.last_name || '',
    email: profile?.email || '',
  }))
  const [passwordForm, setPasswordForm] = useState({
    current_password: '',
    new_password: '',
    confirm_password: '',
  })
  const [profileError, setProfileError] = useState('')
  const [passwordError, setPasswordError] = useState('')
  const [savingProfile, setSavingProfile] = useState(false)
  const [savingPassword, setSavingPassword] = useState(false)

  if (loading) return <LoadingState />
  if (error) return <ErrorState message={error} />
  if (!profile) return <EmptyState title="Profile unavailable" />
  const name = profile.first_name || profile.last_name
    ? `${profile.first_name} ${profile.last_name}`.trim()
    : profile.username
  const isEmployee = profile.role === 'Employee'

  async function submitPassword(event) {
    event.preventDefault()
    setSavingPassword(true)
    setPasswordError('')
    try {
      await onChangePassword(passwordForm)
      notify('Password changed. Sign in again with your new password.')
    } catch (requestError) {
      setPasswordError(errorMessage(requestError))
    } finally {
      setSavingPassword(false)
    }
  }

  const passwordFormMarkup = (
    <form className="profile-form" onSubmit={submitPassword}>
      <h3>Change password</h3>
      {passwordError && <div role="alert" className="alert error-alert">{passwordError}</div>}
      <label>Current password<input type="password" autoComplete="current-password" required value={passwordForm.current_password} onChange={(event) => setPasswordForm({ ...passwordForm, current_password: event.target.value })} /></label>
      <label>New password<input type="password" autoComplete="new-password" required value={passwordForm.new_password} onChange={(event) => setPasswordForm({ ...passwordForm, new_password: event.target.value })} /></label>
      <label>Confirm new password<input type="password" autoComplete="new-password" required value={passwordForm.confirm_password} onChange={(event) => setPasswordForm({ ...passwordForm, confirm_password: event.target.value })} /></label>
      <button className="primary-button" disabled={savingPassword}>{savingPassword ? 'Changing…' : 'Change password'}</button>
    </form>
  )

  return (
    <section className={`panel profile-panel ${isEmployee ? 'employee-profile-panel' : ''}`}>
      {isEmployee && (
        <div className="employee-profile-heading">
          <h1>My Profile</h1>
          <p>Your details on record. Ask your administrator to update employment information.</p>
        </div>
      )}
      {isEmployee ? (
        <>
          <div className="employee-profile-layout">
            <aside className="employee-profile-summary">
              <div className="profile-avatar">{initials(name)}</div>
              <div className="profile-name"><h2>{name}</h2><span className="role-pill">{profile.role}</span></div>
              <div className="employee-profile-id">
                <span>Employee ID</span>
                <strong>{profile.employee?.employee_id || '—'}</strong>
              </div>
              <span className={`status-pill ${profile.employee?.is_active ? 'present' : 'absent'}`}>
                {profile.employee?.is_active ? 'Active employee' : 'Inactive employee'}
              </span>
            </aside>
            <section className="employee-profile-details-card">
              <h3>Employment details</h3>
              <div className="profile-details employee-profile-details">
                <div><span>Mobile</span><strong>{profile.employee?.mobile_number || 'Not set'}</strong></div>
                <div><span>Email</span><strong>{profile.employee?.email || 'Not set'}</strong></div>
                <div><span>Department</span><strong>{profile.employee?.department || 'Not set'}</strong></div>
                <div><span>Designation</span><strong>{profile.employee?.designation || 'Not set'}</strong></div>
                <div><span>Username</span><strong>{profile.username}</strong></div>
              </div>
            </section>
          </div>
          <div className="employee-profile-secondary">
            <section className="employee-profile-devices">
              <h3>Registered devices</h3>
              {profile.employee?.devices.length ? (
                <div className="employee-device-list">
                  {profile.employee.devices.map((device) => (
                    <div className="employee-device" key={device.id}>
                      <strong>{device.device_name || device.device_type || 'Registered device'}</strong>
                      <span>{device.device_type || 'Device'} · Last seen {device.last_seen_at ? new Date(device.last_seen_at).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata' }) : 'Never'}</span>
                    </div>
                  ))}
                </div>
              ) : <p className="employee-device-empty">No active devices are registered.</p>}
            </section>
            {passwordFormMarkup}
          </div>
        </>
      ) : (
        <>
          <div className="profile-avatar">{initials(name)}</div>
          <div className="profile-name"><h2>{name}</h2><span className="role-pill">{profile.role}</span></div>
          <div className="profile-details">
            <div><span>Username</span><strong>{profile.username}</strong></div>
            <div><span>Email</span><strong>{profile.email || 'Not set'}</strong></div>
            <div><span>Access role</span><strong>{profile.role}</strong></div>
          </div>
          <div className="profile-forms">
          <form
            className="profile-form"
            onSubmit={async (event) => {
              event.preventDefault()
              setSavingProfile(true)
              setProfileError('')
              try {
                await onUpdateProfile(profileForm)
                notify('Profile updated')
              } catch (requestError) {
                setProfileError(errorMessage(requestError))
              } finally {
                setSavingProfile(false)
              }
            }}
          >
            <h3>Edit profile</h3>
            {profileError && <div role="alert" className="alert error-alert">{profileError}</div>}
            <label>First name<input value={profileForm.first_name} onChange={(event) => setProfileForm({ ...profileForm, first_name: event.target.value })} maxLength="150" /></label>
            <label>Last name<input value={profileForm.last_name} onChange={(event) => setProfileForm({ ...profileForm, last_name: event.target.value })} maxLength="150" /></label>
            <label>Email<input type="email" value={profileForm.email} onChange={(event) => setProfileForm({ ...profileForm, email: event.target.value })} maxLength="254" /></label>
            <button className="primary-button" disabled={savingProfile}>{savingProfile ? 'Saving…' : 'Save profile'}</button>
          </form>
            {passwordFormMarkup}
          </div>
        </>
      )}
    </section>
  )
}
