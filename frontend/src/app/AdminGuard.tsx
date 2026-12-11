import { Outlet } from 'react-router-dom'
import { EmptyState } from '../components/ui/EmptyState'
import { useProfile } from './AuthGuard'

export function AdminGuard() {
  const profile = useProfile()
  if (profile.role !== 'admin') {
    return <EmptyState title="Admin access required" detail="The review queue is available to workspace admins." />
  }
  return <Outlet context={profile} />
}
