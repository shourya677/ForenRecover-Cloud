import { useState } from 'react'
import { Plus, FolderOpen, Search } from 'lucide-react'
import { api } from '../api/client'
import { useAuth } from '../auth/useAuth.js'
import useApiData from '../hooks/useApiData'

const initialForm = {
  title: '',
  description: '',
}

export default function CaseManagement({
  refreshKey,
  onChanged,
}) {
  const { user, can } = useAuth()
  const canCreate = can('case:create')
  const canUpdate = can('case:update')

  const query = useApiData(api.cases, refreshKey)

  const [search, setSearch] = useState('')
  const [filter, setFilter] = useState('ALL')
  const [selectedId, setSelectedId] = useState('')
  const [showForm, setShowForm] = useState(false)
  const [form, setForm] = useState(initialForm)
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')

  const cases = query.data || []

  const selected = cases.find(
    (item) => item.id === selectedId,
  )

  const filtered = cases.filter((item) => {
    const term = search.trim().toLowerCase()

    const matches = [
      item.id,
      item.title,
      item.investigator,
      item.description,
    ].some((value) =>
      String(value || '').toLowerCase().includes(term),
    )

    return matches &&
      (filter === 'ALL' || item.status === filter)
  })

  function updateField(field, value) {
    setForm((previous) => ({
      ...previous,
      [field]: value,
    }))
  }

  async function createCase(event) {
    event.preventDefault()

    if (busy || !canCreate) return

    if (!form.title.trim() || !user?.username) {
      setError('Title and authenticated investigator are required.')
      return
    }

    setBusy(true)
    setError('')
    setMessage('')

    try {
      const created = await api.createCase({
        title: form.title.trim(),
        investigator: user.username,
        description: form.description.trim(),
      })

      setForm(initialForm)
      setShowForm(false)
      setSelectedId(created.id)
      setFilter('ALL')
      setSearch('')
      setMessage('Investigation created successfully.')

      query.reload()
      onChanged?.()
    } catch (requestError) {
      setError(requestError.message)
    } finally {
      setBusy(false)
    }
  }

  async function updateStatus(item, status) {
    if (busy || !canUpdate) return

    if (!window.confirm(
      `Change investigation status to ${status}?`,
    )) return

    setBusy(true)
    setError('')
    setMessage('')

    try {
      await api.updateCaseStatus(item.id, status)

      setMessage(`Investigation status updated to ${status}.`)

      query.reload()
      onChanged?.()
    } catch (requestError) {
      setError(requestError.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="module-page">
      <div className="section-intro">
        <div>
          <span className="eyebrow">Investigation workspace</span>
          <h2>Forensic investigations</h2>
        </div>

        {canCreate && (
          <button
            className="primary-button"
            disabled={busy}
            onClick={() => setShowForm((value) => !value)}
          >
            <Plus size={17} />
            {showForm ? 'Cancel' : 'Create case'}
          </button>
        )}
      </div>

      {error && (
        <div className="error-panel" role="alert">{error}</div>
      )}

      {message && (
        <div className="success-notice" role="status">
          {message}
        </div>
      )}

      {!canCreate && !canUpdate && (
        <p className="muted" role="status">
          Read-only access: investigation changes are restricted.
        </p>
      )}

      {canCreate && showForm && (
        <form className="panel module-form" onSubmit={createCase}>
          <h3>Create investigation</h3>

          <label>
            Case title
            <input
              required
              maxLength={255}
              value={form.title}
              disabled={busy}
              onChange={(event) =>
                updateField('title', event.target.value)}
            />
          </label>

          <label>
            Investigator
            <input
              required
              maxLength={255}
              value={user?.username || ''}
              readOnly
            />
          </label>

          <label>
            Description
            <textarea
              rows={4}
              maxLength={2000}
              value={form.description}
              disabled={busy}
              onChange={(event) =>
                updateField('description', event.target.value)}
            />
          </label>

          <p className="muted">
            Creating a case modifies the active database.
            Use synthetic laboratory data only.
          </p>

          <button className="primary-button" disabled={busy}>
            {busy ? 'Creating...' : 'Create investigation'}
          </button>
        </form>
      )}

      {query.loading && (
        <div className="loading-state" role="status">
          Loading investigations...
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
              ['Total cases', cases.length],
              ['Open', cases.filter(
                (item) => item.status === 'OPEN',
              ).length],
              ['Investigating', cases.filter(
                (item) => item.status === 'INVESTIGATING',
              ).length],
              ['Closed', cases.filter(
                (item) => item.status === 'CLOSED',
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
              <div className="search-field">
                <Search size={17} />
                <input
                  aria-label="Search investigations"
                  placeholder="Search investigations..."
                  value={search}
                  onChange={(event) =>
                    setSearch(event.target.value)}
                />
              </div>

              <select
                aria-label="Filter case status"
                value={filter}
                onChange={(event) =>
                  setFilter(event.target.value)}
              >
                <option value="ALL">All statuses</option>
                <option value="OPEN">Open</option>
                <option value="INVESTIGATING">Investigating</option>
                <option value="CLOSED">Closed</option>
              </select>
            </div>

            <div className="table-scroll">
              <table>
                <thead>
                  <tr>
                    <th>Investigation</th>
                    <th>Investigator</th>
                    <th>Evidence</th>
                    <th>Status</th>
                    <th>Action</th>
                  </tr>
                </thead>

                <tbody>
                  {filtered.map((item) => (
                    <tr key={item.id}>
                      <td>
                        <div className="inline-item">
                          <FolderOpen size={17} />
                          {item.title}
                        </div>
                      </td>
                      <td>{item.investigator}</td>
                      <td>{item.evidence_count}</td>
                      <td>
                        <span className={
                          `status-badge ${item.status.toLowerCase()}`
                        }>
                          {item.status}
                        </span>
                      </td>
                      <td>
                        <button
                          className="text-button"
                          onClick={() => setSelectedId(item.id)}
                        >
                          View details
                        </button>
                      </td>
                    </tr>
                  ))}

                  {!filtered.length && (
                    <tr>
                      <td colSpan={5}>
                        No matching investigations.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </section>

          {selected && (
            <section className="panel">
              <div className="panel-heading panel-heading-row">
                <h3>Investigation details</h3>

                <button
                  className="text-button"
                  onClick={() => setSelectedId('')}
                >
                  Close details
                </button>
              </div>

              <dl className="detail-grid">
                <dt>Case ID</dt>
                <dd className="hash-value">{selected.id}</dd>

                <dt>Title</dt>
                <dd>{selected.title}</dd>

                <dt>Investigator</dt>
                <dd>{selected.investigator}</dd>

                <dt>Description</dt>
                <dd>{selected.description || 'Not provided'}</dd>

                <dt>Status</dt>
                <dd>{selected.status}</dd>

                <dt>Evidence items</dt>
                <dd>{selected.evidence_count}</dd>

                <dt>Created</dt>
                <dd>{new Date(selected.created_at).toLocaleString()}</dd>

                <dt>Updated</dt>
                <dd>{new Date(selected.updated_at).toLocaleString()}</dd>
              </dl>

              <div className="action-row">
                {canUpdate && selected.status === 'OPEN' && (
                  <button
                    className="primary-button"
                    disabled={busy}
                    onClick={() =>
                      updateStatus(selected, 'INVESTIGATING')}
                  >
                    Start investigation
                  </button>
                )}

                {canUpdate && selected.status === 'INVESTIGATING' && (
                  <button
                    className="secondary-button"
                    disabled={busy}
                    onClick={() =>
                      updateStatus(selected, 'CLOSED')}
                  >
                    Close investigation
                  </button>
                )}

                {selected.status === 'CLOSED' && (
                  <p className="muted">
                    This investigation is closed.
                  </p>
                )}
              </div>
            </section>
          )}
        </>
      )}
    </div>
  )
}
