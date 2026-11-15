export class ApiError extends Error {
  readonly status: number
  constructor(status: number, message: string) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

export type Params = Record<string, string | number | boolean | null | undefined>

function toQuery(params: Params | undefined): string {
  const search = new URLSearchParams()
  for (const [key, value] of Object.entries(params ?? {})) {
    if (value != null) search.set(key, String(value))
  }
  const text = search.toString()
  return text ? `?${text}` : ''
}

export const UNREACHABLE = 'Cannot reach the ScoutIQ API on port 8000. Start it with make api.'

async function request<T>(method: 'GET' | 'POST', path: string, params?: Params, body?: unknown): Promise<T> {
  let response: Response
  try {
    const init: RequestInit =
      body === undefined ? { method } : { method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }
    response = await fetch(`/api${path}${toQuery(params)}`, init)
  } catch {
    // status 0: the server never answered
    throw new ApiError(0, UNREACHABLE)
  }
  if (!response.ok) {
    let detail: string | null = null
    try {
      const body = await response.json()
      if (typeof body?.detail === 'string') detail = body.detail
    } catch {
      // not JSON: the dev proxy's own error page (502 when nothing listens on port 8000)
    }
    if (detail === null && response.status >= 500) throw new ApiError(0, UNREACHABLE)
    throw new ApiError(response.status, detail ?? `${response.status} ${response.statusText}`)
  }
  return (await response.json()) as T
}

export const apiGet = <T>(path: string, params?: Params) => request<T>('GET', path, params)
export const apiPost = <T>(path: string, params?: Params, body?: unknown) => request<T>('POST', path, params, body)
