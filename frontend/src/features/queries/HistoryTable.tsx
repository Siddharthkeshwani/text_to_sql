import { Badge } from '../../components/ui/Badge'
import { DataTable } from '../../components/ui/DataTable'
import type { QueryRun } from '../../types/api'
import { dateLabel, statusLabel, statusTone } from '../../lib/utils'
import { RiskBadge } from './RiskBadge'

export function HistoryTable({ items, selected, onSelect, queue = false }: {
  items: QueryRun[]; selected: string | null; onSelect: (id: string) => void; queue?: boolean
}) {
  return <DataTable label={queue ? 'Queries needing admin approval' : 'Query history'}
    headings={['Question', 'Status', 'Risk', 'Model', 'Created']}>
    {items.map(run => <tr key={run.id} className={run.id === selected ? 'selected-row' : undefined}>
      <td><button type="button" className="row-button" aria-expanded={run.id === selected}
        onClick={() => onSelect(run.id)}>{run.question || 'Blocked question'}</button></td>
      <td><Badge tone={statusTone[run.status]}>{statusLabel[run.status]}</Badge></td>
      <td><RiskBadge risk={run.risk_level} /></td>
      <td>{run.model_used ?? (run.source === 'example_library' ? 'Example library' : '—')}</td>
      <td>{dateLabel(run.created_at)}</td>
    </tr>)}
  </DataTable>
}
