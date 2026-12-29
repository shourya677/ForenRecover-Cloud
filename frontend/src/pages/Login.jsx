import { ENVIRONMENT_LABEL } from '../deployment.js'
import { useState } from 'react'

import {
  ShieldCheck,
  LockKeyhole,
  UserRound,
  Eye,
  EyeOff,
  ArrowRight,
  LoaderCircle,
  AlertCircle,
} from 'lucide-react'

import { useAuth } from '../auth/useAuth.js'

import '../styles/authentication.css'

export default function Login() {
  const { login, busy, error } = useAuth()

  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [visible, setVisible] = useState(false)

  async function submit(event) {
    event.preventDefault()

    if (busy || !username.trim() || !password) {
      return
    }

    const submittedPassword = password

    setPassword('')
    setVisible(false)

    await login(
      username.trim(),
      submittedPassword,
    )
  }

  return (
    <main className="auth-screen">
      <div className="auth-brand">
        <ShieldCheck size={38} />

        <div>
          <strong>ForenRecover</strong>
          <small>FORENSICS & RECOVERY</small>
        </div>
      </div>

      <section
        className="auth-card"
        aria-labelledby="login-heading"
      >
        <div className="auth-lock">
          <LockKeyhole size={30} />
        </div>

        <h1 id="login-heading">
          Secure sign in
        </h1>

        <p className="auth-subtitle">
          Access your investigation workspace
        </p>

        {error && (
          <div className="auth-error" role="alert">
            <AlertCircle size={19} />
            <span>{error}</span>
          </div>
        )}

        <form onSubmit={submit}>
          <label htmlFor="login-username">
            Username
          </label>

          <div className="auth-input">
            <UserRound size={19} />

            <input
              id="login-username"
              name="username"
              autoComplete="username"
              placeholder="Enter your username"
              value={username}
              onChange={(event) =>
                setUsername(event.target.value)
              }
              maxLength={128}
              disabled={busy}
              required
              autoFocus
            />
          </div>

          <label htmlFor="login-password">
            Password
          </label>

          <div className="auth-input">
            <LockKeyhole size={19} />

            <input
              id="login-password"
              name="password"
              type={visible ? 'text' : 'password'}
              autoComplete="current-password"
              placeholder="Enter your password"
              value={password}
              onChange={(event) =>
                setPassword(event.target.value)
              }
              maxLength={128}
              disabled={busy}
              required
            />

            <button
              type="button"
              className="auth-visibility"
              aria-label={
                visible
                  ? 'Hide password'
                  : 'Show password'
              }
              aria-pressed={visible}
              disabled={busy}
              onClick={() =>
                setVisible((value) => !value)
              }
            >
              {visible
                ? <EyeOff size={19} />
                : <Eye size={19} />}
            </button>
          </div>

          <button
            className="auth-submit"
            type="submit"
            disabled={
              busy ||
              !username.trim() ||
              !password
            }
          >
            {busy ? (
              <>
                <LoaderCircle
                  size={19}
                  className="spinning"
                />
                Signing in...
              </>
            ) : (
              <>
                Sign in securely
                <ArrowRight size={19} />
              </>
            )}
          </button>
        </form>

        <div className="auth-notice">
          <ShieldCheck size={17} />
          Authorized personnel only
        </div>
      </section>

      <footer className="auth-footer">
        ForenRecover v1.0.0 · {ENVIRONMENT_LABEL}
      </footer>
    </main>
  )
}
