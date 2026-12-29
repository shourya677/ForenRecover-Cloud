import { useState } from 'react'
import { api } from '../api/client'
import { useAuth } from '../auth/useAuth.js'
import useApiData from '../hooks/useApiData'

const roles = ['ADMIN', 'ANALYST', 'VIEWER']

const initialForm = {
  username: '',
  password: '',
  role: 'VIEWER',
}

export default function UserManagement({ refreshKey }) {
  const { can } = useAuth()

  if (!can('user:manage')) {
    return (
      <div className="error-panel" role="alert">
        Administrator permission required.
      </div>
    )
  }

  return <UserWorkspace refreshKey={refreshKey} />
}

function UserWorkspace({ refreshKey }) {
  const { user, can } = useAuth()
  const query = useApiData(api.users, refreshKey)

  const [form, setForm] = useState(initialForm)
  const [showForm, setShowForm] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  const [search, setSearch] = useState('')

  const users = query.data || []

  const activeAdmins = users.filter(
    (item) => item.role === 'ADMIN' && item.is_active,
  ).length

  const filtered = users.filter((item) =>
    `${item.username} ${item.role}`
      .toLowerCase()
      .includes(search.trim().toLowerCase()),
  )

  function updateField(field, value) {
    setForm((previous) => ({
      ...previous,
      [field]: value,
    }))
  }

  function isProtected(item) {
    return item.id === user.id || (
      item.role === 'ADMIN' &&
      item.is_active &&
      activeAdmins <= 1
    )
  }

  async function execute(operation, successMessage) {
    if (busy || !can('user:manage')) return

    setBusy(true)
    setError('')
    setMessage('')

    try {
      const result = await operation()
      setMessage(successMessage(result))
      query.reload()
    } catch (requestError) {
      setError(requestError.message)
    } finally {
      setBusy(false)
    }
  }

  async function createUser(event) {
    event.preventDefault()

    if (busy || !can('user:manage')) return

    const username = form.username.trim().toLowerCase()

    if (!/^[a-z0-9][a-z0-9_.-]{2,63}$/.test(username)) {
      setError('Invalid username. Use 3 to 64 valid characters.')
      return
    }

    if (
      form.password.length < 12 ||
      form.password.length > 128 ||
      !form.password.trim()
    ) {
      setError('Password must contain 12 to 128 characters.')
      return
    }

    if (!roles.includes(form.role)) {
      setError('Invalid account role.')
      return
    }

    const payload = {
      username,
      password: form.password,
      role: form.role,
    }

    setForm((previous) => ({
      ...previous,
      password: '',
    }))

    await execute(
      () => api.createUser(payload),
      (result) => {
        setForm(initialForm)
        setShowForm(false)
        return `Account ${result.username} created successfully.`
      },
    )
  }

  async function changeRole(item, role) {
    if (
      busy ||
      query.loading ||
      !can('user:manage') ||
      isProtected(item) ||
      !roles.includes(role) ||
      role === item.role
    ) return

    if (!window.confirm(
      `Change ${item.username} to ${role}? Existing sessions will be revoked.`,
    )) return

    await execute(
      () => api.updateUserRole(item.id, role),
      (result) =>
        `Role updated. Sessions revoked: ${result.sessions_revoked}.`,
    )
  }

  async function changeStatus(item) {
    if (
      busy ||
      query.loading ||
      !can('user:manage') ||
      isProtected(item)
    ) return

    const active = !item.is_active

    if (!window.confirm(
      `${active ? 'Activate' : 'Deactivate'} ${item.username}?`,
    )) return

    await execute(
      () => api.updateUserStatus(item.id, active),
      (result) =>
        `Status updated. Sessions revoked: ${result.sessions_revoked}.`,
    )
  }

  return (
    <div className="module-page">
      <div className="section-intro">
        <div>
          <span className="eyebrow">Administration</span>
          <h2>User management</h2>
          <p className="muted">
            Manage authorized laboratory personnel.
          </p>
        </div>

        <button
          className="primary-button"
          disabled={busy}
          onClick={() => {
            setShowForm(!showForm)
            setForm(initialForm)
          }}
        >
          {showForm ? 'Cancel' : 'Create user'}
        </button>
      </div>

      {error && (
        <div className="error-panel" role="alert">
          {error}
        </div>
      )}

      {message && (
        <div className="success-notice" role="status">
          {message}
        </div>
      )}

      {showForm && (
        <form className="panel module-form" onSubmit={createUser}>
          <h3>Create authorized account</h3>

          <label>
            Username
            <input
              required
              minLength={3}
              maxLength={64}
              autoComplete="off"
              disabled={busy}
              value={form.username}
              onChange={(event) =>
                updateField('username', event.target.value)}
            />
          </label>

          <label>
            Initial password
            <input
              required
              type="password"
              minLength={12}
              maxLength={128}
              autoComplete="new-password"
              disabled={busy}
              value={form.password}
              onChange={(event) =>
                updateField('password', event.target.value)}
            />
          </label>

          <label>
            Account role
            <select
              value={form.role}
              disabled={busy}
              onChange={(event) =>
                updateField('role', event.target.value)}
            >
              {roles.map((role) => (
                <option key={role}>{role}</option>
              ))}
            </select>
          </label>

          <p className="muted">
            VIEWER provides read-only access.
            Assign elevated permissions only when required.
          </p>

          <button className="primary-button" disabled={busy}>
            {busy ? 'Creating...' : 'Create account'}
          </button>
        </form>
      )}

      {query.loading && (
        <div className="loading-state" role="status">
          Loading user accounts...
        </div>
      )}

      {query.error && (
        <div className="error-panel" role="alert">
          {query.error}
          <button
            className="secondary-button"
            onClick={query.reload}
          >
            Retry
          </button>
        </div>
      )}

      {query.data && (
        <>
          <div className="module-stats">
            {[
              ['Total users', users.length],
              ['Active users', users.filter(
                (item) => item.is_active,
              ).length],
              ['Active administrators', activeAdmins],
              ['Inactive users', users.filter(
                (item) => !item.is_active,
              ).length],
            ].map(([label, value]) => (
              <div className="metric-card" key={label}>
                <span className="muted">{label}</span>
                <strong className="metric-value">{value}</strong>
              </div>
            ))}
          </div>

          <section className="panel">
            <div className="filter-bar">
              <input
                aria-label="Search user accounts"
                placeholder="Search username or role..."
                value={search}
                onChange={(event) =>
                  setSearch(event.target.value)}
              />
            </div>

            <div className="table-scroll">
              <table>
                <thead>
                  <tr>
                    <th>Username</th>
                    <th>Role</th>
                    <th>Status</th>
                    <th>Created</th>
                    <th>Action</th>
                  </tr>
                </thead>

                <tbody>
                  {filtered.map((item) => (
                    <tr key={item.id}>
                      <td>
                        {item.username}
                        {item.id === user.id && ' (You)'}
                      </td>

                      <td>
                        <select
                          aria-label={`Role for ${item.username}`}
                          value={item.role}
                          disabled={
                            busy ||
                            query.loading ||
                            Boolean(query.error) ||
                            isProtected(item)
                          }
                          onChange={(event) =>
                            changeRole(item, event.target.value)}
                        >
                          {roles.map((role) => (
                            <option key={role}>{role}</option>
                          ))}
                        </select>
                      </td>

                      <td>
                        {item.is_active ? 'ACTIVE' : 'INACTIVE'}
                      </td>

                      <td>
                        {new Date(item.created_at).toLocaleString()}
                      </td>

                      <td>
                        <button
                          className="secondary-button"
                          disabled={
                            busy ||
                            query.loading ||
                            Boolean(query.error) ||
                            isProtected(item)
                          }
                          onClick={() => changeStatus(item)}
                        >
                          {item.is_active ? 'Deactivate' : 'Activate'}
                        </button>
                      </td>
                    </tr>
                  ))}

                  {!filtered.length && (
                    <tr>
                      <td colSpan={5}>
                        No matching accounts.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </section>

          <p className="muted">
            Self-modification and removal of the last active
            administrator are prohibited.
            Account changes may revoke existing sessions.
          </p>
        </>
      )}
    </div>
  )
}
