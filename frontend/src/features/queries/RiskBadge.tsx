import { Badge } from '../../components/ui/Badge'
import type { Risk } from '../../types/api'

export function RiskBadge({ risk }: { risk: Risk | null }) {
  if (!risk) return null
  return <Badge tone={risk === 'low' ? 'green' : risk === 'medium' ? 'amber' : 'red'}>
    {risk.charAt(0).toUpperCase() + risk.slice(1)} risk
  </Badge>
}
