import { ArrowRight, MessageSquareText } from 'lucide-react'
import { Button } from '../../components/ui/Button'
import { Card } from '../../components/ui/Card'
import { Textarea } from '../../components/ui/Textarea'

export function QuestionBox({ question, setQuestion, onSubmit, loading }: {
  question: string; setQuestion: (question: string) => void; onSubmit: () => void; loading: boolean
}) {
  return <Card className="question-card">
    <form onSubmit={event => { event.preventDefault(); onSubmit() }}>
      <div className="section-heading"><span className="surface-icon"><MessageSquareText size={19} aria-hidden /></span>
        <div><label htmlFor="question">Your question</label><p>Use business terms like revenue, margin, or return rate.</p></div>
      </div>
      <Textarea id="question" className="question-input" value={question} maxLength={500} rows={5}
        placeholder="What would you like to know about ShopSphere?"
        onChange={event => setQuestion(event.target.value)} disabled={loading} />
      <div className="question-footer">
        <small>{question.length} / 500</small>
        <Button type="submit" busy={loading} disabled={question.trim().length < 3}>
          Generate SQL {!loading && <ArrowRight size={17} aria-hidden />}
        </Button>
      </div>
    </form>
  </Card>
}
