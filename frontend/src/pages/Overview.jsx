import {
  FolderOpen,
  Fingerprint,
  Link,
  Clock,
  HardDrive,
  ShieldCheck,
  AlertTriangle,
  Activity,
  ArrowRight,
} from 'lucide-react'

import {
  ResponsiveContainer,
  PieChart,
  Pie,
  Cell,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
} from 'recharts'

const statusColors = {
  OPEN: '#f59e0b',
  INVESTIGATING: '#38bdf8',
  CLOSED: '#34d399',
}

const severityColors = {
  INFO: '#64748b',
  LOW: '#38bdf8',
  MEDIUM: '#f59e0b',
  HIGH: '#fb923c',
  CRITICAL: '#f43f5e',
}

const tooltipStyle = {
  backgroundColor: '#172334',
  border: '1px solid #334155',
  borderRadius: '8px',
  color: '#e2e8f0',
}

function MetricCard({ label, value, icon: Icon, accent }) {
  return (
    <article className="metric-card">
      <div className="metric-heading">
        <span>{label}</span>
        <div className={`metric-icon ${accent || 'blue'}`}>
          <Icon size={20} />
        </div>
      </div>
      <strong className="metric-value">{value ?? '--'}</strong>
    </article>
  )
}

function formatDate(value) {
  if (!value) return '--'

  const date = new Date(value)

  return Number.isNaN(date.getTime())
    ? value
    : date.toLocaleString()
}

function seconds(value) {
  return typeof value === 'number' && Number.isFinite(value)
    ? `${value.toFixed(3)} s`
    : 'Not available'
}

function Status({ value }) {
  return (
    <span className={`status-badge ${String(value).toLowerCase()}`}>
      {value}
    </span>
  )
}

export default function Overview({ data, onNavigate }) {
  const counts = data.counts
  const recovery = data.recovery

  const caseData = Object.entries(data.case_status).map(
    ([name, value]) => ({ name, value }),
  )

  const severityData = Object.entries(data.timeline_severity).map(
    ([name, value]) => ({ name, value }),
  )

  const successRate = recovery.success_rate

  const metrics = [
    {
      label: 'Total cases',
      value: counts.cases,
      icon: FolderOpen,
    },
    {
      label: 'Evidence items',
      value: counts.evidence,
      icon: Fingerprint,
      accent: 'teal',
    },
    {
      label: 'Custody records',
      value: counts.custody_records,
      icon: Link,
      accent: 'purple',
    },
    {
      label: 'Timeline events',
      value: counts.timeline_events,
      icon: Clock,
    },
    {
      label: 'Recovery drills',
      value: counts.recovery_drills,
      icon: HardDrive,
      accent: 'purple',
    },
    {
      label: 'Recovery success',
      value: successRate == null ? '--' : `${successRate}%`,
      icon: ShieldCheck,
      accent: 'teal',
    },
  ]

  return (
    <div className="overview">
      <div className="section-intro">
        <div>
          <span className="eyebrow">Operational overview</span>
          <h2>Investigation and recovery metrics</h2>
        </div>

        <span className="live-label">
          <Activity size={15} />
          Live API data
        </span>
      </div>

      <section className="metric-grid">
        {metrics.map((metric) => (
          <MetricCard key={metric.label} {...metric} />
        ))}
      </section>

      <section className="chart-grid">
        <article className="panel">
          <div className="panel-heading">
            <h3>Case status distribution</h3>
            <p>Current investigation lifecycle</p>
          </div>

          <div className="chart-container">
            {counts.cases > 0 ? (
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={caseData}
                    dataKey="value"
                    nameKey="name"
                    innerRadius={60}
                    outerRadius={88}
                    paddingAngle={3}
                    stroke="none"
                  >
                    {caseData.map((item) => (
                      <Cell
                        key={item.name}
                        fill={statusColors[item.name] || '#64748b'}
                      />
                    ))}
                  </Pie>

                  <Tooltip contentStyle={tooltipStyle} />
                </PieChart>
              </ResponsiveContainer>
            ) : (
              <div className="empty-state">No cases available</div>
            )}
          </div>

          <div className="chart-legend">
            {caseData.map((item) => (
              <div key={item.name} className="legend-item">
                <span
                  className="legend-dot"
                  style={{ background: statusColors[item.name] }}
                />
                <span>{item.name}</span>
                <strong>{item.value}</strong>
              </div>
            ))}
          </div>
        </article>

        <article className="panel">
          <div className="panel-heading">
            <h3>Timeline event severity</h3>
            <p>Distribution of forensic events</p>
          </div>

          <div className="chart-container">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={severityData}
                margin={{ top: 10, right: 10, bottom: 0, left: -20 }}
              >
                <CartesianGrid
                  stroke="#263548"
                  vertical={false}
                  strokeDasharray="3 3"
                />

                <XAxis
                  dataKey="name"
                  tick={{ fill: '#94a3b8', fontSize: 10 }}
                  axisLine={false}
                  tickLine={false}
                />

                <YAxis
                  allowDecimals={false}
                  tick={{ fill: '#94a3b8', fontSize: 11 }}
                  axisLine={false}
                  tickLine={false}
                />

                <Tooltip
                  contentStyle={tooltipStyle}
                  cursor={{ fill: '#ffffff08' }}
                />

                <Bar dataKey="value" name="Events" radius={[5, 5, 0, 0]}>
                  {severityData.map((item) => (
                    <Cell
                      key={item.name}
                      fill={severityColors[item.name] || '#64748b'}
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </article>
      </section>

      <section className="panel">
        <div className="panel-heading panel-heading-row">
          <div>
            <h3>Recovery performance</h3>
            <p>Verified clean-room recovery experiments</p>
          </div>

          <button
            className="text-button"
            onClick={() => onNavigate('recovery')}
          >
            Recovery center <ArrowRight size={15} />
          </button>
        </div>

        <div className="recovery-summary">
          <div className="recovery-rate">
            <span>Verified recovery rate</span>
            <strong>
              {successRate == null ? '--' : `${successRate}%`}
            </strong>

            <div className="progress-track">
              <div
                className="progress-fill"
                style={{
                  width: `${Math.min(100, Math.max(0, successRate ?? 0))}%`,
                }}
              />
            </div>

            <small>
              {recovery.files_verified} of {recovery.files_expected}
              {' '}files verified
            </small>
          </div>

          <div className="recovery-metrics">
            <div>
              <span>Successful drills</span>
              <strong>
                {recovery.successful_drills}/{recovery.total_drills}
              </strong>
            </div>

            <div>
              <span>Average recovery point age</span>
              <strong>{seconds(recovery.average_rpo_seconds)}</strong>
            </div>

            <div>
              <span>Average nominal RTO</span>
              <strong>{seconds(recovery.average_nominal_rto_seconds)}</strong>
            </div>

            <div>
              <span>Average restore + verify</span>
              <strong>
                {seconds(recovery.average_restore_and_verify_seconds)}
              </strong>
            </div>

            <div>
              <span>Average guest recovery</span>
              <strong>
                {seconds(recovery.average_guest_recovery_seconds)}
              </strong>
            </div>
          </div>
        </div>

        {recovery.rto_clock_uncertainty && (
          <div className="measurement-notice">
            <AlertTriangle size={19} />

            <div>
              <strong>Measurement limitations</strong>

              <ul>
                {(recovery.measurement_notes || []).map((note) => (
                  <li key={note}>{note}</li>
                ))}
              </ul>
            </div>
          </div>
        )}
      </section>

      <section className="panel">
        <div className="panel-heading panel-heading-row">
          <div>
            <h3>Recent investigations</h3>
            <p>Latest forensic cases</p>
          </div>

          <button
            className="text-button"
            onClick={() => onNavigate('cases')}
          >
            All cases <ArrowRight size={15} />
          </button>
        </div>

        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                <th>Investigation</th>
                <th>Investigator</th>
                <th>Status</th>
                <th>Created</th>
              </tr>
            </thead>

            <tbody>
              {data.recent_cases.map((item) => (
                <tr key={item.id}>
                  <td>{item.title}</td>
                  <td>{item.investigator}</td>
                  <td><Status value={item.status} /></td>
                  <td>{formatDate(item.created_at)}</td>
                </tr>
              ))}

              {data.recent_cases.length === 0 && (
                <tr><td colSpan={4}>No investigations available</td></tr>
              )}
            </tbody>
          </table>
        </div>
      </section>

      <section className="panel">
        <div className="panel-heading">
          <h3>Recent recovery drills</h3>
          <p>Historical recovery validation results</p>
        </div>

        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                <th>Drill</th>
                <th>Investigation</th>
                <th>Expected</th>
                <th>Verified</th>
                <th>Status</th>
              </tr>
            </thead>

            <tbody>
              {data.recent_recovery_drills.map((item) => (
                <tr key={item.id}>
                  <td className="mono">{item.id}</td>
                  <td>{item.case_title}</td>
                  <td>{item.files_expected}</td>
                  <td>{item.files_verified}</td>
                  <td><Status value={item.status} /></td>
                </tr>
              ))}

              {data.recent_recovery_drills.length === 0 && (
                <tr><td colSpan={5}>No recovery drills available</td></tr>
              )}
            </tbody>
          </table>
        </div>
      </section>

      <section className="panel">
        <div className="panel-heading panel-heading-row">
          <div>
            <h3>Recent forensic activity</h3>
            <p>Latest extracted timeline events</p>
          </div>

          <button
            className="text-button"
            onClick={() => onNavigate('timeline')}
          >
            View timeline <ArrowRight size={15} />
          </button>
        </div>

        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                <th>Timestamp</th>
                <th>Event</th>
                <th>Source</th>
                <th>Severity</th>
              </tr>
            </thead>

            <tbody>
              {data.recent_events.map((event) => (
                <tr key={event.id}>
                  <td>{formatDate(event.event_time)}</td>
                  <td>{event.event_type}</td>
                  <td>{event.source}</td>
                  <td><Status value={event.severity} /></td>
                </tr>
              ))}

              {data.recent_events.length === 0 && (
                <tr><td colSpan={4}>No timeline events available</td></tr>
              )}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  )
}
