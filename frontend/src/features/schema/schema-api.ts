import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { api } from '../../lib/api'
import type { Catalog, Kind, Page, SearchItem } from '../../types/api'

export function useCatalog() {
  return useQuery({ queryKey: ['catalog'], queryFn: ({ signal }) => api<Catalog>('/schema', { signal }), staleTime: 300_000 })
}

export function useSchemaSearch(q: string, kind: Kind | '', offset: number, limit: number) {
  const params = new URLSearchParams({ q, offset: String(offset), limit: String(limit) })
  if (kind) params.set('kind', kind)
  return useQuery({
    queryKey: ['schema-search', q, kind, offset, limit],
    queryFn: ({ signal }) => api<Page<SearchItem>>('/schema/search?' + params.toString(), { signal }),
    placeholderData: keepPreviousData,
  })
}
