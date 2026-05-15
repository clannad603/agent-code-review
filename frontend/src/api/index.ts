import type {
  DebateEvent,
  RepositoryChangesResponse,
  RepositoryDiffResponse,
  ReviewRequest,
  ReviewTaskResponse,
} from '../types'

export async function createReview(payload: ReviewRequest): Promise<ReviewTaskResponse> {
  const response = await fetch('/api/review', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
  if (!response.ok) {
    throw new Error(`审查任务创建失败：${response.status}`)
  }
  return response.json() as Promise<ReviewTaskResponse>
}

export async function fetchRepositoryChanges(repository: string, limit = 8): Promise<RepositoryChangesResponse> {
  const params = new URLSearchParams({ repository, limit: String(limit) })
  const response = await fetch(`/api/repository/changes?${params.toString()}`)
  if (!response.ok) {
    throw new Error(`仓库提交加载失败：${response.status}`)
  }
  return response.json() as Promise<RepositoryChangesResponse>
}

export async function fetchRepositoryDiff(repository: string, changeId: string): Promise<RepositoryDiffResponse> {
  const params = new URLSearchParams({ repository, change_id: changeId })
  const response = await fetch(`/api/repository/diff?${params.toString()}`)
  if (!response.ok) {
    throw new Error(`Diff 加载失败：${response.status}`)
  }
  return response.json() as Promise<RepositoryDiffResponse>
}

export function connectReviewStream(
  taskId: string,
  onEvent: (event: DebateEvent) => void,
  onError: (error: Event) => void,
): EventSource {
  const source = new EventSource(`/api/stream/${taskId}`)
  const eventTypes: DebateEvent['type'][] = ['round_start', 'agent_output', 'judge_comment', 'round_end', 'review_complete']

  eventTypes.forEach((eventName) => {
    source.addEventListener(eventName, (raw) => {
      const event = JSON.parse((raw as MessageEvent<string>).data) as DebateEvent
      onEvent(event)
      if (event.type === 'review_complete') source.close()
    })
  })

  source.onerror = onError
  return source
}
