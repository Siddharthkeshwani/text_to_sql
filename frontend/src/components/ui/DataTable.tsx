import type { ReactNode } from 'react'
import { ChevronLeft, ChevronRight } from 'lucide-react'
import { Button } from './Button'

export function DataTable({ headings, children, label }: { headings: string[]; children: ReactNode; label: string }) {
  return <div className="table-scroll" role="region" aria-label={label} tabIndex={0}>
    <table className="table" aria-label={label}>
      <thead><tr>{headings.map((heading, i) => <th key={i} scope="col">{heading}</th>)}</tr></thead>
      <tbody>{children}</tbody>
    </table>
  </div>
}

export function Pagination({ page, size, total, hasMore, onPage, busy = false }:
  { page: number; size: number; total: number; hasMore: boolean; onPage: (page: number) => void; busy?: boolean }) {
  return <nav className="pagination" aria-label="Pagination">
    <span>{total ? (page - 1) * size + 1 : 0} to {Math.min(page * size, total)} of {total}</span>
    <div>
      <Button variant="secondary" aria-label="Previous page" disabled={page <= 1 || busy} onClick={() => onPage(page - 1)}>
        <ChevronLeft size={16} aria-hidden />
      </Button>
      <Button variant="secondary" aria-label="Next page" disabled={!hasMore || busy} onClick={() => onPage(page + 1)}>
        <ChevronRight size={16} aria-hidden />
      </Button>
    </div>
  </nav>
}
