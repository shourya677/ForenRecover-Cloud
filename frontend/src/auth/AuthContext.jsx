import { IS_CLOUD_DEMO } from '../deployment.js'
import {
  useCallback,
  useEffect,
  useRef,
  useState,
} from 'react'

import {
  api,
  advanceSessionGeneration,
} from '../api/client.js'

import {
  hasPermission,
  isValidIdentity,
  SESSION_EXPIRED_EVENT,
} from './security.js'

import { AuthContext } from './context.js'

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [status, setStatus] = useState('checking')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  const operationRef = useRef(false)
  const revisionRef = useRef(0)

  const clearSession = useCallback((message = '') => {
    revisionRef.current += 1
    advanceSessionGeneration()

    setUser(null)
    setStatus('anonymous')
    setError(message)
  }, [])

  const verifySession = useCallback((signal) => {
    const revision = ++revisionRef.current

    const isCurrent = () =>
      !signal?.aborted &&
      revision === revisionRef.current

    return api.me(signal)
      .then((identity) => {
        if (!isCurrent()) return

        if (!isValidIdentity(identity)) {
          throw new Error(
            'Invalid identity returned by backend.',
          )
        }

        advanceSessionGeneration()

        setUser(identity)
        setStatus('authenticated')
      })
      .catch((requestError) => {
        if (!isCurrent()) return

        setUser(null)

        if (requestError.status === 401) {
          setStatus('anonymous')
        } else {
          setStatus('unavailable')
          setError(
            'Unable to verify your session. Check the backend and retry.',
          )
        }
      })
  }, [])

  const restoreSession = useCallback(() => {
    if (operationRef.current) return

    setStatus('checking')
    setUser(null)
    setError('')

    return verifySession()
  }, [verifySession])

  useEffect(() => {
    const controller = new AbortController()

    verifySession(controller.signal)

    return () => controller.abort()
  }, [verifySession])

  useEffect(() => {
    const expired = () => {
      clearSession(
        'Your session has expired or been revoked. Please sign in again.',
      )
    }

    window.addEventListener(
      SESSION_EXPIRED_EVENT,
      expired,
    )

    return () => {
      window.removeEventListener(
        SESSION_EXPIRED_EVENT,
        expired,
      )
    }
  }, [clearSession])

  const login = async (username, password) => {
    if (operationRef.current) return false

    operationRef.current = true

    const revision = ++revisionRef.current

    setBusy(true)
    setError('')

    try {
      const result = await api.login(
        username,
        password,
      )

      if (revision !== revisionRef.current) {
        return false
      }

      if (!isValidIdentity(result?.user)) {
        throw new Error(
          'Invalid authentication response.',
        )
      }

      // Confirm the browser actually received
      // and can use the session cookie.
      const identity = await api.me()

      if (revision !== revisionRef.current) {
        return false
      }

      if (
        !isValidIdentity(identity) ||
        identity.id !== result.user.id ||
        identity.role !== result.user.role
      ) {
        throw new Error(
          'Session verification failed.',
        )
      }

      advanceSessionGeneration()

      setUser(identity)
      setStatus('authenticated')

      return true
    } catch (requestError) {
      if (revision === revisionRef.current) {
        setUser(null)
        setStatus('anonymous')

        if (requestError.status === 429) {
          setError(
            'Too many login attempts. Wait 15 minutes before trying again.',
          )
        } else {
          setError(
            requestError.message ||
            'Unable to sign in.',
          )
        }
      }

      return false
    } finally {
      operationRef.current = false
      setBusy(false)
    }
  }

  const logout = async (allSessions = false) => {
    if (operationRef.current) return false

    operationRef.current = true

    setBusy(true)
    setError('')

    try {
      if (allSessions && !IS_CLOUD_DEMO) {
        await api.logoutAll()
      } else {
        await api.logout()
      }

      clearSession()

      return true
    } catch (requestError) {
      if (requestError.status === 401) {
        clearSession()
        return true
      }

      setError(
        'Logout could not be confirmed. Your server session may still be active. Retry when the backend is available.',
      )

      return false
    } finally {
      operationRef.current = false
      setBusy(false)
    }
  }

  const can = (permission) =>
    hasPermission(user?.role, permission)

  return (
    <AuthContext.Provider
      value={{
        user,
        status,
        busy,
        error,
        login,
        logout,
        can,
        restoreSession,
      }}
    >
      {children}
    </AuthContext.Provider>
  )
}
