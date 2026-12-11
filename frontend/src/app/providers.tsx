import { useState } from 'react'
import type { ReactNode } from 'react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { Toaster } from '../components/ui/Toaster'
import { useSession } from '../features/auth/use-session'

function Client({ children }: { children: ReactNode }) {
  const [client] = useState(() => new QueryClient({
    defaultOptions: { queries: { retry: false, staleTime: 15_000, refetchOnWindowFocus: false } },
  }))
  return <QueryClientProvider client={client}><Toaster>{children}</Toaster></QueryClientProvider>
}

export function Providers({ children }: { children: ReactNode }) {
  const { session } = useSession()
  return <Client key={session?.user.id ?? 'signed-out'}>{children}</Client>
}
