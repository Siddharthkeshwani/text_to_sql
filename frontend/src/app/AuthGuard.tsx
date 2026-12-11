/* eslint-disable react-refresh/only-export-components */
import { Navigate, Outlet, useLocation, useOutletContext } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { useSession } from '../features/auth/use-session'
import { api, errorMessage } from '../lib/api'
import type { Profile } from '../types/api'
import { Skeleton } from '../components/ui/Skeleton'
import { EmptyState } from '../components/ui/EmptyState'
import { supabase } from '../lib/supabase'
import { Button } from '../components/ui/Button'

export function AuthGuard() {
  const { session, loading } = useSession()
  const location = useLocation()
  const profile = useQuery({
    queryKey: ['profile', session?.user.id],
    queryFn: ({ signal }) => api<Profile>('/me', { signal }),
    enabled: Boolean(session) && !loading,
  })

  if (loading || (session && profile.isPending)) return <div className="guard-screen"><Skeleton lines={3} /></div>
  if (!session) return <Navigate to="/login" replace state={{ from: location.pathname + location.search }} />
  if (profile.error || !profile.data) {
    return (
      <div className="guard-screen">
        <EmptyState title="Workspace unavailable" detail={errorMessage(profile.error)} retry={() => void profile.refetch()} />
        <Button variant="text" onClick={() => void supabase?.auth.signOut({ scope: 'local' })}>Sign out</Button>
      </div>
    )
  }
  return <Outlet context={profile.data} />
}

export function useProfile() {
  return useOutletContext<Profile>()
}
