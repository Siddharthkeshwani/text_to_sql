import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { approveQuery, executeQuery, generateQuery, getQuery, listQueries, rejectQuery } from './queries-api'
import type { Filters } from './queries-api'
import type { QueryRun } from '../../types/api'

export function useHistory(filters: Filters) {
  return useQuery({
    queryKey: ['queries', filters], queryFn: ({ signal }) => listQueries(filters, signal),
    placeholderData: keepPreviousData,
  })
}

export function useRun(id: string | null) {
  return useQuery({
    queryKey: ['run', id], queryFn: ({ signal }) => getQuery(id!, signal), enabled: id !== null,
  })
}

export function useQueryActions() {
  const client = useQueryClient()
  function update(run: QueryRun) {
    client.setQueryData(['run', run.id], run)
    void client.invalidateQueries({ queryKey: ['queries'] })
  }

  const generate = useMutation({ mutationFn: generateQuery, onSuccess: update })
  const approve = useMutation({ mutationFn: approveQuery, onSuccess: update })
  const reject = useMutation({ mutationFn: rejectQuery, onSuccess: update })
  const execute = useMutation({
    mutationFn: executeQuery,
    onSettled: (_result, _error, id) => {
      void client.invalidateQueries({ queryKey: ['run', id] })
      void client.invalidateQueries({ queryKey: ['queries'] })
    },
  })
  return { generate, approve, reject, execute }
}
