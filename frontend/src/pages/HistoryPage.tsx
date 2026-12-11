import { History, Search } from 'lucide-react'
import { useProfile } from '../app/AuthGuard'
import { Card } from '../components/ui/Card'
import { Pagination } from '../components/ui/DataTable'
import { EmptyState } from '../components/ui/EmptyState'
import { Input } from '../components/ui/Input'
import { Skeleton } from '../components/ui/Skeleton'
import { HistoryTable } from '../features/queries/HistoryTable'
import { PipelineStepper } from '../features/queries/PipelineStepper'
import { SqlReviewCard } from '../features/queries/SqlReviewCard'
import { useHistory, useRun } from '../features/queries/use-queries'
import { useDebounce } from '../hooks/use-debounce'
import { useUrlState } from '../hooks/use-url-state'
import { errorMessage } from '../lib/api'
import { statusLabel } from '../lib/utils'
import type { Status } from '../types/api'

const SIZE = 20

export default function HistoryPage() {
  const profile = useProfile()
  const { params, page, update } = useUrlState()
  const q = params.get('q')?.slice(0, 200) ?? ''
  const rawStatus = params.get('status')
  const status = rawStatus && Object.hasOwn(statusLabel, rawStatus) ? rawStatus as Status : undefined
  const scope = profile.role === 'admin' && params.get('scope') === 'all' ? 'all' : 'mine'
  const debounced = useDebounce(q)
  const history = useHistory({ q: debounced, status, scope, limit: SIZE, offset: (page - 1) * SIZE })
  const selected = params.get('run')
  const detail = useRun(selected)

  return <div className="page">
    <header className="page-heading"><h1>Query history</h1><p>Find generated SQL, review decisions and execution details.</p></header>
    <Card className="list-card">
      <div className="list-filters">
        <label className="search-control"><Search size={17} aria-hidden />
          <Input type="search" aria-label="Search questions" placeholder="Search questions" value={q} maxLength={200}
            onChange={event => update({ q: event.target.value, page: 1, run: null }, true)} />
        </label>
        <select className="input" aria-label="Filter by status" value={status ?? ''}
          onChange={event => update({ status: event.target.value, page: 1, run: null })}>
          <option value="">All statuses</option>
          {Object.entries(statusLabel).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
        </select>
        {profile.role === 'admin' && <select className="input" aria-label="Filter by user scope" value={scope}
          onChange={event => update({ scope: event.target.value === 'all' ? 'all' : null, page: 1, run: null })}>
          <option value="mine">My queries</option><option value="all">All users</option>
        </select>}
      </div>
      {history.isPending ? <Skeleton lines={6} /> : history.error ?
        <EmptyState title="Could not load history" detail={errorMessage(history.error)} retry={() => void history.refetch()} /> :
        history.data ? <>
          {history.data.items.length ? <HistoryTable items={history.data.items} selected={selected}
            onSelect={id => update({ run: selected === id ? null : id })} /> :
            <EmptyState title="No matching queries" detail="New queries appear here after generation." icon={<History size={20} aria-hidden />} />}
          {Boolean(history.data.total || page > 1) && <Pagination page={page} size={SIZE} total={history.data.total}
            hasMore={history.data.has_more} busy={history.isPlaceholderData || q !== debounced}
            onPage={next => update({ page: next, run: null })} />}
        </> : null}
    </Card>
    {selected && <div className="review-stack">
      {detail.isPending ? <Skeleton lines={5} /> : detail.error ?
        <EmptyState title="Could not open query" detail={errorMessage(detail.error)} retry={() => void detail.refetch()} /> :
        detail.data && <>
          <SqlReviewCard key={detail.data.id} run={detail.data} isAdmin={profile.role === 'admin'} />
          <PipelineStepper run={detail.data} />
        </>}
    </div>}
  </div>
}
