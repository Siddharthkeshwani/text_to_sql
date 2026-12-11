import { Link } from 'react-router-dom'
import { SearchX } from 'lucide-react'
import { EmptyState } from '../components/ui/EmptyState'

export default function NotFoundPage() {
  return <div className="not-found">
    <EmptyState title="Page not found" detail="This workspace page is unavailable." icon={<SearchX size={21} aria-hidden />} />
    <Link to="/" className="button button-primary">Back to Ask</Link>
  </div>
}
