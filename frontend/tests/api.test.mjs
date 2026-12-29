import test from 'node:test'
import assert from 'node:assert/strict'
import { api, ApiError } from '../src/api/client.js'

function jsonResponse(data, status = 200) {
  return new Response(JSON.stringify(data), {
    status,
    headers: {
      'Content-Type': 'application/json',
    },
  })
}

async function withFetch(mock, operation) {
  const original = globalThis.fetch

  globalThis.fetch = mock

  try {
    await operation()
  } finally {
    globalThis.fetch = original
  }
}

test('health endpoint returns JSON', async () => {
  await withFetch(
    async (url) => {
      assert.equal(url, '/api/health')
      return jsonResponse({ status: 'healthy' })
    },
    async () => {
      assert.equal(
        (await api.health()).status,
        'healthy',
      )
    },
  )
})

test('dashboard endpoint uses GET', async () => {
  await withFetch(
    async (url, options) => {
      assert.equal(url, '/api/dashboard')
      assert.equal(options.method, 'GET')
      return jsonResponse({ counts: {} })
    },
    async () => {
      await api.dashboard()
    },
  )
})

test('case identifiers are URL encoded', async () => {
  await withFetch(
    async (url) => {
      assert.equal(url, '/api/cases/a%2Fb%20c')
      return jsonResponse({})
    },
    async () => {
      await api.caseById('a/b c')
    },
  )
})

test('case creation sends JSON POST', async () => {
  const payload = {
    title: 'Mock case',
    investigator: 'Test actor',
  }

  await withFetch(
    async (url, options) => {
      assert.equal(url, '/api/cases')
      assert.equal(options.method, 'POST')
      assert.deepEqual(JSON.parse(options.body), payload)

      assert.equal(
        new Headers(options.headers).get('Content-Type'),
        'application/json',
      )

      return jsonResponse({ id: 'mock-case' }, 201)
    },
    async () => {
      const result = await api.createCase(payload)
      assert.equal(result.id, 'mock-case')
    },
  )
})

test('case status update uses PATCH', async () => {
  await withFetch(
    async (url, options) => {
      assert.equal(url, '/api/cases/mock/status')
      assert.equal(options.method, 'PATCH')

      assert.deepEqual(JSON.parse(options.body), {
        status: 'INVESTIGATING',
      })

      return jsonResponse({})
    },
    async () => {
      await api.updateCaseStatus(
        'mock',
        'INVESTIGATING',
      )
    },
  )
})

test('evidence acquisition sends multipart data', async () => {
  const file = new File(
    ['synthetic evidence'],
    'mock.txt',
    { type: 'text/plain' },
  )

  await withFetch(
    async (url, options) => {
      assert.equal(url, '/api/cases/mock/evidence')
      assert.equal(options.method, 'POST')
      assert.ok(options.body instanceof FormData)

      assert.equal(
        options.body.get('file').name,
        'mock.txt',
      )

      assert.equal(
        options.body.get('actor'),
        'Test actor',
      )

      assert.equal(
        options.body.get('source'),
        'Synthetic laboratory',
      )

      assert.equal(
        new Headers(options.headers).has('Content-Type'),
        false,
      )

      return jsonResponse({}, 201)
    },
    async () => {
      await api.acquireEvidence(
        'mock',
        file,
        'Test actor',
      )
    },
  )
})

test('custody verification is read-only', async () => {
  await withFetch(
    async (url, options) => {
      assert.equal(
        url,
        '/api/evidence/mock/custody/verify',
      )

      assert.equal(options.method, 'GET')

      return jsonResponse({ valid: true })
    },
    async () => {
      assert.equal(
        (await api.verifyCustody('mock')).valid,
        true,
      )
    },
  )
})

test('correlation window is passed correctly', async () => {
  await withFetch(
    async (url) => {
      const parsed = new URL(
        url,
        'http://localhost',
      )

      assert.equal(
        parsed.pathname,
        '/api/cases/mock/correlations',
      )

      assert.equal(
        parsed.searchParams.get('window_seconds'),
        '300',
      )

      return jsonResponse([])
    },
    async () => {
      await api.correlations('mock', 300)
    },
  )
})

test('HTTP 404 becomes ApiError', async () => {
  await withFetch(
    async () =>
      jsonResponse({ detail: 'Case not found' }, 404),
    async () => {
      await assert.rejects(
        api.caseById('missing'),
        (error) =>
          error instanceof ApiError &&
          error.status === 404 &&
          error.message.includes('Case not found'),
      )
    },
  )
})

test('HTTP 422 validation error is handled', async () => {
  await withFetch(
    async () =>
      jsonResponse({
        detail: [{
          loc: ['body', 'title'],
          msg: 'Field required',
          type: 'missing',
        }],
      }, 422),
    async () => {
      await assert.rejects(
        api.createCase({}),
        (error) =>
          error instanceof ApiError &&
          error.status === 422 &&
          error.message.includes('Field required'),
      )
    },
  )
})

test('network failure becomes ApiError', async () => {
  await withFetch(
    async () => {
      throw new TypeError('Mock network failure')
    },
    async () => {
      await assert.rejects(
        api.health(),
        (error) =>
          error instanceof ApiError &&
          error.status === 0,
      )
    },
  )
})

test('request cancellation is preserved', async () => {
  const controller = new AbortController()

  controller.abort()

  await withFetch(
    async (url, options) => {
      assert.equal(options.signal, controller.signal)
      throw new DOMException('Aborted', 'AbortError')
    },
    async () => {
      await assert.rejects(
        api.health(controller.signal),
        (error) => error.name === 'AbortError',
      )
    },
  )
})

test('invalid successful response is rejected', async () => {
  await withFetch(
    async () =>
      new Response('<html>Invalid response</html>', {
        status: 200,
        headers: {
          'Content-Type': 'text/html',
        },
      }),
    async () => {
      await assert.rejects(
        api.health(),
        (error) => error instanceof ApiError,
      )
    },
  )
})

test('acceptance reporting uses GET', async () => {
  await withFetch(
    async (url, options) => {
      assert.equal(url, '/api/reports/acceptance')
      assert.equal(options.method, 'GET')

      return jsonResponse({
        report_type: 'HISTORICAL_ACCEPTANCE',
      })
    },
    async () => {
      const result = await api.acceptanceReport()

      assert.equal(
        result.report_type,
        'HISTORICAL_ACCEPTANCE',
      )
    },
  )
})
