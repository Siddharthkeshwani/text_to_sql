import { useState } from 'react'
import { ArrowUpRight, Database, ListChecks, ShieldCheck, Terminal } from 'lucide-react'
import { Link } from 'react-router-dom'
import { useProfile } from '../app/AuthGuard'
import { Card } from '../components/ui/Card'
import { EmptyState } from '../components/ui/EmptyState'
import { Skeleton } from '../components/ui/Skeleton'
import { useToast } from '../components/ui/Toaster'
import { QuestionBox } from '../features/queries/QuestionBox'
import { PipelineStepper } from '../features/queries/PipelineStepper'
import { SqlReviewCard } from '../features/queries/SqlReviewCard'
import { useQueryActions, useRun } from '../features/queries/use-queries'
import { useCatalog } from '../features/schema/schema-api'
import { errorMessage } from '../lib/api'
import type { QueryRun } from '../types/api'

export default function AskPage() {
  const profile = useProfile()
  const toast = useToast()
  const catalog = useCatalog()
  const { generate } = useQueryActions()
  const [question, setQuestion] = useState('')
  const [run, setRun] = useState<QueryRun>()
  const detail = useRun(run?.id ?? null)
  const displayRun = detail.data ?? run

  function submit() {
    if (question.trim().length < 3 || generate.isPending) return
    setRun(undefined)
    generate.mutate(question, {
      onSuccess: value => {
        setRun(value)
        if (value.status === 'blocked') toast('Query blocked.', 'error')
        else toast('SQL is ready for review.')
      },
    })
  }

  return <div className="page">
    <header className="page-heading"><h1>Ask your data</h1>
      <p>Ask a question about ShopSphere, then review the SQL before it runs.</p></header>
    <div className="ask-grid">
      <div className="ask-main">
        <QuestionBox question={question} setQuestion={setQuestion} onSubmit={submit} loading={generate.isPending} />
        {generate.isPending ? <><PipelineStepper /><Skeleton lines={5} /></> : generate.error ?
          <EmptyState title="Could not generate SQL" detail={errorMessage(generate.error)} retry={submit} /> : displayRun ?
          <><SqlReviewCard key={displayRun.id} run={displayRun} isAdmin={profile.role === 'admin'} onRunChange={setRun} />
            <PipelineStepper run={displayRun} /></> :
          <section className="getting-started" aria-label="How it works">
            <div><Terminal size={17} aria-hidden /><span><strong>Generate</strong><small>Turn a question into SQL</small></span></div>
            <div><ListChecks size={17} aria-hidden /><span><strong>Review</strong><small>Check and approve the SQL</small></span></div>
            <div><ShieldCheck size={17} aria-hidden /><span><strong>Run</strong><small>See results in a read-only session</small></span></div>
          </section>}
      </div>
      <aside className="ask-aside">
        <Card className="sample-card">
          <h2>Sample questions</h2>
          {catalog.isPending ? <Skeleton lines={6} /> : catalog.error ?
            <EmptyState title="Samples unavailable" retry={() => void catalog.refetch()} /> :
            <div className="samples">{catalog.data?.sample_questions.map(sample =>
              <button key={sample} type="button" disabled={generate.isPending} onClick={() => setQuestion(sample)}>
                <span>{sample}</span><ArrowUpRight size={15} aria-hidden />
              </button>)}</div>}
        </Card>
        <Link to="/schema" className="schema-link"><Database size={16} aria-hidden />
          <span>Explore the ShopSphere schema</span><ArrowUpRight size={15} aria-hidden /></Link>
      </aside>
    </div>
  </div>
}
