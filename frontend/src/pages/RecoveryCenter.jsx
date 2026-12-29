import { IS_CLOUD_DEMO } from '../deployment'
import { useCallback, useState } from 'react'
import {
  HardDrive,
  ShieldCheck,
  Clock,
  AlertTriangle,
} from 'lucide-react'
import { api } from '../api/client'
import useApiData from '../hooks/useApiData'

function seconds(value) {
  return typeof value === 'number' && Number.isFinite(value)
    ? `${value.toFixed(3)} s`
    : 'Unavailable'
}

function percentage(value) {
  return typeof value === 'number' && Number.isFinite(value)
    ? `${value.toFixed(1)}%`
    : '--'
}

function verificationLabel(value) {
  if (value === true) return 'VERIFIED'
  if (value === false) return 'FAILED'
  return 'NOT AVAILABLE'
}

function Metric({ label, value }) {
  return (
    <div className="metric-card">
      <span className="muted">{label}</span>
      <strong className="metric-value">{value}</strong>
    </div>
  )
}

function DrillDetails({ drillId, refreshKey }) {
  const loader = useCallback(
    (signal) => api.recoveryDrill(drillId, signal),
    [drillId],
  )

  const query = useApiData(loader, refreshKey)
  const drill = query.data

  return (
    <section className="panel">
      <div className="panel-heading">
        <h3>Recovery drill details</h3>
        <p>Recorded recovery experiment measurements</p>
      </div>

      {query.loading && (
        <p role="status">Loading drill details...</p>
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

      {drill && (
        <>
          <div className="record-heading">
            <strong>{drill.id}</strong>
            <span className={
              `status-badge ${drill.status.toLowerCase()}`
            }>
              {drill.status}
            </span>
          </div>

          <dl className="detail-grid reporting-details">
            <dt>Investigation</dt>
            <dd>{drill.case_title}</dd>

            <dt>Case ID</dt>
            <dd className="hash-value">{drill.case_id}</dd>

            <dt>Snapshot ID</dt>
            <dd className="hash-value">{drill.snapshot_id}</dd>

            <dt>Incident time</dt>
            <dd>{drill.started_at}</dd>

            <dt>Verification completed</dt>
            <dd>{drill.completed_at || 'Unavailable'}</dd>

            <dt>Files expected</dt>
            <dd>{drill.files_expected}</dd>

            <dt>Files verified</dt>
            <dd>{drill.files_verified}</dd>

            <dt>Recovery success</dt>
            <dd>{percentage(drill.success_rate)}</dd>

            <dt>Recovery point age</dt>
            <dd>{seconds(drill.rpo_seconds)}</dd>

            <dt>Nominal RTO</dt>
            <dd>{seconds(drill.rto_seconds)}</dd>

            <dt>Repository check</dt>
            <dd>
              {seconds(
                drill.details?.repository_check_seconds,
              )}
            </dd>

            <dt>Restore and verify</dt>
            <dd>
              {seconds(
                drill.details?.restore_and_verify_seconds,
              )}
            </dd>

            <dt>Guest recovery duration</dt>
            <dd>
              {seconds(
                drill.details?.guest_recovery_seconds,
              )}
            </dd>

            <dt>Repository integrity</dt>
            <dd>
              {verificationLabel(
                drill.details?.repository_integrity,
              )}
            </dd>

            <dt>Network isolation</dt>
            <dd>
              {verificationLabel(
                drill.details?.network_isolated,
              )}
            </dd>

            <dt>Temporary password cleanup</dt>
            <dd>
              {verificationLabel(
                drill.details?.temporary_password_cleanup,
              )}
            </dd>

            <dt>Missing files</dt>
            <dd>{drill.details?.missing_files ?? '--'}</dd>

            <dt>Modified files</dt>
            <dd>{drill.details?.modified_files ?? '--'}</dd>

            <dt>Unexpected files</dt>
            <dd>{drill.details?.unexpected_files ?? '--'}</dd>

            <dt>Measurement source</dt>
            <dd>
              {drill.details?.measurement_source ||
                'Unavailable'}
            </dd>

            <dt>Guest report imported</dt>
            <dd>
              {drill.details?.guest_report_imported === true
                ? 'Yes'
                : drill.details?.guest_report_imported === false
                  ? 'No'
                  : 'Unavailable'}
            </dd>

            <dt>Guest report hash verified on host</dt>
            <dd>
              {drill.details?.guest_report_hash_verified_on_host === true
                ? 'Yes'
                : drill.details?.guest_report_hash_verified_on_host === false
                  ? 'No'
                  : 'Unavailable'}
            </dd>
          </dl>

          {drill.details?.simulation && (
            <>
              <h3>Synthetic incident impact</h3>

              <pre className="forensic-json">
                {JSON.stringify(
                  drill.details.simulation,
                  null,
                  2,
                )}
              </pre>
            </>
          )}

          {drill.details?.rto_clock_uncertainty && (
            <div className="measurement-notice">
              Nominal RTO is subject to cross-system clock
              uncertainty. Guest recovery duration is a
              separate measurement.
            </div>
          )}
        </>
      )}
    </section>
  )
}

export default function RecoveryCenter({ refreshKey }) {

  const historical = useApiData(
    api.acceptanceReport,
    refreshKey,
  )

  const statistics = useApiData(
    api.recoveryStatistics,
    refreshKey,
  )

  const drills = useApiData(
    api.recoveryDrills,
    refreshKey,
  )

  const [selectedId, setSelectedId] = useState('')
  const [status, setStatus] = useState('ALL')

  const stats = statistics.data
  const records = drills.data || []

  const filtered = records.filter(
    (item) => status === 'ALL' || item.status === status,
  )

  const statuses = [
    ...new Set(records.map((item) => item.status)),
  ]

  const selected =
    records.find((item) => item.id === selectedId) ||
    records[0]

  return (
    <div className="module-page">
      <div className="section-intro">
        <div>
          <span className="eyebrow">Recovery assurance</span>
          <h2>Recovery Center</h2>
          <p className="muted">
            {IS_CLOUD_DEMO
              ? 'Historical laboratory recovery results'
              : 'Recorded isolated recovery experiments'}
          </p>
        </div>

        <span className="status-badge verified">
          Read-only reporting
        </span>
      </div>


      {IS_CLOUD_DEMO && (
        <section className="panel">
          <div className="panel-heading">
            <h3>Historical laboratory recovery results</h3>
            <p>
              Previously completed synthetic recovery experiments.
              These operations were not executed on the cloud server.
            </p>
          </div>

          {historical.loading && (
            <p role="status">Loading historical results...</p>
          )}

          {historical.error && (
            <div className="error-panel" role="alert">
              {historical.error}
              <button
                className="secondary-button"
                onClick={historical.reload}
              >
                Retry
              </button>
            </div>
          )}

          {historical.data && (
            <div className="module-stats">
              <Metric
                label="Historical verified recovery drills"
                value={historical.data.recovery_drills_verified}
              />
              <Metric
                label="Historical recovered files verified"
                value={historical.data.recovery_files_verified}
              />
              <Metric
                label="Historical recovery success rate"
                value={percentage(
                  historical.data.recovery_success_rate,
                )}
              />
            </div>
          )}

          <div className="measurement-notice">
            These are recorded laboratory results, not live
            cloud recovery measurements. See Acceptance Reports
            for validation details and research limitations.
          </div>
        </section>
      )}

      {IS_CLOUD_DEMO && (
        <div className="measurement-notice">
          The current cloud runtime has no executed recovery
          drills. The statistics below describe the current
          runtime only.
        </div>
      )}

      {statistics.loading && (
        <p role="status">Loading recovery statistics...</p>
      )}

      {statistics.error && (
        <div className="error-panel" role="alert">
          {statistics.error}
          <button
            className="secondary-button"
            onClick={statistics.reload}
          >
            Retry
          </button>
        </div>
      )}

      {stats && (
        <>
          <div className="module-stats">
            <Metric
              label="Recovery drills"
              value={stats.total_drills}
            />

            <Metric
              label="Successful drills"
              value={
                `${stats.successful_drills}/${stats.total_drills}`
              }
            />

            <Metric
              label="Files restored and verified"
              value={
                `${stats.files_verified}/${stats.files_expected}`
              }
            />

            <Metric
              label="Recovery success rate"
              value={percentage(stats.success_rate)}
            />
          </div>

          <section className="panel">
            <div className="panel-heading">
              <h3>
                <Clock size={18} /> Recovery measurements
              </h3>
              <p>Measured laboratory experiment results</p>
            </div>

            <div className="module-stats">
              <Metric
                label="Mean recovery point age"
                value={seconds(stats.average_rpo_seconds)}
              />

              <Metric
                label="Mean nominal RTO"
                value={seconds(
                  stats.average_nominal_rto_seconds,
                )}
              />

              <Metric
                label="Mean restore and verify"
                value={seconds(
                  stats.average_restore_and_verify_seconds,
                )}
              />

              <Metric
                label="Mean guest recovery duration"
                value={seconds(
                  stats.average_guest_recovery_seconds,
                )}
              />
            </div>

            <div className="measurement-notice">
              <strong>
                <AlertTriangle size={16} /> Measurement limitations
              </strong>

              {(stats.measurement_notes || []).map(
                (note, index) => (
                  <p key={index}>{note}</p>
                ),
              )}

              {stats.rto_clock_uncertainty && (
                <p>
                  Cross-system clock uncertainty applies
                  to nominal RTO measurements.
                </p>
              )}

              <p>
                Recovery point age is not evidence of
                actual data loss or compliance with an
                independently specified RPO target.
              </p>
            </div>
          </section>
        </>
      )}

      <section className="panel">
        <div className="panel-heading">
          <h3>
            <HardDrive size={18} /> Recovery drill inventory
          </h3>
          <p>Select a drill to inspect recorded results.</p>
        </div>

        <div className="filter-bar">
          <select
            aria-label="Filter recovery drill status"
            value={status}
            onChange={(event) =>
              setStatus(event.target.value)}
          >
            <option value="ALL">All statuses</option>

            {statuses.map((value) => (
              <option key={value} value={value}>
                {value}
              </option>
            ))}
          </select>
        </div>

        {drills.loading && (
          <p role="status">Loading recovery drills...</p>
        )}

        {drills.error && (
          <div className="error-panel" role="alert">
            {drills.error}
            <button
              className="secondary-button"
              onClick={drills.reload}
            >
              Retry
            </button>
          </div>
        )}

        {drills.data && (
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>Drill</th>
                  <th>Investigation</th>
                  <th>Files verified</th>
                  <th>Success</th>
                  <th>Status</th>
                  <th>Details</th>
                </tr>
              </thead>

              <tbody>
                {filtered.map((item) => (
                  <tr key={item.id}>
                    <td>{item.id}</td>
                    <td>{item.case_title}</td>
                    <td>
                      {item.files_verified}/{item.files_expected}
                    </td>
                    <td>{percentage(item.success_rate)}</td>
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
                    <td colSpan={6}>
                      {IS_CLOUD_DEMO
                        ? 'No recovery drills executed in the cloud runtime.'
                        : 'No matching drills.'}
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {selected && (
        <DrillDetails
          key={selected.id}
          drillId={selected.id}
          refreshKey={refreshKey}
        />
      )}

      <div className="measurement-notice">
        <ShieldCheck size={17} />
        This module reports previously executed synthetic
        recovery experiments. It does not execute backups,
        restore files or modify recovery repositories.
      </div>
    </div>
  )
}
