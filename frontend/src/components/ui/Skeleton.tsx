export function Skeleton({ lines = 3 }: { lines?: number }) {
  return <div className="skeleton-card" role="status" aria-label="Loading">
    {Array.from({ length: lines }, (_, index) => <span className="skeleton-line" key={index} />)}
  </div>
}
