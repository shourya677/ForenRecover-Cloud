export const CSRF_COOKIE_NAME = 'forenrecover_csrf'

export const CSRF_HEADER_NAME = 'X-CSRF-Token'

export const SESSION_EXPIRED_EVENT =
  'forenrecover:session-expired'

const SAFE_METHODS = new Set([
  'GET',
  'HEAD',
  'OPTIONS',
])

export const ROLES = Object.freeze({
  ADMIN: 'ADMIN',
  ANALYST: 'ANALYST',
  VIEWER: 'VIEWER',
})

const READ_PERMISSIONS = Object.freeze([
  'dashboard:read',
  'case:read',
  'evidence:read',
  'custody:read',
  'custody:verify',
  'timeline:read',
  'correlation:read',
  'recovery:read',
  'report:read',
])

const INVESTIGATION_PERMISSIONS = Object.freeze([
  'case:create',
  'case:update',
  'evidence:acquire',
  'evidence:verify',
  'timeline:extract',
])

const ADMIN_PERMISSIONS = Object.freeze([
  'user:manage',
  'audit:read',
])

const ROLE_PERMISSIONS = Object.freeze({
  ADMIN: Object.freeze([
    ...READ_PERMISSIONS,
    ...INVESTIGATION_PERMISSIONS,
    ...ADMIN_PERMISSIONS,
  ]),

  ANALYST: Object.freeze([
    ...READ_PERMISSIONS,
    ...INVESTIGATION_PERMISSIONS,
  ]),

  VIEWER: READ_PERMISSIONS,
})

export function isKnownRole(role) {
  return Object.hasOwn(ROLE_PERMISSIONS, role)
}

export function hasPermission(role, permission) {
  if (!isKnownRole(role)) return false

  return ROLE_PERMISSIONS[role].includes(permission)
}

export function isSafeMethod(method = 'GET') {
  return SAFE_METHODS.has(
    String(method).toUpperCase(),
  )
}

export function readCsrfToken(
  cookieString = globalThis.document?.cookie ?? '',
) {
  const prefix = `${CSRF_COOKIE_NAME}=`

  const matches = cookieString
    .split(';')
    .map((part) => part.trim())
    .filter((part) => part.startsWith(prefix))

  if (matches.length !== 1) return null

  const token = matches[0].slice(prefix.length)

  if (!/^[A-Za-z0-9_-]{43}$/.test(token)) {
    return null
  }

  return token
}

export function requiresCsrf(method, path) {
  if (isSafeMethod(method)) return false

  if (path === '/auth/login') return false

  return true
}

export function isValidIdentity(identity) {
  return Boolean(
    identity &&
    typeof identity.id === 'string' &&
    /^USR-[a-f0-9]{32}$/.test(identity.id) &&
    typeof identity.username === 'string' &&
    identity.username.length > 0 &&
    isKnownRole(identity.role),
  )
}
