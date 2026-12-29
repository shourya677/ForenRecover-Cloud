import {
  readCsrfToken,
  requiresCsrf,
  CSRF_HEADER_NAME,
  SESSION_EXPIRED_EVENT,
} from '../auth/security.js'

const API_BASE = '/api'

let sessionGeneration = 0

export function advanceSessionGeneration() {
  sessionGeneration += 1
}

export class ApiError extends Error {
  constructor(message, status = 0, details = null) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.details = details
  }
}

function getErrorMessage(payload, status) {
  if (typeof payload?.detail === 'string') {
    return payload.detail
  }

  if (Array.isArray(payload?.detail)) {
    return payload.detail
      .map((item) => {
        const field = item.loc?.join('.') || 'request'
        return `${field}: ${item.msg || 'Invalid value'}`
      })
      .join('; ')
  }

  return `Request failed with HTTP ${status}`
}

async function request(path, options = {}) {
  const {
    method = 'GET',
    body,
    signal,
    headers: suppliedHeaders,
  } = options

  const generation = sessionGeneration

  const headers = new Headers(suppliedHeaders)

  if (requiresCsrf(method, path)) {
    const token = readCsrfToken()

    if (token) {
      headers.set(CSRF_HEADER_NAME, token)
    }
  }

  headers.set('Accept', 'application/json')

  let requestBody

  if (body instanceof FormData) {
    requestBody = body
  } else if (body !== undefined) {
    headers.set('Content-Type', 'application/json')
    requestBody = JSON.stringify(body)
  }

  let response

  try {
    response = await fetch(`${API_BASE}${path}`, {
      method,
      headers,
      body: requestBody,
      signal,
      cache: 'no-store',
      credentials: 'same-origin',
    })
  } catch (error) {
    if (error.name === 'AbortError') {
      throw error
    }

    throw new ApiError(
      'Unable to connect to the ForenRecover backend.',
    )
  }

  if (
    response.status === 401 &&
    path !== '/auth/login' &&
    path !== '/auth/me' &&
    generation === sessionGeneration &&
    !signal?.aborted
  ) {
    globalThis.window?.dispatchEvent(
      new Event(SESSION_EXPIRED_EVENT),
    )
  }

  const contentType =
    response.headers.get('content-type') || ''

  let payload = null

  if (response.status !== 204) {
    if (contentType.includes('application/json')) {
      try {
        payload = await response.json()
      } catch (error) {
        if (error.name === 'AbortError') {
          throw error
        }

        throw new ApiError(
          'Invalid JSON response from backend.',
          response.status,
        )
      }
    } else {
      await response.text()
    }
  }

  if (!response.ok) {
    throw new ApiError(
      getErrorMessage(payload, response.status),
      response.status,
      payload?.detail ?? null,
    )
  }

  if (response.status !== 204 && payload === null) {
    throw new ApiError(
      'Unexpected response format from backend.',
      response.status,
    )
  }

  return payload
}

const encode = (value) =>
  encodeURIComponent(String(value))

export const api = {
  login: (username, password, signal) =>
    request('/auth/login', {
      method: 'POST',
      body: { username, password },
      signal,
    }),

  me: (signal) =>
    request('/auth/me', { signal }),

  logout: (signal) =>
    request('/auth/logout', {
      method: 'POST',
      signal,
    }),

  logoutAll: (signal) =>
    request('/auth/logout-all', {
      method: 'POST',
      signal,
    }),

  users: (signal) =>
    request('/users', { signal }),

  createUser: (data, signal) =>
    request('/users', {
      method: 'POST',
      body: data,
      signal,
    }),

  updateUserRole: (userId, role, signal) =>
    request(`/users/${encode(userId)}/role`, {
      method: 'PATCH',
      body: { role },
      signal,
    }),

  updateUserStatus: (userId, isActive, signal) =>
    request(`/users/${encode(userId)}/status`, {
      method: 'PATCH',
      body: { is_active: isActive },
      signal,
    }),

  securityAudit: (filters = {}, signal) => {
    const params = new URLSearchParams()

    for (const key of [
      'limit', 'offset', 'action', 'outcome',
    ]) {
      if (
        filters[key] !== undefined &&
        filters[key] !== ''
      ) {
        params.set(key, String(filters[key]))
      }
    }

    return request(
      `/security/audit?${params.toString()}`,
      { signal },
    )
  },

  health: (signal) =>
    request('/health', { signal }),

  dashboard: (signal) =>
    request('/dashboard', { signal }),

  cases: (signal) =>
    request('/cases', { signal }),

  caseById: (caseId, signal) =>
    request(`/cases/${encode(caseId)}`, { signal }),

  createCase: (data, signal) =>
    request('/cases', {
      method: 'POST',
      body: data,
      signal,
    }),

  updateCaseStatus: (caseId, status, signal) =>
    request(`/cases/${encode(caseId)}/status`, {
      method: 'PATCH',
      body: { status },
      signal,
    }),

  evidence: (caseId, signal) =>
    request(`/cases/${encode(caseId)}/evidence`, {
      signal,
    }),

  evidenceById: (evidenceId, signal) =>
    request(`/evidence/${encode(evidenceId)}`, {
      signal,
    }),

  acquireEvidence: (
    caseId,
    file,
    actor,
    source = 'Synthetic laboratory',
    signal,
  ) => {
    const body = new FormData()

    body.append('file', file)
    body.append('actor', actor)
    body.append('source', source)

    return request(
      `/cases/${encode(caseId)}/evidence`,
      {
        method: 'POST',
        body,
        signal,
      },
    )
  },

  verifyEvidence: (evidenceId, actor, signal) =>
    request(`/evidence/${encode(evidenceId)}/verify`, {
      method: 'POST',
      body: { actor },
      signal,
    }),

  custody: (evidenceId, signal) =>
    request(`/evidence/${encode(evidenceId)}/custody`, {
      signal,
    }),

  verifyCustody: (evidenceId, signal) =>
    request(
      `/evidence/${encode(evidenceId)}/custody/verify`,
      { signal },
    ),

  extractTimeline: (evidenceId, actor, signal) =>
    request(
      `/evidence/${encode(evidenceId)}/timeline`,
      {
        method: 'POST',
        body: { actor },
        signal,
      },
    ),

  timeline: (caseId, signal) =>
    request(`/cases/${encode(caseId)}/timeline`, {
      signal,
    }),

  correlations: (caseId, windowSeconds = 300, signal) =>
    request(
      `/cases/${encode(caseId)}/correlations` +
      `?window_seconds=${encode(windowSeconds)}`,
      { signal },
    ),

  recoveryDrills: (signal) =>
    request('/recovery/drills', { signal }),

  recoveryDrill: (drillId, signal) =>
    request(`/recovery/drills/${encode(drillId)}`, {
      signal,
    }),

  recoveryStatistics: (signal) =>
    request('/recovery/statistics', { signal }),

  acceptanceReport: (signal) =>
    request('/reports/acceptance', { signal }),
}
