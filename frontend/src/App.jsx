import { lazy, Suspense, useEffect, useState } from 'react'

import {
  AlertCircle,
  LoaderCircle,
  Construction,
} from 'lucide-react'

import AppLayout from './components/layout/AppLayout'







import './styles/reporting.css'
import './styles/forensics.css'
import './styles/investigation.css'
import { api } from './api/client'
import { useAuth } from './auth/useAuth.js'
import './styles/administration.css'

import ErrorBoundary from './components/common/ErrorBoundary'
import './styles/polish.css'

const Overview = lazy(() => import('./pages/Overview'))
const CaseManagement = lazy(() => import('./pages/CaseManagement'))
const EvidenceVault = lazy(() => import('./pages/EvidenceVault'))
const ChainOfCustody = lazy(() => import('./pages/ChainOfCustody'))
const ForensicTimeline = lazy(() => import('./pages/ForensicTimeline'))
const RecoveryCenter = lazy(() => import('./pages/RecoveryCenter'))
const AcceptanceReports = lazy(() => import('./pages/AcceptanceReports'))
const UserManagement = lazy(() => import('./pages/UserManagement'))
const SecurityAudit = lazy(() => import('./pages/SecurityAudit'))

function ModuleLoading() {
  return (
    <div className="module-loading" role="status">
      <LoaderCircle size={24} className="spinning" />
      Loading application module...
    </div>
  )
}
const pages = {
  cases: 'Case Management',
  evidence: 'Evidence Vault',
  custody: 'Chain of Custody',
  timeline: 'Forensic Timeline',
  recovery: 'Recovery Center',
  reports: 'Acceptance Reports',
}

export default function App() {
  const { can } = useAuth()
  const [activePage, setActivePage] = useState('overview')
  const [dashboard, setDashboard] = useState(null)
  const [health, setHealth] = useState('checking')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [refreshKey, setRefreshKey] = useState(0)

  const refresh = () => {
    setRefreshKey((value) => value + 1)
  }

  useEffect(() => {
    const controller = new AbortController()

    async function load() {
      setLoading(true)
      setError('')
      setHealth('checking')

      try {
        const healthResult = await api.health(controller.signal)

        if (controller.signal.aborted) return

        if (
          healthResult.application !== 'ForenRecover' ||
          healthResult.status !== 'healthy'
        ) {
          throw new Error('Incorrect or unhealthy backend.')
        }

        setHealth('healthy')

        const result = await api.dashboard(controller.signal)

        if (!controller.signal.aborted) {
          setDashboard(result)
        }
      } catch (requestError) {
        if (controller.signal.aborted) return

        setHealth('unavailable')
        setError(
          requestError.message || 'Unable to load dashboard.',
        )
      } finally {
        if (!controller.signal.aborted) {
          setLoading(false)
        }
      }
    }

    load()

    return () => controller.abort()
  }, [refreshKey])

  return (
    <AppLayout
      activePage={activePage}
      onNavigate={setActivePage}
      health={health}
      onRefresh={refresh}
      refreshing={loading}
    >
      <ErrorBoundary key={activePage}>
        <Suspense fallback={<ModuleLoading />}>

      {activePage === 'overview' ? (
        <>
          {error && (
            <div className="error-panel" role="alert">
              <AlertCircle size={22} />

              <div>
                <strong>Dashboard request failed</strong>
                <p>{error}</p>

                {dashboard && (
                  <p>Showing the last successfully loaded data.</p>
                )}
              </div>

              <button
                className="secondary-button"
                onClick={refresh}
              >
                Retry
              </button>
            </div>
          )}

          {loading && !dashboard && (
            <div className="loading-state" role="status">
              <LoaderCircle size={32} className="spinning" />
              <p>Loading investigation data...</p>
            </div>
          )}

          {dashboard && (
            <Overview
              data={dashboard}
              onNavigate={setActivePage}
            />
          )}
        </>
      ) : activePage === 'cases' ? (
        <CaseManagement
          refreshKey={refreshKey}
          onChanged={refresh}
        />
      ) : activePage === 'evidence' ? (
        <EvidenceVault
          refreshKey={refreshKey}
          onChanged={refresh}
        />
      ) : activePage === 'custody' ? (
        <ChainOfCustody refreshKey={refreshKey} />
      ) : activePage === 'timeline' ? (
        <ForensicTimeline
          refreshKey={refreshKey}
          onChanged={refresh}
        />
      ) : activePage === 'recovery' ? (
        <RecoveryCenter refreshKey={refreshKey} />
      ) : activePage === 'reports' ? (
        <AcceptanceReports refreshKey={refreshKey} />
      ) : activePage === 'users' ? (
        can('user:manage') ? (
          <UserManagement refreshKey={refreshKey} />
        ) : (
          <div className="error-panel" role="alert">
            Administrator permission required.
          </div>
        )
      ) : activePage === 'audit' ? (
        can('audit:read') ? (
          <SecurityAudit refreshKey={refreshKey} />
        ) : (
          <div className="error-panel" role="alert">
            Administrator permission required.
          </div>
        )
      ) : (
        <div className="panel placeholder-page">
          <Construction size={42} />

          <h2>{pages[activePage]}</h2>

          <p>
            This module is scheduled for the next
            implementation stage.
          </p>

          <button
            className="secondary-button"
            onClick={() => setActivePage('overview')}
          >
            Return to overview
          </button>
        </div>
      )}
    
        </Suspense>
      </ErrorBoundary>
    </AppLayout>
  )
}




