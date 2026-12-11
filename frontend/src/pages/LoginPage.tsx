import { BarChart3, Database, ShieldCheck } from 'lucide-react'
import { Navigate, useLocation } from 'react-router-dom'
import { Skeleton } from '../components/ui/Skeleton'
import { LoginForm } from '../features/auth/LoginForm'
import { useSession } from '../features/auth/use-session'
import { supabaseHost } from '../lib/supabase'

export default function LoginPage() {
  const { session, loading } = useSession()
  const location = useLocation()
  const from = location.state?.from
  if (session) return <Navigate replace to={typeof from === 'string' && /^\/(?!\/)/.test(from) ? from : '/'} />

  return <main className="login-page">
    <section className="login-intro">
      <div className="brand"><span className="brand-mark"><BarChart3 size={21} aria-hidden /></span>AskDB</div>
      <div className="login-intro-body">
        <Database size={30} aria-hidden />
        <h1>ShopSphere analytics</h1>
        <p>Ask a question in plain English. Review the SQL before it runs.</p>
      </div>
      <div className="login-intro-footer"><ShieldCheck size={17} aria-hidden /> Read-only database access</div>
    </section>
    <section className="login-content" aria-labelledby="login-heading">
      <div className="login-inner">
        <h2 id="login-heading">Sign in</h2>
        <p>Use your ShopSphere workspace account.</p>
        {loading ? <Skeleton lines={4} /> : <LoginForm />}
        {import.meta.env.DEV && supabaseHost && <small className="login-host">Supabase project · {supabaseHost}</small>}
      </div>
    </section>
  </main>
}
