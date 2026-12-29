import { useCallback, useState } from 'react'
import { Link, ShieldCheck } from 'lucide-react'
import { api } from '../api/client'
import useApiData from '../hooks/useApiData'
import InvestigationSelector from '../components/common/InvestigationSelector'

function CustodyHistory({ evidence, refreshKey }) {
  const loader = useCallback(
    (signal) => api.custody(evidence.id, signal),
    [evidence.id],
  )

  const query = useApiData(loader, refreshKey)

  const [verifyRevision, setVerifyRevision] = useState(0)
  const [expanded, setExpanded] = useState(null)

  const verifyLoader = useCallback(
    (signal) =>
      verifyRevision === 0
        ? Promise.resolve(null)
        : api.verifyCustody(evidence.id, signal),
    [evidence.id, verifyRevision],
  )

  const verification = useApiData(
    verifyLoader,
    refreshKey,
  )

  const records = [...(query.data || [])].sort(
    (a, b) => a.sequence - b.sequence,
  )

  function formatDetails(value) {
    if (typeof value === 'string') {
      try {
        return JSON.stringify(JSON.parse(value), null, 2)
      } catch {
        return value
      }
    }

    return JSON.stringify(value, null, 2)
  }

  return (
    <div className="module-page">
      <div className="module-stats">
        <div className="metric-card">
          <span className="muted">Custody records</span>
          <strong className="metric-value">
            {query.data ? records.length : '--'}
          </strong>
        </div>

        <div className="metric-card">
          <span className="muted">Hash algorithm</span>
          <strong className="metric-value">SHA-256</strong>
        </div>
      </div>

      <section className="panel">
        <div className="panel-heading panel-heading-row">
          <div>
            <h3>Cryptographic chain verification</h3>
            <p>Validate record sequence and hash linkage.</p>
          </div>

          <button
            className="primary-button"
            disabled={
              query.loading ||
              !query.data ||
              (verifyRevision > 0 && verification.loading)
            }
            onClick={() =>
              setVerifyRevision((value) => value + 1)}
          >
            <ShieldCheck size={17} />
            Verify chain
          </button>
        </div>

        {verifyRevision > 0 && verification.loading && (
          <p role="status">Verifying custody chain...</p>
        )}

        {verification.error && (
          <div className="error-panel" role="alert">
            {verification.error}
          </div>
        )}

        {verification.data && (
          <div
            className={
              verification.data.valid
                ? 'success-notice'
                : 'error-panel'
            }
            role="status"
          >
            <div>
              <strong>
                {verification.data.valid
                  ? 'CUSTODY CHAIN VALID'
                  : 'CUSTODY CHAIN INVALID'}
              </strong>

              <dl className="detail-grid">
                <dt>Records checked</dt>
                <dd>{verification.data.records_checked}</dd>

                <dt>Chain head hash</dt>
                <dd className="hash-value">
                  {verification.data.head_hash || 'Unavailable'}
                </dd>
              </dl>

              {(verification.data.errors || []).map(
                (error, index) => (
                  <p key={index}>{String(error)}</p>
                ),
              )}
            </div>
          </div>
        )}

        <p className="muted">
          Hash-chain verification detects inconsistencies
          in the stored chain. It is not independent proof
          against a privileged rewrite of the entire database.
        </p>
      </section>

      {query.loading && (
        <p role="status">Loading custody history...</p>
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
        <section className="panel">
          <div className="panel-heading">
            <h3>Custody record history</h3>
            <p>{evidence.original_name}</p>
          </div>

          {!records.length && <p>No custody records.</p>}

          <div className="forensic-history">
            {records.map((record) => (
              <article
                className="forensic-record"
                key={record.id ?? record.sequence}
              >
                <div className="record-marker">
                  <Link size={16} />
                </div>

                <div className="record-body">
                  <div className="record-heading">
                    <strong>{record.action}</strong>

                    <span className="muted">
                      Sequence #{record.sequence}
                    </span>
                  </div>

                  <p className="muted">
                    {record.actor} | {
                      new Date(record.timestamp).toLocaleString()
                    }
                  </p>

                  <dl className="detail-grid">
                    <dt>Previous hash</dt>
                    <dd className="hash-value">
                      {record.previous_hash}
                    </dd>

                    <dt>Record hash</dt>
                    <dd className="hash-value">
                      {record.record_hash}
                    </dd>
                  </dl>

                  <button
                    className="text-button"
                    onClick={() =>
                      setExpanded(
                        expanded === record.sequence
                          ? null
                          : record.sequence,
                      )}
                  >
                    {expanded === record.sequence
                      ? 'Hide record details'
                      : 'Show record details'}
                  </button>

                  {expanded === record.sequence && (
                    <pre className="forensic-json">
                      {formatDetails(record.details)}
                    </pre>
                  )}
                </div>
              </article>
            ))}
          </div>
        </section>
      )}
    </div>
  )
}

function CustodyWorkspace({ investigation, refreshKey }) {
  const loader = useCallback(
    (signal) => api.evidence(investigation.id, signal),
    [investigation.id],
  )

  const query = useApiData(loader, refreshKey)
  const [evidenceId, setEvidenceId] = useState('')

  const evidence = query.data || []

  const selected =
    evidence.find((item) => item.id === evidenceId) ||
    evidence[0]

  return (
    <div className="module-page">
      <section className="panel module-form">
        <h3>Select evidence</h3>

        {query.loading && <p>Loading evidence...</p>}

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

        {query.data && !evidence.length && (
          <p>No evidence available for this investigation.</p>
        )}

        {selected && (
          <select
            aria-label="Select evidence"
            value={selected.id}
            onChange={(event) =>
              setEvidenceId(event.target.value)}
          >
            {evidence.map((item) => (
              <option key={item.id} value={item.id}>
                {item.original_name} - {item.id.slice(-8)}
              </option>
            ))}
          </select>
        )}
      </section>

      {selected && (
        <CustodyHistory
          key={selected.id}
          evidence={selected}
          refreshKey={refreshKey}
        />
      )}
    </div>
  )
}

export default function ChainOfCustody({ refreshKey }) {
  return (
    <div className="module-page">
      <div className="section-intro">
        <div>
          <span className="eyebrow">Evidence provenance</span>
          <h2>Chain of Custody</h2>
        </div>
      </div>

      <InvestigationSelector refreshKey={refreshKey}>
        {(investigation) => (
          <CustodyWorkspace
            key={investigation.id}
            investigation={investigation}
            refreshKey={refreshKey}
          />
        )}
      </InvestigationSelector>
    </div>
  )
}
