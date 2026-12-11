import { useState } from 'react'
import type { FormEvent } from 'react'
import { ArrowRight } from 'lucide-react'
import { Button } from '../../components/ui/Button'
import { Input } from '../../components/ui/Input'
import { setupIssue, supabase } from '../../lib/supabase'

export function LoginForm() {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!supabase || busy) return
    setBusy(true)
    setError('')
    try {
      const response = await supabase.auth.signInWithPassword({ email: email.trim(), password })
      if (response.error) setError('Sign-in failed. Check your email and password and try again.')
    } catch {
      setError('Could not reach Supabase. Try again.')
    } finally {
      setBusy(false)
    }
  }

  return <form className="login-form" onSubmit={event => void submit(event)}>
    <label>Email <Input type="email" autoComplete="username" value={email}
      placeholder="you@company.com" onChange={event => setEmail(event.target.value)} required /></label>
    <label>Password <Input type="password" autoComplete="current-password" value={password}
      onChange={event => setPassword(event.target.value)} required /></label>
    {(error || setupIssue) && <p className="inline-error" role="alert">{error || 'Add a valid ' + setupIssue + ' to configure sign-in.'}</p>}
    <Button type="submit" busy={busy} disabled={Boolean(setupIssue)}>Sign in <ArrowRight size={16} aria-hidden /></Button>
  </form>
}
