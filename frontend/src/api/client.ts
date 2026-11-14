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

async function request<T>(method: 'GET' | 'POST', path: string, params?: Params): Promise<T> {
  let response: Response
  try {
    response = await fetch(`/api${path}${toQuery(params)}`, { method })
  } catch {
    // status 0: the server never answered (it is not running, or the proxy has nothing to reach)
    throw new ApiError(0, 'Cannot reach the ScoutIQ API on port 8000. Start it with make api.')
  }
  if (!response.ok) {
    let message = `${response.status} ${response.statusText}`
    try {
      const body = await response.json()
      if (typeof body?.detail === 'string') message = body.detail
    } catch {
      // a proxy error page is not JSON; the dev proxy answers 500 when the backend is down
    }
    if (response.status >= 500 && message.startsWith('500')) {
      throw new ApiError(0, 'Cannot reach the ScoutIQ API on port 8000. Start it with make api.')
    }
    throw new ApiError(response.status, message)
  }
  return (await response.json()) as T
}

export const apiGet = <T>(path: string, params?: Params) => request<T>('GET', path, params)
export const apiPost = <T>(path: string, params?: Params) => request<T>('POST', path, params)
