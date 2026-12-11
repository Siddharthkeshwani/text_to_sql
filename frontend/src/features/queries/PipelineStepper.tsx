import { useEffect, useState } from 'react'
import { Check, Circle, Minus, TriangleAlert } from 'lucide-react'
import type { PipelineStep, QueryRun } from '../../types/api'
import { Spinner } from '../../components/ui/Spinner'
import { Card } from '../../components/ui/Card'

const stages = [
  { title: 'Understanding question', keys: ['input_guard'] },
  { title: 'Retrieving schema', keys: ['schema_retrieval'] },
  { title: 'Generating SQL', keys: ['llm_generation', 'sql_repair'] },
  { title: 'Validating and cost check', keys: ['sql_validation', 'cost_check'] },
  { title: 'AI review', keys: ['ai_review'] },
]

export function PipelineStepper({ run }: { run?: QueryRun }) {
  const [current, setCurrent] = useState(0)
  useEffect(() => {
    if (run) return
    const timer = window.setInterval(() => setCurrent(value => Math.min(value + 1, stages.length - 1)), 850)
    return () => window.clearInterval(timer)
  }, [run])

  const byName = new Map<string, PipelineStep>(run?.pipeline.map(step => [step.step, step]))
  return <Card className="pipeline-card" aria-label="Review pipeline" aria-busy={!run}>
    <h2>Review pipeline</h2>
    <ol className="step-list" aria-live="polite">
      {stages.map(({ title, keys }, index) => {
        const entries = keys.flatMap(key => { const step = byName.get(key); return step ? [step] : [] })
        const failed = run ? entries.some(step => !step.ok) && !entries.at(-1)?.ok : false
        const done = run ? entries.length > 0 && !failed : index < current
        const active = !run && index === current
        const Icon = done ? Check : failed ? TriangleAlert : run ? Minus : Circle
        return <li key={title} className={done ? 'step-done' : active ? 'step-active' : ''} aria-current={active ? 'step' : undefined}>
          <span className="step-icon">{active ? <Spinner /> : <Icon size={15} aria-hidden />}</span>
          <span><strong>{title}</strong><small>{entries.at(-1)?.detail ??
            (!run && active && index === 2 ? 'openai/gpt-oss-120b' : '')}</small></span>
          {entries.length > 0 && <small>{entries.reduce((sum, step) => sum + step.ms, 0)} ms</small>}
        </li>
      })}
    </ol>
  </Card>
}
