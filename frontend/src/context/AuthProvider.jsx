/**
 * Purpose: Loads profile data and exposes login, logout, profile, and password actions.
 */

import { useCallback, useEffect, useMemo, useState } from 'react'
import api, {
  clearTokens,
  isAuthenticated,
  login,
  registerAdmin,
} from '../services/api'
import { workspaceService } from '../services/attendance'
import AuthContext from './AuthContext'

export default function AuthProvider({ children }) {
  const [authenticated, setAuthenticated] = useState(isAuthenticated)
  const [authLoading, setAuthLoading] = useState(isAuthenticated)
  const [profile, setProfile] = useState(null)

  const loadIdentity = useCallback(async () => {
    try {
      const profileResult = await workspaceService.getProfile()
      setProfile(profileResult.data)
      setAuthenticated(true)
      return profileResult.data
    } catch {
      clearTokens()
      setAuthenticated(false)
      setProfile(null)
      return null
    } finally {
      setAuthLoading(false)
    }
  }, [])

  useEffect(() => {
    const onUnauthorized = () => {
      setAuthenticated(false)
      setProfile(null)
      setAuthLoading(false)
    }
    window.addEventListener('attendance:unauthorized', onUnauthorized)
    const timeout = window.setTimeout(() => {
      if (isAuthenticated()) void loadIdentity()
      else setAuthLoading(false)
    }, 0)
    return () => {
      window.clearTimeout(timeout)
      window.removeEventListener('attendance:unauthorized', onUnauthorized)
    }
  }, [loadIdentity])

  const signIn = useCallback(async (username, password) => {
    const loginResult = await login(username, password)
    const profileResult = await loadIdentity()
    if (profileResult) {
      return {
        ...profileResult,
        attendance_status: loginResult.attendance_status,
      }
    }
    return profileResult
  }, [loadIdentity])

  const signUpAdmin = useCallback(async (
    username,
    email,
    password,
    confirmPassword,
  ) => registerAdmin(username, email, password, confirmPassword), [])

  const signOut = useCallback(async () => {
    let warning = ''
    const refresh = sessionStorage.getItem('attendance.refresh')
    if (refresh) {
      try {
        await api.post('/logout/', { refresh })
      } catch (error) {
        warning = error.response?.data?.detail || 'Session could not be revoked on the server; local tokens were cleared.'
      }
    }
    clearTokens()
    setAuthenticated(false)
    setProfile(null)
    return warning
  }, [])

  const updateProfile = useCallback(async (updates) => {
    const { data } = await api.patch('/profile/', updates)
    setProfile(data)
    return data
  }, [])

  const changePassword = useCallback(async (passwords) => {
    await api.post('/password/change/', passwords)
    clearTokens()
    setAuthenticated(false)
    setProfile(null)
  }, [])

  const value = useMemo(() => ({
    authenticated,
    authLoading,
    profile,
    signIn,
    signUpAdmin,
    signOut,
    updateProfile,
    changePassword,
  }), [
    authenticated,
    authLoading,
    profile,
    signIn,
    signUpAdmin,
    signOut,
    updateProfile,
    changePassword,
  ])

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
