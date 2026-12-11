import { Component } from 'react'
import type { ReactNode } from 'react'
import { EmptyState } from './EmptyState'

export class ErrorBoundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false }

  static getDerivedStateFromError() {
    return { failed: true }
  }

  render() {
    if (this.state.failed) return (
      <main className="guard-screen">
        <EmptyState title="AskDB could not load" detail="Reload the page to try again." retry={() => window.location.reload()} />
      </main>
    )
    return this.props.children
  }
}
