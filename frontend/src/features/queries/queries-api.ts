import { api } from '../../lib/api'
import type { Execution, Page, QueryRun, Status } from '../../types/api'

export interface Filters {
  q?: string
  status?: Status
  offset?: number
  limit?: number
  scope?: 'mine' | 'all'
}

export const generateQuery = (question: string) => api<QueryRun>('/queries/generate', {
  method: 'POST', body: JSON.stringify({ question }),
})
export const getQuery = (id: string, signal?: AbortSignal) => api<QueryRun>('/queries/' + encodeURIComponent(id), { signal })
export const listQueries = (filters: Filters, signal?: AbortSignal) => {
  const params = new URLSearchParams()
  Object.entries(filters).forEach(([key, value]) => { if (value !== undefined && value !== '') params.set(key, String(value)) })
  return api<Page<QueryRun>>('/queries?' + params.toString(), { signal })
}
export const approveQuery = ({ id, sql, note }: { id: string; sql?: string; note?: string }) => api<QueryRun>(
  '/queries/' + id + '/approve', { method: 'POST', body: JSON.stringify({ edited_sql: sql, note }) },
)
export const rejectQuery = ({ id, note }: { id: string; note?: string }) => api<QueryRun>(
  '/queries/' + id + '/reject', { method: 'POST', body: JSON.stringify({ note }) },
)
export const executeQuery = (id: string) => api<Execution>('/queries/' + id + '/execute', { method: 'POST' })
