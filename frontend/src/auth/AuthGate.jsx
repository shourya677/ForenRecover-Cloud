import { IS_CLOUD_DEMO } from '../deployment.js'
import {
  LoaderCircle,
  AlertCircle,
  LogOut,
  ShieldCheck,
} from 'lucide-react'

import { useAuth } from './useAuth.js'

import Login from '../pages/Login.jsx'
import App from '../App.jsx'

export default function AuthGate() {
  const {
    user,
    status,
    busy,
    error,
    logout,
    restoreSession,
  } = useAuth()

  if (status === 'checking') {
    return (
      <main className="auth-screen">
        <div
          className="auth-session-status"
          role="status"
        >
          <LoaderCircle
            size={38}
            className="spinning"
          />

          <h2>Verifying session</h2>

          <p>Checking authentication status...</p>
        </div>
      </main>
    )
  }

  if (status === 'unavailable') {
    return (
      <main className="auth-screen">
        <div
          className="auth-session-status"
          role="alert"
        >
          <AlertCircle size={38} />

          <h2>Backend unavailable</h2>

          <p>{error}</p>

          <button
            className="secondary-button"
            onClick={() => restoreSession()}
          >
            Retry connection
          </button>
        </div>
      </main>
    )
  }

  if (status !== 'authenticated' || !user) {
    return <Login />
  }

  return (
    <>
      <div className="auth-account-bar">
        <ShieldCheck size={18} />

        <strong>{user.username}</strong>

        <span className="auth-account-role">
          {user.role}
        </span>

        <button
          className="secondary-button"
          disabled={busy}
          onClick={() => logout(false)}
        >
          <LogOut size={15} />
          Logout
        </button>

        {!IS_CLOUD_DEMO && (
<button
          className="secondary-button"
          disabled={busy}
          onClick={() => {
            if (
              window.confirm(
                'Revoke all your active sessions?',
              )
            ) {
              logout(true)
            }
          }}
        >
          Logout all sessions
        </button>
)}

        {error && (
          <div className="auth-error" role="alert">
            {error}
          </div>
        )}
      </div>

      <App key={user.id} />
    </>
  )
}
