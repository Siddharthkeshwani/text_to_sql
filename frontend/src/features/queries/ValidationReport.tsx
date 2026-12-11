import { CheckCircle2, CircleAlert } from 'lucide-react'
import type { ValidationReport as Report } from '../../types/api'

export function ValidationReport({ report }: { report: Report }) {
  return <details className="validation">
    <summary>Validation report ({report.checks.length} checks)</summary>
    <ul>
      {report.checks.map((check, index) => {
        const Icon = check.passed ? CheckCircle2 : CircleAlert
        return <li key={check.name + index}>
          <Icon size={16} className={check.passed ? 'text-success' : 'text-warning'} aria-hidden />
          <span>{check.detail}</span>
        </li>
      })}
    </ul>
  </details>
}
