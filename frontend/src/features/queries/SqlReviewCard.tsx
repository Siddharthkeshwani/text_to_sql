import { useId, useState } from 'react'
import { Code2, Pencil, Play, ShieldAlert } from 'lucide-react'
import { Link } from 'react-router-dom'
import { Button } from '../../components/ui/Button'
import { Card } from '../../components/ui/Card'
import { Badge } from '../../components/ui/Badge'
import { Textarea } from '../../components/ui/Textarea'
import { errorMessage } from '../../lib/api'
import { statusLabel, statusTone } from '../../lib/utils'
import { useToast } from '../../components/ui/Toaster'
import type { QueryRun } from '../../types/api'
import { RiskBadge } from './RiskBadge'
import { ValidationReport } from './ValidationReport'
import { useQueryActions } from './use-queries'
import { ResultsTable } from './ResultsTable'
import { Skeleton } from '../../components/ui/Skeleton'

export function SqlReviewCard({ run, isAdmin, queue = false, onRunChange }: {
  run: QueryRun; isAdmin: boolean; queue?: boolean; onRunChange?: (updated: QueryRun) => void
}) {
  const id = useId()
  const actions = useQueryActions()
  const toast = useToast()
  const [reviewed, setReviewed] = useState(false)
  const [edit, setEdit] = useState(false)
  const [sql, setSql] = useState(run.final_sql ?? '')
  const [note, setNote] = useState('')
  const [error, setError] = useState('')
  const [lastAction, setLastAction] = useState<'approve' | 'reject' | 'run' | null>(null)
  const busy = actions.approve.isPending || actions.reject.isPending || actions.execute.isPending
  const awaiting = run.status === 'pending_review' || run.status === 'needs_admin_approval'
  const canApprove = awaiting && (isAdmin || run.status !== 'needs_admin_approval')
  const canRun = !queue && (run.status === 'approved' || run.status === 'executed')

  async function action(kind: 'approve' | 'reject' | 'run') {
    setError('')
    setLastAction(kind)
    try {
      if (kind === 'approve') {
        const updated = await actions.approve.mutateAsync({ id: run.id, sql: edit ? sql : undefined, note: note.trim() || undefined })
        onRunChange?.(updated)
        if (updated.status === 'needs_admin_approval') {
          toast('Sent to the admin review queue.')
        } else if (queue) {
          toast('Query approved.')
        } else {
          setLastAction('run')
          await actions.execute.mutateAsync(run.id)
          toast('Query executed.')
        }
      } else if (kind === 'reject') {
        const updated = await actions.reject.mutateAsync({ id: run.id, note: note.trim() || undefined })
        onRunChange?.(updated)
        toast('Query rejected.')
      } else {
        await actions.execute.mutateAsync(run.id)
        toast('Query executed.')
      }
    } catch (failure) {
      setError(errorMessage(failure))
    }
  }

  return <div className="review-stack">
    <Card className="review-card">
      <div className="card-title">
        <div className="inline-title"><Code2 size={20} aria-hidden /><h2>SQL review</h2></div>
        <div className="badges"><RiskBadge risk={run.risk_level} /><Badge tone={statusTone[run.status]}>{statusLabel[run.status]}</Badge></div>
      </div>
      {run.status === 'blocked' ? <div className="notice" role="status">
        <ShieldAlert size={18} aria-hidden /><div><strong>Query blocked</strong>
          <p>{run.explanation}</p>{run.block_code && <code>{run.block_code}</code>}</div>
      </div> : <>
        {run.explanation && <p className="review-explanation">{run.edited && <strong>Original explanation. </strong>}{run.explanation}</p>}
        <div className="review-meta">
          {run.model_used && <span>{run.model_used}</span>}
          {run.source === 'example_library' && <span>Example library</span>}
          {run.confidence != null && <span>{Math.round(run.confidence * 100)}% confidence</span>}
          {run.edited && <span>Edited SQL</span>}
        </div>
        {run.fallback_chain.length > 1 && <details className="fallback">
          <summary>Model attempts ({run.fallback_chain.length})</summary>
          <ul>{run.fallback_chain.map((attempt, index) =>
            <li key={index}>{attempt.model} · {attempt.outcome.replaceAll('_', ' ')} · {attempt.ms} ms</li>)}</ul>
        </details>}
        {run.final_sql && <div className="sql-block">
          <div className="sql-toolbar"><span>PostgreSQL</span>
            {canApprove && !queue && <Button variant="text" disabled={busy} onClick={() => {
              setSql(run.final_sql ?? '')
              setEdit(value => !value)
              setReviewed(false)
            }}><Pencil size={14} aria-hidden />{edit ? 'Reset edits' : 'Edit SQL'}</Button>}
          </div>
          {edit && canApprove ? <Textarea aria-label="Edit SQL" className="sql-editor" value={sql} maxLength={4000}
            rows={7} disabled={busy} onChange={event => { setSql(event.target.value); setReviewed(false) }} /> :
            <pre tabIndex={0} aria-label="SQL to review"><code>{run.final_sql}</code></pre>}
        </div>}
        {run.risk_reasons.length > 0 && <ul className="risk-reasons">{run.risk_reasons.map(reason => <li key={reason}>{reason}</li>)}</ul>}
        {run.reviewer_verdict?.issues.length ? <details className="fallback"><summary>AI reviewer notes</summary>
          <ul>{run.reviewer_verdict.issues.map((issue, index) => <li key={index}>{issue}</li>)}</ul>
        </details> : null}
        {run.status === 'needs_admin_approval' && !isAdmin && <p className="notice">
          <ShieldAlert size={17} aria-hidden /> Waiting for admin approval. <Link to={'/history?run=' + run.id}>View in history</Link>
        </p>}
        {run.review_note && <p className="review-explanation">Review note · {run.review_note}</p>}
        {run.error_code && <p className="inline-error">Execution status · {run.error_code.replaceAll('_', ' ')}</p>}
      </>}
      {run.validation && <ValidationReport report={run.validation} />}
      {queue && awaiting && <label htmlFor={id + '-note'} className="form-field">Review note (optional)
        <Textarea id={id + '-note'} value={note} rows={2} maxLength={1000} disabled={busy}
          onChange={event => setNote(event.target.value)} placeholder="Add context for the query owner." />
      </label>}
      {(awaiting || canRun) && <div className="review-actions">
        {canApprove && <label className="checkbox-label"><input type="checkbox" checked={reviewed} disabled={busy}
          onChange={event => setReviewed(event.target.checked)} /> I reviewed this SQL</label>}
        <div>
          {awaiting && <Button variant="secondary" busy={actions.reject.isPending} disabled={busy}
            onClick={() => void action('reject')}>Reject</Button>}
          {canApprove && <Button busy={actions.approve.isPending || actions.execute.isPending}
            disabled={!reviewed || busy || (edit && !sql.trim())} onClick={() => void action('approve')}>
            {queue ? 'Approve' : 'Approve and run'}
          </Button>}
          {canRun && <Button busy={actions.execute.isPending} disabled={busy} onClick={() => void action('run')}>
            <Play size={15} aria-hidden />{run.status === 'executed' ? 'Run again' : 'Run query'}
          </Button>}
        </div>
      </div>}
      {error && <div className="inline-error action-error" role="alert">
        <span>{error}</span>
        {lastAction && (lastAction === 'run' ? canRun : lastAction === 'approve' ? canApprove && reviewed : awaiting) &&
          <Button variant="text" disabled={busy} onClick={() => void action(lastAction)}>Retry</Button>}
      </div>}
    </Card>
    {actions.execute.isPending ? <Skeleton lines={5} /> : actions.execute.data &&
      <ResultsTable key={actions.execute.submittedAt} result={actions.execute.data} />}
  </div>
}
