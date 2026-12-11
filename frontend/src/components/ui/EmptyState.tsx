import type { ReactNode } from 'react'
import { Button } from './Button'
export function EmptyState({ title, detail, retry, icon }: { title: string; detail?: string; retry?: () => void; icon?: ReactNode }) {
  return <div className="empty-state" role={retry ? 'alert' : undefined}>
    {icon && <div className="surface-icon">{icon}</div>}
    <strong>{title}</strong>
    {detail && <p>{detail}</p>}
    {retry && <Button variant="secondary" onClick={retry}>Retry</Button>}
  </div>
}
