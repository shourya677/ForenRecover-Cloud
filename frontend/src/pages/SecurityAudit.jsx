import { useCallback, useState } from 'react'
import { api } from '../api/client'
import { useAuth } from '../auth/useAuth.js'
import useApiData from '../hooks/useApiData'

const PAGE_SIZE = 25

const actions = [
  'LOGIN',
  'LOGIN_RATE_LIMIT',
  'LOGOUT',
  'LOGOUT_ALL',
  'AUTHENTICATION_DENIED',
  'PERMISSION_DENIED',
  'CSRF_DENIED',
  'CASE_CREATED',
  'CASE_STATUS_UPDATED',
  'EVIDENCE_ACQUIRED',
  'EVIDENCE_VERIFIED',
  'TIMELINE_EXTRACTED',
  'USER_CREATED',
  'USER_ROLE_UPDATED',
  'USER_STATUS_UPDATED',
  'AUDIT_LOGS_VIEWED',
]

export default function SecurityAudit({ refreshKey }) {
  const { can } = useAuth()

  if (!can('audit:read')) {
    return (
      <div className="error-panel" role="alert">
        Administrator permission required.
      </div>
    )
  }

  return <AuditWorkspace refreshKey={refreshKey} />
}

function AuditWorkspace({ refreshKey }) {
  const [action, setAction] = useState('')
  const [outcome, setOutcome] = useState('')
  const [offset, setOffset] = useState(0)

  const loader = useCallback(
    (signal) => api.securityAudit({
      limit: PAGE_SIZE,
      offset,
      action,
      outcome,
    }, signal),
    [offset, action, outcome],
  )

  const query = useApiData(loader, refreshKey)

  const records = query.data?.items || []
  const total = query.data?.total || 0

  return (
    <div className="module-page">
      <div className="section-intro">
        <div>
          <span className="eyebrow">Security administration</span>
          <h2>Security audit logs</h2>
          <p className="muted">
            Authentication, authorization and account activity.
          </p>
        </div>

        <button
          className="secondary-button"
          disabled={query.loading}
          onClick={query.reload}
        >
          Refresh audit
        </button>
      </div>

      <div className="module-stats">
        <div className="metric-card">
          <span className="muted">Matching records</span>
          <strong className="metric-value">{total}</strong>
        </div>

        <div className="metric-card">
          <span className="muted">Page size</span>
          <strong className="metric-value">{PAGE_SIZE}</strong>
        </div>
      </div>

      <section className="panel">
        <div className="filter-bar">
          <select
            aria-label="Filter audit action"
            value={action}
            onChange={(event) => {
              setAction(event.target.value)
              setOffset(0)
            }}
          >
            <option value="">All actions</option>
            {actions.map((value) => (
              <option key={value}>{value}</option>
            ))}
          </select>

          <select
            aria-label="Filter audit outcome"
            value={outcome}
            onChange={(event) => {
              setOutcome(event.target.value)
              setOffset(0)
            }}
          >
            <option value="">All outcomes</option>
            <option>SUCCESS</option>
            <option>FAILURE</option>
            <option>DENIED</option>
          </select>
        </div>

        {query.loading && (
          <div className="loading-state" role="status">
            Loading audit records...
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
            <div className="table-scroll">
              <table>
                <thead>
                  <tr>
                    <th>ID</th>
                    <th>Action</th>
                    <th>Outcome</th>
                    <th>Timestamp (UTC)</th>
                    <th>Actor ID</th>
                    <th>Source IP</th>
                    <th>Details</th>
                  </tr>
                </thead>

                <tbody>
                  {records.map((item) => (
                    <tr key={item.id}>
                      <td>{item.id}</td>
                      <td>{item.action}</td>

                      <td>
                        <span className={
                          item.outcome === 'SUCCESS'
                            ? 'status-badge verified'
                            : 'status-badge tampered'
                        }>
                          {item.outcome}
                        </span>
                      </td>

                      <td>{item.timestamp}</td>

                      <td className="hash-value">
                        {item.user_id || 'System / anonymous'}
                      </td>

                      <td>{item.source_ip || 'Not recorded'}</td>

                      <td>
                        <details>
                          <summary>View details</summary>
                          <pre className="audit-details">
                            {typeof item.details === 'string'
                              ? item.details
                              : JSON.stringify(item.details, null, 2)}
                          </pre>
                        </details>
                      </td>
                    </tr>
                  ))}

                  {!records.length && (
                    <tr>
                      <td colSpan={7}>
                        No matching audit records.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>

            <div className="action-row">
              <button
                className="secondary-button"
                disabled={query.loading || offset === 0}
                onClick={() =>
                  setOffset(Math.max(0, offset - PAGE_SIZE))}
              >
                Previous
              </button>

              <span className="muted">
                Page {Math.floor(offset / PAGE_SIZE) + 1}
                {' / '}
                {Math.max(1, Math.ceil(total / PAGE_SIZE))}
              </span>

              <button
                className="secondary-button"
                disabled={
                  query.loading ||
                  offset + PAGE_SIZE >= total
                }
                onClick={() =>
                  setOffset(offset + PAGE_SIZE)}
              >
                Next
              </button>
            </div>
          </>
        )}
      </section>

      <section className="panel">
        <h3>Audit integrity and limitations</h3>
        <p className="muted">
          Audit records are append-only through the application.
          Viewing audit records generates an audit event.
          Privileged database or operating-system access
          remains outside this protection boundary.
        </p>
      </section>
    </div>
  )
}
