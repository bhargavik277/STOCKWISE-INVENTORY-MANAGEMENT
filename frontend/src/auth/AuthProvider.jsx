import { useCallback, useEffect, useMemo, useState } from 'react'
import {
  clearStoredToken,
  getMe,
  getStoredToken,
  loginRequest,
  setStoredToken,
} from '../lib/api.js'
import { AuthContext } from './authContext.js'

export default function AuthProvider({ children }) {
  const [state, setState] = useState(() =>
    getStoredToken()
      ? { status: 'loading', user: null }
      : { status: 'anonymous', user: null },
  )

  useEffect(() => {
    const handleUnauthorized = () => {
      clearStoredToken()
      setState({ status: 'anonymous', user: null })
    }

    window.addEventListener('stockwise:unauthorized', handleUnauthorized)

    const token = getStoredToken()
    if (!token) {
      return () => {
        window.removeEventListener('stockwise:unauthorized', handleUnauthorized)
      }
    }

    let cancelled = false
    getMe()
      .then((user) => {
        if (!cancelled) setState({ status: 'authenticated', user })
      })
      .catch(() => {
        if (!cancelled) {
          clearStoredToken()
          setState({ status: 'anonymous', user: null })
        }
      })

    return () => {
      cancelled = true
      window.removeEventListener('stockwise:unauthorized', handleUnauthorized)
    }
  }, [])

  const login = useCallback(async (email, password) => {
    const tokenResponse = await loginRequest(email, password)
    setStoredToken(tokenResponse.access_token)
    try {
      const user = await getMe()
      setState({ status: 'authenticated', user })
      return user
    } catch (error) {
      clearStoredToken()
      setState({ status: 'anonymous', user: null })
      throw error
    }
  }, [])

  const logout = useCallback(() => {
    clearStoredToken()
    setState({ status: 'anonymous', user: null })
  }, [])

  const value = useMemo(
    () => ({
      status: state.status,
      user: state.user,
      isAdmin: state.user?.role === 'ADMIN',
      login,
      logout,
    }),
    [state.status, state.user, login, logout],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
