import { useCallback, useState } from 'react'
import { Clock, Search, Activity } from 'lucide-react'
import { api } from '../api/client'
import { useAuth } from '../auth/useAuth.js'
import useApiData from '../hooks/useApiData'
import InvestigationSelector from '../components/common/InvestigationSelector'

const severities = [
  'INFO',
  'LOW',
  'MEDIUM',
  'HIGH',
  'CRITICAL',
]

function TimelineWorkspace({
  investigation,
  refreshKey,
  onChanged,
}) {
  const { user, can } = useAuth()
  const canExtract = can('timeline:extract')
  const [search, setSearch] = useState('')
  const [severity, setSeverity] = useState('ALL')
  const [windowInput, setWindowInput] = useState('300')
  const [windowSeconds, setWindowSeconds] = useState(300)
  const [showExtraction, setShowExtraction] = useState(false)
  const [evidenceId, setEvidenceId] = useState('')
  const actor = user?.username || ''
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')

  const timelineLoader = useCallback(
    (signal) => api.timeline(investigation.id, signal),
    [investigation.id],
  )

  const correlationLoader = useCallback(
    (signal) =>
      api.correlations(
        investigation.id,
        windowSeconds,
        signal,
      ),
    [investigation.id, windowSeconds],
  )

  const evidenceLoader = useCallback(
    (signal) => api.evidence(investigation.id, signal),
    [investigation.id],
  )

  const timeline = useApiData(timelineLoader, refreshKey)
  const correlations = useApiData(
    correlationLoader,
    refreshKey,
  )
  const evidence = useApiData(evidenceLoader, refreshKey)

  const events = timeline.data || []
  const associations = correlations.data || []

  const selectedEvidence =
    (evidence.data || []).find(
      (item) => item.id === evidenceId,
    ) || evidence.data?.[0]

  const filtered = events.filter((item) => {
    const term = search.trim().toLowerCase()

    return (
      (severity === 'ALL' || item.severity === severity) &&
      [
        item.event_type,
        item.source,
        item.description,
        item.id,
      ].some((value) =>
        String(value || '').toLowerCase().includes(term),
      )
    )
  })

  function applyWindow(event) {
    event.preventDefault()

    const value = Number(windowInput)

    if (
      !Number.isInteger(value) ||
      value < 1 ||
      value > 86400
    ) {
      setError(
        'Correlation window must be 1 to 86400 seconds.',
      )
      return
    }

    setError('')

    if (value === windowSeconds) {
      correlations.reload()
    } else {
      setWindowSeconds(value)
    }
  }

  async function extractTimeline(event) {
    event.preventDefault()

    if (busy || !canExtract) return

    if (!selectedEvidence || !actor.trim()) {
      setError('Evidence and extraction actor are required.')
      return
    }

    if (investigation.status === 'CLOSED') {
      setError('Cannot extract events for a closed case.')
      return
    }

    setBusy(true)
    setError('')
    setMessage('')

    try {
      const result = await api.extractTimeline(
        selectedEvidence.id,
        actor.trim(),
      )

      setMessage(
        `Parsed: ${result.parsed} | ` +
        `Inserted: ${result.inserted} | ` +
        `Duplicates: ${result.duplicates}`,
      )

      timeline.reload()
      correlations.reload()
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
          <p className="muted">
            Chronological reconstruction of forensic events
          </p>
        </div>

        {canExtract && (
          <button
            className="primary-button"
            disabled={busy || investigation.status === 'CLOSED'}
            onClick={() =>
              setShowExtraction((value) => !value)}
          >
            <Clock size={17} />
            {showExtraction ? 'Cancel' : 'Extract timeline'}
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

      {!canExtract && (
        <p className="muted" role="status">
          Read-only access: timeline extraction is restricted.
        </p>
      )}

      {canExtract && showExtraction && (
        <form
          className="panel module-form"
          onSubmit={extractTimeline}
        >
          <h3>Extract events from evidence</h3>

          {evidence.loading && <p>Loading evidence...</p>}

          {evidence.error && (
            <div className="error-panel" role="alert">
              {evidence.error}
              <button
                type="button"
                className="secondary-button"
                onClick={evidence.reload}
              >
                Retry
              </button>
            </div>
          )}

          <label>
            Evidence file
            <select
              required
              disabled={busy || !selectedEvidence}
              value={selectedEvidence?.id || ''}
              onChange={(event) =>
                setEvidenceId(event.target.value)}
            >
              {!selectedEvidence && (
                <option value="">No evidence available</option>
              )}

              {(evidence.data || []).map((item) => (
                <option key={item.id} value={item.id}>
                  {item.original_name}
                </option>
              ))}
            </select>
          </label>

          <label>
            Extraction actor
            <input
              required
              maxLength={255}
              value={actor}
              readOnly
            />
          </label>

          <p className="muted">
            Extraction supports structured JSON, JSONL and CSV
            events. This operation modifies custody records
            and may insert new timeline events.
          </p>

          <button
            className="primary-button"
            disabled={busy || !selectedEvidence}
          >
            {busy ? 'Extracting...' : 'Extract events'}
          </button>
        </form>
      )}

      <div className="module-stats">
        <div className="metric-card">
          <span className="muted">Timeline events</span>
          <strong className="metric-value">
            {timeline.data ? events.length : '--'}
          </strong>
        </div>

        <div className="metric-card">
          <span className="muted">Temporal associations</span>
          <strong className="metric-value">
            {correlations.data ? associations.length : '--'}
          </strong>
        </div>

        <div className="metric-card">
          <span className="muted">Correlation window</span>
          <strong className="metric-value">
            {windowSeconds} s
          </strong>
        </div>
      </div>

      {timeline.loading && (
        <p role="status">Loading forensic events...</p>
      )}

      {timeline.error && (
        <div className="error-panel" role="alert">
          {timeline.error}
          <button
            className="secondary-button"
            onClick={timeline.reload}
          >
            Retry
          </button>
        </div>
      )}

      {timeline.data && (
        <section className="panel">
          <div className="panel-heading">
            <h3>Chronological timeline</h3>
            <p>Event timestamps displayed in UTC.</p>
          </div>

          <div className="filter-bar">
            <div className="search-field">
              <Search size={17} />

              <input
                aria-label="Search forensic events"
                placeholder="Search events..."
                value={search}
                onChange={(event) =>
                  setSearch(event.target.value)}
              />
            </div>

            <select
              aria-label="Filter event severity"
              value={severity}
              onChange={(event) =>
                setSeverity(event.target.value)}
            >
              <option value="ALL">All severities</option>

              {severities.map((value) => (
                <option key={value} value={value}>
                  {value}
                </option>
              ))}
            </select>
          </div>

          <p className="muted">
            Showing {filtered.length} of {events.length} events
          </p>

          <div className="forensic-history">
            {filtered.map((item) => (
              <article className="forensic-record" key={item.id}>
                <div className="record-marker">
                  <Clock size={16} />
                </div>

                <div className="record-body">
                  <div className="record-heading">
                    <strong>{item.event_type}</strong>

                    <span className={
                      `status-badge ${item.severity.toLowerCase()}`
                    }>
                      {item.severity}
                    </span>
                  </div>

                  <p className="muted">{item.event_time}</p>
                  <p>{item.description}</p>

                  <p className="muted">
                    Source: {item.source}
                  </p>

                  <p className="hash-value">
                    {item.id}
                  </p>
                </div>
              </article>
            ))}

            {!filtered.length && (
              <p className="empty-state">
                No matching forensic events.
              </p>
            )}
          </div>
        </section>
      )}

      <section className="panel">
        <div className="panel-heading">
          <h3>
            <Activity size={18} /> Temporal correlation
          </h3>
          <p>
            Associate consecutive, different event types
            from the same source within the selected window.
          </p>
        </div>

        <form
          className="module-form correlation-form"
          onSubmit={applyWindow}
        >
          <label>
            Correlation window in seconds
            <input
              type="number"
              required
              min="1"
              max="86400"
              step="1"
              value={windowInput}
              onChange={(event) =>
                setWindowInput(event.target.value)}
            />
          </label>

          <button className="primary-button">
            Apply window
          </button>
        </form>

        <p className="measurement-notice">
          Temporal proximity does not establish causation
          or confirm a malicious attack.
        </p>

        {correlations.loading && (
          <p role="status">Loading correlations...</p>
        )}

        {correlations.error && (
          <div className="error-panel" role="alert">
            {correlations.error}
            <button
              className="secondary-button"
              onClick={correlations.reload}
            >
              Retry
            </button>
          </div>
        )}

        {correlations.data && (
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>Source</th>
                  <th>First event</th>
                  <th>Second event</th>
                  <th>Interval</th>
                  <th>Classification</th>
                </tr>
              </thead>

              <tbody>
                {associations.map((item) => (
                  <tr key={
                    `${item.first_event_id}-${item.second_event_id}`
                  }>
                    <td>{item.source}</td>
                    <td>{item.first_event_type}</td>
                    <td>{item.second_event_type}</td>
                    <td>{item.difference_seconds} s</td>
                    <td>{item.classification}</td>
                  </tr>
                ))}

                {!associations.length && (
                  <tr>
                    <td colSpan={5}>
                      No associations within this window.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  )
}

export default function ForensicTimeline({
  refreshKey,
  onChanged,
}) {
  return (
    <div className="module-page">
      <div className="section-intro">
        <div>
          <span className="eyebrow">Event reconstruction</span>
          <h2>Forensic Timeline</h2>
        </div>
      </div>

      <InvestigationSelector refreshKey={refreshKey}>
        {(investigation) => (
          <TimelineWorkspace
            key={investigation.id}
            investigation={investigation}
            refreshKey={refreshKey}
            onChanged={onChanged}
          />
        )}
      </InvestigationSelector>
    </div>
  )
}
