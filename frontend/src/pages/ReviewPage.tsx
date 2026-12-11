import { ShieldCheck } from 'lucide-react'
import { Card } from '../components/ui/Card'
import { Pagination } from '../components/ui/DataTable'
import { EmptyState } from '../components/ui/EmptyState'
import { Skeleton } from '../components/ui/Skeleton'
import { HistoryTable } from '../features/queries/HistoryTable'
import { SqlReviewCard } from '../features/queries/SqlReviewCard'
import { useHistory, useRun } from '../features/queries/use-queries'
import { useUrlState } from '../hooks/use-url-state'
import { errorMessage } from '../lib/api'

const SIZE = 20

export default function ReviewPage() {
  const { params, page, update } = useUrlState()
  const selected = params.get('run')
  const reviews = useHistory({ status: 'needs_admin_approval', scope: 'all', limit: SIZE, offset: (page - 1) * SIZE })
  const detail = useRun(selected)
  return <div className="page">
    <header className="page-heading"><h1>Review queue</h1><p>Check high-risk SQL and record an approval or rejection.</p></header>
    <Card className="list-card">
      {reviews.isPending ? <Skeleton lines={6} /> : reviews.error ?
        <EmptyState title="Could not load the queue" detail={errorMessage(reviews.error)} retry={() => void reviews.refetch()} /> :
        reviews.data ? <>
          {reviews.data.items.length ? <HistoryTable items={reviews.data.items} queue selected={selected}
            onSelect={id => update({ run: selected === id ? null : id })} /> :
            <EmptyState title="All caught up" detail="Queries that require admin approval will appear here."
              icon={<ShieldCheck size={22} aria-hidden />} />}
          {Boolean(reviews.data.total || page > 1) && <Pagination page={page} size={SIZE} total={reviews.data.total}
            hasMore={reviews.data.has_more} busy={reviews.isPlaceholderData} onPage={next => update({ page: next, run: null })} />}
        </> : null}
    </Card>
    {selected && (detail.isPending ? <Skeleton lines={5} /> : detail.error ?
      <EmptyState title="Could not open query" detail={errorMessage(detail.error)} retry={() => void detail.refetch()} /> :
      detail.data && <SqlReviewCard key={detail.data.id} run={detail.data} isAdmin queue />)}
  </div>
}
