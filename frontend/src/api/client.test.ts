import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApiError, UNREACHABLE, apiGet } from './client'

function respond(status: number, body: string, contentType = 'application/json') {
  vi.stubGlobal('fetch', vi.fn(async () => new Response(body, { status, headers: { 'Content-Type': contentType } })))
}

async function failure(): Promise<ApiError> {
  try {
    await apiGet('/teams/1/profile')
  } catch (error) {
    if (error instanceof ApiError) return error
    throw error
  }
  throw new Error('expected a failure')
}

afterEach(() => vi.unstubAllGlobals())

describe('apiGet', () => {
  it('returns the parsed body and drops null params', async () => {
    const fetch = vi.fn(async (_url: string) => new Response('{"ok":true}'))
    vi.stubGlobal('fetch', fetch)
    expect(await apiGet('/health', { last_n: 3, venue: undefined })).toEqual({ ok: true })
    expect(fetch.mock.calls[0][0]).toBe('/api/health?last_n=3')
  })

  it("passes a 404's detail through", async () => {
    respond(404, '{"detail":"Team 1 has no matches"}')
    expect(await failure()).toMatchObject({ status: 404, message: 'Team 1 has no matches' })
  })

  it('treats the dev proxy error page as the API being down', async () => {
    respond(502, '', 'text/plain')
    expect(await failure()).toMatchObject({ status: 0, message: UNREACHABLE })
  })

  it('treats a refused connection as the API being down', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => Promise.reject(new TypeError('Failed to fetch'))))
    expect(await failure()).toMatchObject({ status: 0, message: UNREACHABLE })
  })
})
