import type { Status } from '../types/api'

export const statusLabel: Record<Status, string> = {
  blocked: 'Blocked',
  pending_review: 'Pending review',
  needs_admin_approval: 'Needs admin approval',
  approved: 'Approved',
  rejected: 'Rejected',
  executed: 'Executed',
  failed: 'Failed',
}

export const statusTone: Record<Status, 'neutral' | 'green' | 'amber' | 'red'> = {
  blocked: 'red',
  pending_review: 'amber',
  needs_admin_approval: 'amber',
  approved: 'green',
  rejected: 'red',
  executed: 'green',
  failed: 'red',
}

export function dateLabel(date: string) {
  return new Intl.DateTimeFormat(undefined, {
    month: 'short', day: 'numeric', year: 'numeric', hour: 'numeric', minute: '2-digit',
  }).format(new Date(date))
}
