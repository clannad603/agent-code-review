export type AgentId = 'style' | 'logic' | 'security' | 'judge'
export type EventType = 'round_start' | 'agent_output' | 'judge_comment' | 'round_end' | 'review_complete'
export type Severity = 'info' | 'warning' | 'error'
export type Verdict = 'approve' | 'needs_changes' | 'reject'

export interface ReviewRequest {
  title: string
  repository: string
  diff: string
  max_rounds: number
}

export interface ReviewTaskResponse {
  task_id: string
  mode: 'llm' | 'mock'
  message: string
}

export interface RepositoryChange {
  id: string
  title: string
  author: string
  url: string
  created_at: string
  source: 'github' | 'mock'
}

export interface RepositoryChangesResponse {
  repository: string
  source: 'github' | 'mock'
  changes: RepositoryChange[]
}

export interface RepositoryDiffResponse {
  repository: string
  change_id: string
  source: 'github' | 'mock'
  diff: string
}

export interface Finding {
  file: string
  line: number
  diff_line?: number | null
  severity: Severity
  title: string
  detail: string
  suggestion: string
}

export interface AgentMessage {
  agent_id: AgentId
  agent_name: string
  color: string
  round: number
  summary: string
  findings: Finding[]
  confidence: number
}

export interface Dimension {
  name: string
  label: string
  score: number
  summary: string
  severity: Severity
}

export interface TuningHint {
  target_agent: AgentId
  prompt: string
  reason: string
  coverage_before: number
  coverage_after: number
}

export interface ReviewReport {
  verdict: Verdict
  summary: string
  findings: Finding[]
  tuning_hints: TuningHint[]
  quality_score: number
  dimensions: Dimension[]
  converged: boolean
}

export interface DebateEvent {
  type: EventType
  task_id: string
  round: number
  timestamp: string
  message?: string
  agent_message?: AgentMessage
  report?: ReviewReport
  meta: Record<string, unknown>
}
