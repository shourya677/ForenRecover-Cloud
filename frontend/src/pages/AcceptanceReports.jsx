import {
  FileText,
  ShieldCheck,
  AlertTriangle,
} from 'lucide-react'
import { api } from '../api/client'
import useApiData from '../hooks/useApiData'

function Metric({ label, value }) {
  return (
    <div className="metric-card">
      <span className="muted">{label}</span>
      <strong className="metric-value">
        {value ?? '--'}
      </strong>
    </div>
  )
}

export default function AcceptanceReports({ refreshKey }) {
  const query = useApiData(
    api.acceptanceReport,
    refreshKey,
  )

  const dashboard = useApiData(
    api.dashboard,
    refreshKey,
  )

  const report = query.data

  const countFields = [
    ['cases', 'Investigations'],
    ['evidence', 'Evidence records'],
    ['custody_records', 'Custody records'],
    ['timeline_events', 'Timeline events'],
    ['recovery_drills', 'Recovery drills'],
  ]

  const historicalCounts = report?.database_counts || {}
  const currentCounts = dashboard.data?.counts || {}

  return (
    <div className="module-page">
      <div className="section-intro">
        <div>
          <span className="eyebrow">Research validation</span>
          <h2>Acceptance Reports</h2>
          <p className="muted">
            Historical forensic and recovery acceptance results
          </p>
        </div>
      </div>

      {query.loading && (
        <p role="status">Loading acceptance report...</p>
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

      {report && (
        <>
          <section className="panel">
            <div className="panel-heading panel-heading-row">
              <div>
                <h3>
                  <FileText size={18} /> Historical acceptance
                </h3>
                <p>{report.project || 'ForenRecover'}</p>
              </div>

              <span className={
                `status-badge ${
                  report.status === 'PASSED'
                    ? 'verified'
                    : 'failed'
                }`
              }>
                {report.status || 'UNKNOWN'}
              </span>
            </div>

            <dl className="detail-grid reporting-details">
              <dt>Report type</dt>
              <dd>{report.report_type}</dd>

              <dt>Validation phase</dt>
              <dd>{report.phase}</dd>

              <dt>Generated at</dt>
              <dd>{report.generated_at}</dd>

              <dt>Synthetic dataset</dt>
              <dd>
                {report.synthetic_only === true
                  ? 'Yes'
                  : 'Not confirmed'}
              </dd>
            </dl>

            <div className="measurement-notice">
              This report records the results of a previous
              acceptance experiment. Opening this page does
              not rerun acceptance tests or establish current
              system integrity.
            </div>
          </section>

          <div className="module-stats">
            <Metric
              label="Acceptance checks passed"
              value={report.checks_passed}
            />

            <Metric
              label="Evidence verified"
              value={report.evidence_verified}
            />

            <Metric
              label="Custody chains verified"
              value={report.custody_chains_verified}
            />

            <Metric
              label="Custody records verified"
              value={report.custody_records_verified}
            />

            <Metric
              label="Recovery drills verified"
              value={report.recovery_drills_verified}
            />

            <Metric
              label="Recovered files verified"
              value={report.recovery_files_verified}
            />

            <Metric
              label="Recovery success rate"
              value={
                typeof report.recovery_success_rate === 'number'
                  ? `${report.recovery_success_rate}%`
                  : '--'
              }
            />
          </div>

          <section className="panel">
            <div className="panel-heading">
              <h3>Historical and current dataset counts</h3>
              <p>
                Compare historical acceptance counts with
                current API-reported counts.
              </p>
            </div>

            {dashboard.loading && (
              <p role="status">Loading current dataset counts...</p>
            )}

            {dashboard.error && (
              <div className="error-panel" role="alert">
                {dashboard.error}
                <button
                  className="secondary-button"
                  onClick={dashboard.reload}
                >
                  Retry
                </button>
              </div>
            )}

            <div className="table-scroll">
              <table>
                <thead>
                  <tr>
                    <th>Dataset component</th>
                    <th>Historical</th>
                    <th>Current</th>
                    <th>Comparison</th>
                  </tr>
                </thead>

                <tbody>
                  {countFields.map(([key, label]) => {
                    const previous = historicalCounts[key]
                    const current = currentCounts[key]

                    const available =
                      typeof previous === 'number' &&
                      typeof current === 'number'

                    const matches =
                      available && previous === current

                    return (
                      <tr key={key}>
                        <td>{label}</td>
                        <td>{previous ?? '--'}</td>
                        <td>{current ?? '--'}</td>
                        <td>
                          <span className={
                            `status-badge ${
                              !available
                                ? 'info'
                                : matches
                                  ? 'verified'
                                  : 'medium'
                            }`
                          }>
                            {!available
                              ? 'UNAVAILABLE'
                              : matches
                                ? 'MATCH'
                                : 'CHANGED'}
                          </span>
                        </td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>

            <p className="muted">
              Matching counts do not establish matching
              content or cryptographic integrity. Changed
              counts may reflect legitimate investigation
              activity.
            </p>
          </section>

          {report.incident_impact && (
            <section className="panel">
              <div className="panel-heading">
                <h3>Synthetic incident impact</h3>
                <p>Recorded non-destructive simulation results</p>
              </div>

              <pre className="forensic-json">
                {JSON.stringify(
                  report.incident_impact,
                  null,
                  2,
                )}
              </pre>
            </section>
          )}

          <section className="panel">
            <div className="panel-heading">
              <h3>
                <ShieldCheck size={18} /> Report fingerprint
              </h3>
              <p>
                SHA-256 recorded in the historical
                acceptance report.
              </p>
            </div>

            <div className="report-fingerprint hash-value">
              {report.formal_recovery_report_sha256 ||
                'Fingerprint unavailable'}
            </div>

            <p className="muted">
              This is the recorded fingerprint, not a
              newly calculated browser-side file hash.
            </p>
          </section>

          <section className="panel">
            <div className="panel-heading">
              <h3>
                <AlertTriangle size={18} /> Research limitations
              </h3>
            </div>

            <div className="measurement-notice">
              {Array.isArray(report.limitations)
                ? report.limitations.map((item, index) => (
                    <p key={index}>{String(item)}</p>
                  ))
                : (
                    <p>
                      {report.limitations
                        ? JSON.stringify(report.limitations)
                        : 'No limitations supplied by the API.'}
                    </p>
                  )}

              <p>
                Historical recovery measurements are not
                guarantees of production recovery performance.
              </p>

              <p>
                Synthetic laboratory validation does not
                constitute certification for legal,
                regulatory or production forensic use.
              </p>
            </div>
          </section>
        </>
      )}
    </div>
  )
}
