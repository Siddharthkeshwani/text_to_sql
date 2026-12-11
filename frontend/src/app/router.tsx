/* eslint-disable react-refresh/only-export-components */
import { lazy, Suspense } from 'react'
import { BarChart3, Database, History, LogOut, MessageSquare, ShieldCheck } from 'lucide-react'
import { createBrowserRouter, NavLink, Outlet, useLocation } from 'react-router-dom'
import { useState } from 'react'
import { AuthGuard, useProfile } from './AuthGuard'
import { AdminGuard } from './AdminGuard'
import { Skeleton } from '../components/ui/Skeleton'
import { Button } from '../components/ui/Button'
import { useToast } from '../components/ui/Toaster'
import { supabase } from '../lib/supabase'

const Ask = lazy(() => import('../pages/AskPage'))
const Login = lazy(() => import('../pages/LoginPage'))
const HistoryPage = lazy(() => import('../pages/HistoryPage'))
const Review = lazy(() => import('../pages/ReviewPage'))
const Schema = lazy(() => import('../pages/SchemaPage'))
const NotFound = lazy(() => import('../pages/NotFoundPage'))

const links = [
  { path: '/', label: 'Ask', short: 'Ask', icon: MessageSquare },
  { path: '/history', label: 'History', short: 'History', icon: History },
  { path: '/schema', label: 'Schema Explorer', short: 'Schema', icon: Database },
  { path: '/review', label: 'Review queue', short: 'Review', icon: ShieldCheck, admin: true },
]

function Workspace() {
  const profile = useProfile()
  const location = useLocation()
  const toast = useToast()
  const [signingOut, setSigningOut] = useState(false)
  const label = links.find(link => link.path === location.pathname)?.label ?? 'Workspace'

  async function signOut() {
    setSigningOut(true)
    try {
      const result = await supabase?.auth.signOut({ scope: 'local' })
      if (result?.error) toast('Sign-out failed. Try again.', 'error')
    } finally {
      setSigningOut(false)
    }
  }

  return (
    <div className="workspace">
      <a className="skip-link" href="#main">Skip to content</a>
      <aside className="sidebar">
        <NavLink to="/" className="brand">
          <span className="brand-mark"><BarChart3 size={19} aria-hidden /></span>
          AskDB
        </NavLink>
        <div className="sidebar-space">
          <span className="workspace-icon"><Database size={17} aria-hidden /></span>
          <span><strong>ShopSphere</strong><small>Demo workspace</small></span>
        </div>
        <nav aria-label="Workspace">
          {links.filter(link => !link.admin || profile.role === 'admin').map(({ path, label, short, icon: Icon }) => (
            <NavLink key={path} to={path} end={path === '/'} aria-label={label}>
              <Icon size={17} aria-hidden /><span className="nav-full">{label}</span><span className="nav-short">{short}</span>
            </NavLink>
          ))}
        </nav>
        <div className="sidebar-account">
          <span className="avatar" aria-hidden>{profile.email.slice(0, 1).toUpperCase()}</span>
          <div className="account-text"><strong title={profile.email}>{profile.email}</strong><small>{profile.role}</small></div>
          <Button variant="text" className="account-signout" busy={signingOut} aria-label="Sign out" onClick={() => void signOut()}>
            <LogOut size={17} aria-hidden />
          </Button>
        </div>
      </aside>
      <div className="workspace-body">
        <header className="topbar">
          <div><span>Workspace</span><span aria-hidden className="breadcrumb-divider">/</span><strong>{label}</strong></div>
          <span className="data-label"><ShieldCheck size={16} aria-hidden /> Read-only analytics</span>
        </header>
        <main id="main" className="content" tabIndex={-1}>
          <Suspense fallback={<Skeleton lines={5} />}><Outlet context={profile} /></Suspense>
        </main>
      </div>
    </div>
  )
}

export const router = createBrowserRouter([
  { path: '/login', element: <Suspense fallback={<div className="guard-screen"><Skeleton lines={4} /></div>}><Login /></Suspense> },
  {
    element: <AuthGuard />,
    children: [{
      element: <Workspace />,
      children: [
        { index: true, element: <Ask /> },
        { path: 'history', element: <HistoryPage /> },
        { path: 'schema', element: <Schema /> },
        { element: <AdminGuard />, children: [{ path: 'review', element: <Review /> }] },
        { path: '*', element: <NotFound /> },
      ],
    }],
  },
])
