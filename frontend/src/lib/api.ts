import { supabase } from './supabase'

export class ApiError extends Error {
  readonly code: string
  readonly status: number
  readonly retryAfter: number | null

  constructor(message: string, code: string, status: number, retryAfter: number | null = null) {
    super(message)
    this.name = 'ApiError'
    this.code = code
    this.status = status
    this.retryAfter = retryAfter
  }
}

let refreshing: Promise<string | null> | null = null

async function refreshToken() {
  if (!supabase) return null
  refreshing ??= supabase.auth.refreshSession()
    .then(({ data }) => data.session?.access_token ?? null)
    .catch(() => null)
    .finally(() => { refreshing = null })
  return refreshing
}

export async function api<T>(path: string, options: RequestInit = {}): Promise<T> {
  if (!supabase) throw new ApiError('Supabase is not configured.', 'configuration', 503)
  const { data: { session } } = await supabase.auth.getSession()
  const request = (token: string | null) => fetch('/api' + path, {
    ...options,
    headers: {
      Accept: 'application/json',
      ...(options.body ? { 'Content-Type': 'application/json' } : {}),
      ...(token ? { Authorization: 'Bearer ' + token } : {}),
    },
    cache: 'no-store',
  })
  let response = await request(session?.access_token ?? null)
  if (response.status === 401 && session) {
    const token = await refreshToken()
    if (token) response = await request(token)
    if (response.status === 401) await supabase.auth.signOut({ scope: 'local' })
  }
  const payload = await response.json().catch(() => null)
  if (!response.ok || payload == null) {
    const seconds = response.headers.get('retry-after')
    throw new ApiError(
      payload?.error?.message ?? 'The request could not be completed.',
      payload?.error?.code ?? 'request_error',
      response.status,
      seconds && /^\d+$/.test(seconds) ? Number(seconds) : null,
    )
  }
  return payload as T
}

export function errorMessage(error: unknown) {
  if (error instanceof ApiError && error.retryAfter) {
    return error.message + ' Retry in ' + error.retryAfter + 's.'
  }
  return error instanceof Error ? error.message : 'Something went wrong. Please try again.'
}
