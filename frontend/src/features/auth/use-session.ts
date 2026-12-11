import { useSyncExternalStore } from 'react'
import type { Session } from '@supabase/supabase-js'
import { supabase } from '../../lib/supabase'

type State = { session: Session | null; loading: boolean }
let state: State = { session: null, loading: Boolean(supabase) }
const listeners = new Set<() => void>()

function publish(session: Session | null) {
  state = { session, loading: false }
  listeners.forEach(listener => listener())
}

supabase?.auth.onAuthStateChange((_event, session) => publish(session))

function subscribe(listener: () => void) {
  listeners.add(listener)
  return () => { listeners.delete(listener) }
}

export function useSession() {
  return useSyncExternalStore(subscribe, () => state)
}
