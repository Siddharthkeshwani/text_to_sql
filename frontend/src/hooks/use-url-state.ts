import { useSearchParams } from 'react-router-dom'

export function useUrlState() {
  const [params, setParams] = useSearchParams()
  const rawPage = Number(params.get('page') ?? '1')
  const page = Number.isInteger(rawPage) && rawPage >= 1 && rawPage <= 50_000 ? rawPage : 1

  function update(values: Record<string, string | number | null>, replace = false) {
    setParams(previous => {
      const copy = new URLSearchParams(previous)
      for (const [key, value] of Object.entries(values)) {
        if (value === '' || value === null || (key === 'page' && value === 1)) copy.delete(key)
        else copy.set(key, String(value))
      }
      return copy
    }, { replace })
  }

  return { params, page, update }
}
