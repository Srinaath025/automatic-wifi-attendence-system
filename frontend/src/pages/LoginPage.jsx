/**
 * Purpose: Page-level React view for LoginPage.
 */

import { useState } from 'react'
import { ChevronRight, Eye, EyeOff, ShieldCheck, UserRound, Wifi } from 'lucide-react'

export default function LoginPage({ onLogin, onRegisterAdmin }) {
  const [portal, setPortal] = useState('employee')
  const [registration, setRegistration] = useState(false)
  const [identifier, setIdentifier] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function submit(event) {
    event.preventDefault()
    setError('')
    setBusy(true)
    try {
      if (registration) {
        await onRegisterAdmin(
          identifier,
          email,
          password,
          confirmPassword,
        )
      } else {
        await onLogin(identifier, password)
      }
    } catch (requestError) {
      const responseData = requestError.response?.data
      setError(
        responseData?.detail
          || responseData?.username?.[0]
          || responseData?.email?.[0]
          || responseData?.password?.[0]
          || responseData?.confirm_password?.[0]
          || requestError.message
          || 'Could not complete the request. Check your details and API connection.',
      )
    } finally {
      setBusy(false)
    }
  }

  return (
    <main className="login-page">
      <form
        className={`login-card${registration ? ' signup-card' : ''}`}
        onSubmit={submit}
      >
        <div className="login-brand">
          <div className="brand-mark"><Wifi size={22} /></div>
          <div><strong>HRM</strong><span>EMPLOYEE WORKSPACE</span></div>
        </div>
        <div className="login-tabs" role="tablist" aria-label="Sign-in portal">
          <button
            type="button"
            role="tab"
            aria-selected={portal === 'employee'}
            className={portal === 'employee' ? 'active' : ''}
            onClick={() => {
              setPortal('employee')
              setRegistration(false)
              setIdentifier('')
              setEmail('')
              setPassword('')
              setConfirmPassword('')
              setError('')
            }}
          >
            <UserRound size={17} /> Employee
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={portal === 'admin'}
            className={portal === 'admin' ? 'active' : ''}
            onClick={() => {
              setPortal('admin')
              setRegistration(false)
              setIdentifier('')
              setEmail('')
              setPassword('')
              setConfirmPassword('')
              setError('')
            }}
          >
            <ShieldCheck size={17} /> Admin
          </button>
        </div>
        {registration && (
          <button
            type="button"
            className="back-link"
            onClick={() => {
              setRegistration(false)
              setError('')
            }}
          >
            ← Back to sign in
          </button>
        )}
        <div className="eyebrow">
          {portal === 'employee'
            ? 'EMPLOYEE SIGN IN'
            : registration
              ? 'FIRST ADMIN REGISTRATION'
              : 'ADMIN SIGN IN'}
        </div>
        <h1>
          {portal === 'employee'
            ? 'Employee Sign In'
            : registration
              ? 'Create Admin Account'
              : 'Admin Sign In'}
        </h1>
        <p>
          {portal === 'employee'
            ? 'Clock in from the office network, track your attendance, and view your records.'
            : registration
              ? 'Create the first administrator account for this workspace.'
              : 'Manage employees, devices, attendance, and workforce reports.'}
        </p>
        {error && <div role="alert" className="alert error-alert">{error}</div>}
        <label htmlFor="identifier">
          {portal === 'employee' ? 'Mobile number' : 'Username'}
        </label>
        <input
          id="identifier"
          autoComplete={portal === 'employee' ? 'tel' : 'username'}
          inputMode={portal === 'employee' ? 'tel' : 'text'}
          required
          value={identifier}
          onChange={(event) => setIdentifier(event.target.value)}
        />
        {registration && (
          <>
            <label htmlFor="email">Email address</label>
            <input
              id="email"
              type="email"
              autoComplete="email"
              required
              value={email}
              onChange={(event) => setEmail(event.target.value)}
            />
          </>
        )}
        <label htmlFor="password">Password</label>
        <div className="password-field">
          <input id="password" type={showPassword ? 'text' : 'password'} autoComplete="current-password" required value={password} onChange={(event) => setPassword(event.target.value)} />
          <button type="button" onClick={() => setShowPassword((visible) => !visible)} aria-label={showPassword ? 'Hide password' : 'Show password'}>
            {showPassword ? <EyeOff size={16} /> : <Eye size={16} />}
          </button>
        </div>
        {registration && (
          <>
            <label htmlFor="confirm-password">Confirm password</label>
            <div className="password-field">
              <input
                id="confirm-password"
                type={showPassword ? 'text' : 'password'}
                autoComplete="new-password"
                required
                value={confirmPassword}
                onChange={(event) => setConfirmPassword(event.target.value)}
              />
            </div>
          </>
        )}
        <button className="primary-button login-button" disabled={busy}>
          {busy
            ? registration ? 'Creating account…' : 'Signing in…'
            : portal === 'employee'
              ? 'Sign In to My Workspace'
              : registration
                ? 'Create Admin Account'
                : 'Sign In to Admin Portal'}
          <ChevronRight size={17} />
        </button>
        {portal === 'admin' && !registration && (
          <button
            type="button"
            className="signup-link"
            onClick={() => {
              setRegistration(true)
              setError('')
            }}
          >
            Create the first admin account
          </button>
        )}
        <div className="login-note">
          <ShieldCheck size={15} />
          {portal === 'employee'
            ? 'Attendance starts only when your device is confirmed on the authorized office network.'
            : 'Protected by secure authentication and role-based access.'}
        </div>
      </form>
      <span className="login-footer">HRM · SECURE WORKSPACE</span>
    </main>
  )
}
