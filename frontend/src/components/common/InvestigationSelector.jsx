import { useState } from 'react'
import { api } from '../../api/client'
import useApiData from '../../hooks/useApiData'

export default function InvestigationSelector({
  refreshKey,
  children,
}) {
  const query = useApiData(api.cases, refreshKey)
  const [caseId, setCaseId] = useState('')

  const cases = query.data || []

  const selected =
    cases.find((item) => item.id === caseId) ||
    cases[0]

  return (
    <div className="module-page">
      <section className="panel module-form">
        <h3>Select investigation</h3>

        {query.loading && (
          <p className="muted" role="status">
            Loading investigations...
          </p>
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

        {query.data && !cases.length && (
          <p>No investigations available.</p>
        )}

        {selected && (
          <select
            aria-label="Select investigation"
            value={selected.id}
            onChange={(event) =>
              setCaseId(event.target.value)}
          >
            {cases.map((item) => (
              <option key={item.id} value={item.id}>
                {item.title}
              </option>
            ))}
          </select>
        )}
      </section>

      {selected && children(selected)}
    </div>
  )
}
