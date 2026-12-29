import { useCallback, useState } from 'react'
import { Upload, Fingerprint, Search } from 'lucide-react'
import { api } from '../api/client'
import { useAuth } from '../auth/useAuth.js'
import useApiData from '../hooks/useApiData'

const MAX_FILE_SIZE = 50 * 1024 * 1024

function EvidenceList({ investigation, refreshKey, onChanged }) {
  const { user, can } = useAuth()
  const canAcquire = can('evidence:acquire')
  const canVerify = can('evidence:verify')
  const loader = useCallback(
    (signal) => api.evidence(investigation.id, signal),
    [investigation.id],
  )

  const query = useApiData(loader, refreshKey)

  const [search, setSearch] = useState('')
  const [selectedId, setSelectedId] = useState('')
  const [showUpload, setShowUpload] = useState(false)
  const [file, setFile] = useState(null)
  const actor = user?.username || ''
  const [source, setSource] = useState('Synthetic laboratory')
  const verificationActor = user?.username || ''
  const [verification, setVerification] = useState(null)
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')

  const evidence = query.data || []

  const selected = evidence.find(
    (item) => item.id === selectedId,
  )

  const filtered = evidence.filter((item) =>
    [
      item.original_name,
      item.id,
      item.sha256,
      item.source,
      item.acquired_by,
    ].some((value) =>
      String(value || '').toLowerCase()
        .includes(search.trim().toLowerCase()),
    ),
  )

  async function uploadEvidence(event) {
    event.preventDefault()

    if (busy || !canAcquire) return

    setError('')
    setMessage('')

    if (!file || !actor.trim() || !source.trim()) {
      setError('File, acquisition actor and source are required.')
      return
    }

    if (file.size === 0 || file.size > MAX_FILE_SIZE) {
      setError('Select a non-empty file of at most 50 MiB.')
      return
    }

    if (investigation.status === 'CLOSED') {
      setError('Evidence cannot be acquired for a closed case.')
      return
    }

    setBusy(true)

    try {
      const result = await api.acquireEvidence(
        investigation.id,
        file,
        actor.trim(),
        source.trim(),
      )

      setSelectedId(result.id)
      setVerification(null)
      setFile(null)
      setShowUpload(false)
      setSearch('')
      setMessage('Evidence acquired and recorded successfully.')

      query.reload()
      onChanged?.()
    } catch (requestError) {
      setError(requestError.message)
    } finally {
      setBusy(false)
    }
  }

  async function verifyEvidence(event) {
    event.preventDefault()

    if (!selected || busy || !canVerify) return

    if (!verificationActor.trim()) {
      setError('Verification actor is required.')
      return
    }

    setBusy(true)
    setError('')
    setMessage('')
    setVerification(null)

    try {
      const result = await api.verifyEvidence(
        selected.id,
        verificationActor.trim(),
      )

      setVerification(result)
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
          <h2>{investigation.title}</h2>
          <p className="muted">{investigation.status}</p>
        </div>

        {canAcquire && (
          <button
            className="primary-button"
            disabled={busy || investigation.status === 'CLOSED'}
            onClick={() => setShowUpload((value) => !value)}
          >
            <Upload size={17} />
            {showUpload ? 'Cancel' : 'Acquire evidence'}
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

      {!canAcquire && !canVerify && (
        <p className="muted" role="status">
          Read-only access: acquisition and evidence verification are restricted.
        </p>
      )}

      {canAcquire && showUpload && (
        <form className="panel module-form" onSubmit={uploadEvidence}>
          <h3>Acquire digital evidence</h3>

          <label>
            Evidence file
            <input
              type="file"
              required
              disabled={busy}
              onChange={(event) =>
                setFile(event.target.files?.[0] || null)}
            />
          </label>

          <label>
            Acquired by
            <input
              required
              maxLength={255}
              value={actor}
              readOnly
            />
          </label>

          <label>
            Evidence source
            <input
              required
              maxLength={255}
              value={source}
              disabled={busy}
              onChange={(event) => setSource(event.target.value)}
            />
          </label>

          <p className="muted">
            Maximum file size: 50 MiB. Acquisition stores the
            evidence, calculates its SHA-256 hash and creates a
            custody record. Use synthetic files only.
          </p>

          <button className="primary-button" disabled={busy}>
            {busy ? 'Acquiring...' : 'Submit evidence'}
          </button>
        </form>
      )}

      {query.loading && (
        <div className="loading-state" role="status">
          Loading evidence...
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
            <div className="metric-card">
              <span className="muted">Evidence items</span>
              <strong className="metric-value">
                {evidence.length}
              </strong>
            </div>

            <div className="metric-card">
              <span className="muted">Integrity algorithm</span>
              <strong className="metric-value">SHA-256</strong>
            </div>
          </div>

          <section className="panel">
            <div className="filter-bar">
              <div className="search-field">
                <Search size={17} />
                <input
                  aria-label="Search evidence"
                  placeholder="Search filename, hash or source..."
                  value={search}
                  onChange={(event) =>
                    setSearch(event.target.value)}
                />
              </div>
            </div>

            <div className="table-scroll">
              <table>
                <thead>
                  <tr>
                    <th>Filename</th>
                    <th>Size</th>
                    <th>Source</th>
                    <th>SHA-256 prefix</th>
                    <th>Action</th>
                  </tr>
                </thead>

                <tbody>
                  {filtered.map((item) => (
                    <tr key={item.id}>
                      <td>
                        <div className="inline-item">
                          <Fingerprint size={17} />
                          {item.original_name}
                        </div>
                      </td>

                      <td>{item.size_bytes} B</td>
                      <td>{item.source}</td>

                      <td className="mono">
                        {item.sha256.slice(0, 12)}...
                      </td>

                      <td>
                        <button
                          className="text-button"
                          disabled={busy}
                          onClick={() => {
                            setSelectedId(item.id)
                            setVerification(null)
                            setError('')
                          }}
                        >
                          View details
                        </button>
                      </td>
                    </tr>
                  ))}

                  {!filtered.length && (
                    <tr>
                      <td colSpan={5}>No matching evidence.</td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </section>

          {selected && (
            <section className="panel">
              <div className="panel-heading panel-heading-row">
                <h3>Evidence details</h3>

                <button
                  className="text-button"
                  disabled={busy}
                  onClick={() => {
                    setSelectedId('')
                    setVerification(null)
                  }}
                >
                  Close details
                </button>
              </div>

              <dl className="detail-grid">
                <dt>Evidence ID</dt>
                <dd className="hash-value">{selected.id}</dd>

                <dt>Filename</dt>
                <dd>{selected.original_name}</dd>

                <dt>SHA-256</dt>
                <dd className="hash-value">{selected.sha256}</dd>

                <dt>Size</dt>
                <dd>{selected.size_bytes} bytes</dd>

                <dt>Source</dt>
                <dd>{selected.source}</dd>

                <dt>Acquired by</dt>
                <dd>{selected.acquired_by}</dd>

                <dt>Acquisition time</dt>
                <dd>
                  {new Date(selected.acquired_at).toLocaleString()}
                </dd>
              </dl>

              {canVerify && (
              <form
                className="module-form verification-form"
                onSubmit={verifyEvidence}
              >
                <label>
                  Verification actor
                  <input
                    required
                    maxLength={255}
                    value={verificationActor}
                    readOnly
                  />
                </label>

                <p className="muted">
                  Integrity verification recalculates the file
                  hash and appends a custody record.
                </p>

                <button className="primary-button" disabled={busy}>
                  {busy ? 'Processing...' : 'Verify integrity'}
                </button>
              </form>
              )}

              {canVerify && verification && (
                <div
                  className={
                    verification.valid
                      ? 'success-notice'
                      : 'error-panel'
                  }
                  role="status"
                >
                  <div>
                    <strong>{verification.status}</strong>

                    <dl className="detail-grid">
                      <dt>Expected hash</dt>
                      <dd className="hash-value">
                        {verification.expected_sha256}
                      </dd>

                      <dt>Actual hash</dt>
                      <dd className="hash-value">
                        {verification.actual_sha256 || 'Unavailable'}
                      </dd>

                      <dt>Expected size</dt>
                      <dd>{verification.expected_size} bytes</dd>

                      <dt>Actual size</dt>
                      <dd>
                        {verification.actual_size ?? 'Unavailable'}
                      </dd>
                    </dl>
                  </div>
                </div>
              )}
            </section>
          )}
        </>
      )}
    </div>
  )
}

export default function EvidenceVault({
  refreshKey,
  onChanged,
}) {
  const query = useApiData(api.cases, refreshKey)
  const [caseId, setCaseId] = useState('')

  const cases = query.data || []

  const selected = cases.find(
    (item) => item.id === caseId,
  ) || cases[0]

  return (
    <div className="module-page">
      <section className="panel module-form">
        <h3>Select investigation</h3>

        {query.loading && <p>Loading investigations...</p>}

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

        {query.data && !cases.length && (
          <p>No investigations available.</p>
        )}

        {selected && (
          <select
            aria-label="Select investigation"
            value={selected.id}
            onChange={(event) => setCaseId(event.target.value)}
          >
            {cases.map((item) => (
              <option key={item.id} value={item.id}>
                {item.title}
              </option>
            ))}
          </select>
        )}
      </section>

      {selected && (
        <EvidenceList
          key={selected.id}
          investigation={selected}
          refreshKey={refreshKey}
          onChanged={onChanged}
        />
      )}
    </div>
  )
}
