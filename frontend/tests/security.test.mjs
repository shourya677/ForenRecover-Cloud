import test from 'node:test'
import assert from 'node:assert/strict'

import {
  readCsrfToken,
  requiresCsrf,
  isSafeMethod,
  isKnownRole,
  hasPermission,
  isValidIdentity,
} from '../src/auth/security.js'

const token = 'A'.repeat(43)

test('valid CSRF cookie is extracted', () => {
  assert.equal(
    readCsrfToken(
      `other=value; forenrecover_csrf=${token}`,
    ),
    token,
  )
})

test('missing CSRF cookie returns null', () => {
  assert.equal(
    readCsrfToken('other=value'),
    null,
  )
})

test('empty cookie returns null', () => {
  assert.equal(readCsrfToken(''), null)
})

test('malformed CSRF token rejected', () => {
  assert.equal(
    readCsrfToken('forenrecover_csrf=invalid'),
    null,
  )
})

test('duplicate CSRF cookies rejected', () => {
  assert.equal(
    readCsrfToken(
      `forenrecover_csrf=${token}; forenrecover_csrf=${token}`,
    ),
    null,
  )
})

test('similar cookie name is not accepted', () => {
  assert.equal(
    readCsrfToken(
      `other_forenrecover_csrf=${token}`,
    ),
    null,
  )
})

test('session cookie is not treated as CSRF token', () => {
  assert.equal(
    readCsrfToken(
      `forenrecover_session=${token}`,
    ),
    null,
  )
})

test('safe HTTP methods classified correctly', () => {
  for (const method of ['GET', 'HEAD', 'OPTIONS']) {
    assert.equal(isSafeMethod(method), true)
  }
})

test('unsafe HTTP methods classified correctly', () => {
  for (const method of ['POST', 'PATCH', 'PUT', 'DELETE']) {
    assert.equal(isSafeMethod(method), false)
  }
})

test('HTTP method classification is case insensitive', () => {
  assert.equal(isSafeMethod('get'), true)
  assert.equal(isSafeMethod('post'), false)
})

test('login does not require existing CSRF token', () => {
  assert.equal(
    requiresCsrf('POST', '/auth/login'),
    false,
  )
})

test('logout requires CSRF token', () => {
  assert.equal(
    requiresCsrf('POST', '/auth/logout'),
    true,
  )
})

test('logout all requires CSRF token', () => {
  assert.equal(
    requiresCsrf('POST', '/auth/logout-all'),
    true,
  )
})

test('investigation mutations require CSRF token', () => {
  assert.equal(
    requiresCsrf('POST', '/cases'),
    true,
  )

  assert.equal(
    requiresCsrf('PATCH', '/cases/mock/status'),
    true,
  )
})

test('read-only requests do not require CSRF token', () => {
  assert.equal(
    requiresCsrf('GET', '/dashboard'),
    false,
  )
})

test('three supported roles are recognized', () => {
  for (const role of ['ADMIN', 'ANALYST', 'VIEWER']) {
    assert.equal(isKnownRole(role), true)
  }
})

test('unknown roles rejected', () => {
  for (const role of [
    'SUPERADMIN',
    'admin',
    'constructor',
    '__proto__',
    null,
  ]) {
    assert.equal(isKnownRole(role), false)
  }
})

test('administrator management permissions granted', () => {
  assert.equal(
    hasPermission('ADMIN', 'user:manage'),
    true,
  )

  assert.equal(
    hasPermission('ADMIN', 'audit:read'),
    true,
  )
})

test('analyst management permissions denied', () => {
  assert.equal(
    hasPermission('ANALYST', 'user:manage'),
    false,
  )

  assert.equal(
    hasPermission('ANALYST', 'audit:read'),
    false,
  )
})

test('analyst investigation permissions granted', () => {
  assert.equal(
    hasPermission('ANALYST', 'case:create'),
    true,
  )

  assert.equal(
    hasPermission('ANALYST', 'evidence:verify'),
    true,
  )
})

test('viewer investigation mutations denied', () => {
  for (const permission of [
    'case:create',
    'case:update',
    'evidence:acquire',
    'evidence:verify',
    'timeline:extract',
    'user:manage',
    'audit:read',
  ]) {
    assert.equal(
      hasPermission('VIEWER', permission),
      false,
    )
  }
})

test('viewer read-only verification granted', () => {
  assert.equal(
    hasPermission('VIEWER', 'custody:verify'),
    true,
  )
})

test('unknown permissions denied', () => {
  assert.equal(
    hasPermission('ADMIN', 'unknown:permission'),
    false,
  )
})

test('valid identity accepted', () => {
  assert.equal(
    isValidIdentity({
      id: `USR-${'a'.repeat(32)}`,
      username: 'test-admin',
      role: 'ADMIN',
    }),
    true,
  )
})

test('malformed identities rejected', () => {
  for (const identity of [
    null,
    {},
    {
      id: 'invalid',
      username: 'test',
      role: 'ADMIN',
    },
    {
      id: `USR-${'a'.repeat(32)}`,
      username: 'test',
      role: 'SUPERADMIN',
    },
  ]) {
    assert.equal(
      isValidIdentity(identity),
      false,
    )
  }
})
