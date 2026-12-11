import { Search, Table2 } from 'lucide-react'
import { useState } from 'react'
import { Badge } from '../../components/ui/Badge'
import { Card } from '../../components/ui/Card'
import { Pagination } from '../../components/ui/DataTable'
import { EmptyState } from '../../components/ui/EmptyState'
import { Input } from '../../components/ui/Input'
import { Skeleton } from '../../components/ui/Skeleton'
import { useDebounce } from '../../hooks/use-debounce'
import { errorMessage } from '../../lib/api'
import type { Kind } from '../../types/api'
import { useCatalog, useSchemaSearch } from './schema-api'

const SIZE = 20
const labels: Record<Kind, string> = { table: 'Table', column: 'Column', glossary: 'Metric', example: 'Example' }

export function SchemaExplorer() {
  const [q, setQ] = useState('')
  const [kind, setKind] = useState<Kind | ''>('')
  const [page, setPage] = useState(1)
  const catalog = useCatalog()
  const debounced = useDebounce(q)
  const search = useSchemaSearch(debounced, kind, (page - 1) * SIZE, SIZE)
  const showCatalog = !q.trim() && !kind

  return <>
    <div className="list-filters schema-filters">
      <label className="search-control"><Search size={17} aria-hidden />
        <Input type="search" aria-label="Search the schema" placeholder="Search tables, columns, or metrics" value={q} maxLength={200}
          onChange={event => { setQ(event.target.value); setPage(1) }} />
      </label>
      <select className="input" aria-label="Filter schema entries" value={kind}
        onChange={event => { setKind(event.target.value as Kind | ''); setPage(1) }}>
        <option value="">All types</option>
        {Object.entries(labels).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
      </select>
    </div>
    {showCatalog ? catalog.isPending ? <Skeleton lines={6} /> : catalog.error ?
      <EmptyState title="Could not load the catalog" detail={errorMessage(catalog.error)} retry={() => void catalog.refetch()} /> :
      <div className="catalog-grid">
        {catalog.data?.tables.map(table => <Card className="catalog-card" key={table.name}>
          <div className="inline-title"><Table2 size={18} aria-hidden /><h2>{table.name}</h2></div>
          <p>{table.description}</p>
          <details>
            <summary>{table.columns.length} columns</summary>
            <dl>{table.columns.map(column => <div key={column.name}><dt><code>{column.name}</code>
              <Badge>{column.type}</Badge>{column.sensitive && <Badge tone="amber">Sensitive</Badge>}</dt>
              <dd>{column.description}</dd></div>)}</dl>
          </details>
        </Card>)}
      </div> : search.isPending ? <Skeleton lines={6} /> : search.error ?
      <EmptyState title="Search unavailable" detail={errorMessage(search.error)} retry={() => void search.refetch()} /> :
      search.data ? <Card className="list-card schema-results">
        {search.data.items.length ? <ul>{search.data.items.map(item =>
          <li key={item.kind + item.table + item.name}><div><strong>{item.table && item.kind === 'column' ? item.table + '.' : ''}{item.name}</strong>
            <p>{item.description}</p></div><Badge>{labels[item.kind]}</Badge></li>)}</ul> :
          <EmptyState title="No matches" detail="Try a different table, column or business term." />}
        {search.data.total > 0 && <Pagination page={page} size={SIZE} total={search.data.total}
          hasMore={search.data.has_more} onPage={setPage} busy={search.isPlaceholderData || debounced !== q} />}
      </Card> : null}
  </>
}
