import { ENVIRONMENT_LABEL } from '../../deployment.js'
import {
  ShieldCheck,
  Users,
  ShieldAlert,
  LayoutDashboard,
  FolderOpen,
  Fingerprint,
  Link,
  Clock,
  HardDrive,
  FileText,
  RefreshCw,
  Menu,
  X,
} from 'lucide-react'

import { useState } from 'react'
import { useAuth } from '../../auth/useAuth.js'

const investigationNavigation = [
  { id: 'overview', label: 'Overview', icon: LayoutDashboard },
  { id: 'cases', label: 'Case Management', icon: FolderOpen },
  { id: 'evidence', label: 'Evidence Vault', icon: Fingerprint },
  { id: 'custody', label: 'Chain of Custody', icon: Link },
  { id: 'timeline', label: 'Forensic Timeline', icon: Clock },
  { id: 'recovery', label: 'Recovery Center', icon: HardDrive },
  { id: 'reports', label: 'Acceptance Reports', icon: FileText },
]

export default function AppLayout({
  activePage,
  onNavigate,
  health,
  onRefresh,
  refreshing,
  children,
}) {
  const [menuOpen, setMenuOpen] = useState(false)
  const { can } = useAuth()

  const administrationNavigation = [
    {
      id: 'users',
      label: 'User Management',
      icon: Users,
      permission: 'user:manage',
    },
    {
      id: 'audit',
      label: 'Security Audit',
      icon: ShieldAlert,
      permission: 'audit:read',
    },
  ].filter((item) => can(item.permission))

  const navigation = [
    ...investigationNavigation,
    ...administrationNavigation,
  ]

  const current = navigation.find(
    (item) => item.id === activePage,
  )

  const connected = health === 'healthy'

  return (
    <div className="app-shell">
      {menuOpen && (
        <button
          className="mobile-overlay"
          aria-label="Close navigation"
          onClick={() => setMenuOpen(false)}
        />
      )}

      <aside className={`sidebar ${menuOpen ? 'sidebar-open' : ''}`}>
        <div className="brand">
          <div className="brand-icon">
            <ShieldCheck size={29} />
          </div>

          <div>
            <strong>ForenRecover</strong>
            <small>FORENSICS & RECOVERY</small>
          </div>

          <button
            className="mobile-close icon-button"
            aria-label="Close menu"
            onClick={() => setMenuOpen(false)}
          >
            <X size={20} />
          </button>
        </div>

        <div className="workspace-label">
          Investigation workspace
        </div>

        <nav className="navigation" aria-label="Main navigation">
          {investigationNavigation.map(({ id, label, icon: Icon }) => (
            <button
              key={id}
              className={`nav-item ${activePage === id ? 'active' : ''}`}
              aria-current={activePage === id ? 'page' : undefined}
              onClick={() => {
                onNavigate(id)
                setMenuOpen(false)
              }}
            >
              <Icon size={19} />
              <span>{label}</span>
            </button>
          ))}

          {administrationNavigation.length > 0 && (
            <>
              <div className="workspace-label admin-nav-label">
                Administration
              </div>

              {administrationNavigation.map(
                ({ id, label, icon: Icon }) => (
                  <button
                    key={id}
                    className={`nav-item ${activePage === id ? 'active' : ''}`}
                    aria-current={activePage === id ? 'page' : undefined}
                    onClick={() => {
                      onNavigate(id)
                      setMenuOpen(false)
                    }}
                  >
                    <Icon size={19} />
                    <span>{label}</span>
                  </button>
                ),
              )}
            </>
          )}
        </nav>

        <div className="sidebar-footer">
          <div className="environment-card">
            <div className="connection-line">
              <span className={`status-dot ${connected ? 'online' : health === 'checking' ? 'checking' : 'offline'}`} />
              {connected
                ? 'Backend connected'
                : health === 'checking'
                  ? 'Checking backend'
                  : 'Backend unavailable'}
            </div>

            <small>{ENVIRONMENT_LABEL}</small>
            <small>ForenRecover v1.0.0</small>
          </div>
        </div>
      </aside>

      <main className="main-content">
        <header className="topbar">
          <div className="topbar-heading">
            <button
              className="mobile-menu icon-button"
              aria-label="Open navigation"
              onClick={() => setMenuOpen(true)}
            >
              <Menu size={23} />
            </button>

            <div>
              <h1>
                {activePage === 'overview'
                  ? 'Investigation Overview'
                  : current?.label}
              </h1>

              <p>Digital forensics and recovery intelligence</p>
            </div>
          </div>

          <button
            className="secondary-button"
            onClick={onRefresh}
            disabled={refreshing}
          >
            <RefreshCw
              size={16}
              className={refreshing ? 'spinning' : ''}
            />
            {refreshing ? 'Refreshing...' : 'Refresh'}
          </button>
        </header>

        <div className="page-content">
          {children}
        </div>

        <footer className="main-footer">
          ForenRecover · Research laboratory · Synthetic evidence only
        </footer>
      </main>
    </div>
  )
}
