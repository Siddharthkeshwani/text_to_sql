export type Status = 'blocked' | 'pending_review' | 'needs_admin_approval' | 'approved' | 'rejected' | 'executed' | 'failed'
export type Risk = 'low' | 'medium' | 'high'

export interface Profile {
  id: string
  email: string
  role: 'analyst' | 'admin'
}

export interface Page<T> {
  items: T[]
  total: number
  offset: number
  limit: number
  has_more: boolean
}

export interface Check {
  name: string
  passed: boolean
  severity: 'error' | 'warning' | 'info'
  detail: string
}

export interface ValidationReport {
  ok: boolean
  checks: Check[]
  tables: string[]
  columns: string[]
  sensitive_columns: string[]
  error_codes: string[]
  total_cost: number | null
  plan_rows: number | null
}

export interface PipelineStep {
  step: string
  ok: boolean
  ms: number
  detail: string
}

export interface QueryRun {
  id: string
  user_id: string
  question: string
  status: Status
  final_sql: string | null
  generated_sql: string | null
  edited: boolean
  explanation: string | null
  model_used: string | null
  fallback_chain: { model: string; outcome: string; ms: number }[]
  source: 'llm' | 'example_library'
  pipeline: PipelineStep[]
  validation: ValidationReport | null
  risk_level: Risk | null
  risk_reasons: string[]
  reviewer_verdict: { verdict: 'ok' | 'mismatch' | 'unsure'; issues: string[] } | null
  confidence: number | null
  block_code: string | null
  error_code: string | null
  review_note: string | null
  row_count: number | null
  exec_ms: number | null
  created_at: string
  updated_at: string
}

export type Cell = string | number | boolean | null | Cell[] | { [key: string]: Cell }
export interface Execution {
  columns: string[]
  rows: Record<string, Cell>[]
  row_count: number
  truncated: boolean
  exec_ms: number
}

export interface Column {
  name: string
  type: string
  description: string
  sensitive: boolean
}

export interface Table {
  name: string
  description: string
  columns: Column[]
  related: string[]
}

export interface Metric {
  name: string
  description: string
  tables: string[]
}

export interface Catalog {
  tables: Table[]
  glossary: Metric[]
  sample_questions: string[]
}

export type Kind = 'table' | 'column' | 'glossary' | 'example'
export interface SearchItem {
  kind: Kind
  name: string
  description: string
  table: string | null
  score: number
}
