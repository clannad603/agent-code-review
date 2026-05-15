import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { connectReviewStream, createReview, fetchRepositoryChanges, fetchRepositoryDiff } from '../api'
import { mockEvents, sampleDiff } from '../mock/events'
import type { AgentMessage, DebateEvent, RepositoryChange, ReviewReport, ReviewRequest } from '../types'

export const useReviewStore = defineStore('review', () => {
  const title = ref('Kweaver 检索接口安全修复审查')
  const repository = ref('kweaver-ai/kweaver')
  const diff = ref(sampleDiff)
  const maxRounds = ref(3)
  const running = ref(false)
  const loadingChanges = ref(false)
  const loadingDiff = ref(false)
  const mode = ref<'llm' | 'mock' | 'frontend-mock'>('mock')
  const taskId = ref('')
  const error = ref('')
  const repositorySource = ref<'github' | 'mock'>('mock')
  const selectedChangeId = ref('')
  const changes = ref<RepositoryChange[]>([])
  const events = ref<DebateEvent[]>([])
  const messages = ref<AgentMessage[]>([])
  const report = ref<ReviewReport | null>(null)

  const latestRound = computed(() => Math.max(0, ...events.value.map((event) => event.round)))
  const latestMessages = computed(() => messages.value.slice(-6).reverse())
  const findingCount = computed(() => report.value?.findings.length ?? messages.value.reduce((sum, message) => sum + message.findings.length, 0))
  const selectedChange = computed(() => changes.value.find((change) => change.id === selectedChangeId.value))

  async function startReview(): Promise<void> {
    resetRuntime()
    running.value = true
    const payload = buildPayload()

    try {
      const response = await createReview(payload)
      taskId.value = response.task_id
      mode.value = response.mode
      await waitForStream(response.task_id)
    } catch (caught) {
      error.value = caught instanceof Error ? caught.message : '后端不可用，已切换前端 Mock'
      mode.value = 'frontend-mock'
      await runFrontendMock()
    } finally {
      running.value = false
    }
  }

  async function loadRepositoryChanges(): Promise<void> {
    loadingChanges.value = true
    error.value = ''
    changes.value = []
    selectedChangeId.value = ''
    try {
      const response = await fetchRepositoryChanges(repository.value, 8)
      repository.value = response.repository
      repositorySource.value = response.source
      changes.value = response.changes
      selectedChangeId.value = response.changes[0]?.id ?? ''
      if (selectedChangeId.value) {
        await loadSelectedDiff()
      }
    } catch (caught) {
      error.value = caught instanceof Error ? caught.message : '仓库提交加载失败'
    } finally {
      loadingChanges.value = false
    }
  }

  async function loadSelectedDiff(): Promise<void> {
    if (!selectedChangeId.value) return
    loadingDiff.value = true
    error.value = ''
    try {
      const response = await fetchRepositoryDiff(repository.value, selectedChangeId.value)
      repository.value = response.repository
      repositorySource.value = response.source
      diff.value = response.diff
      const change = selectedChange.value
      if (change) title.value = `${repository.value} · ${change.title}`
    } catch (caught) {
      error.value = caught instanceof Error ? caught.message : 'Diff 加载失败'
    } finally {
      loadingDiff.value = false
    }
  }

  function applyEvent(event: DebateEvent): void {
    events.value.push(event)
    if (event.agent_message) messages.value.push(event.agent_message)
    if (event.report) report.value = event.report
  }

  function resetRuntime(): void {
    error.value = ''
    taskId.value = ''
    events.value = []
    messages.value = []
    report.value = null
  }

  function buildPayload(): ReviewRequest {
    return {
      title: title.value,
      repository: repository.value,
      diff: diff.value,
      max_rounds: maxRounds.value,
    }
  }

  function waitForStream(id: string): Promise<void> {
    return new Promise((resolve, reject) => {
      const source = connectReviewStream(
        id,
        (event) => {
          applyEvent(event)
          if (event.type === 'review_complete') resolve()
        },
        (streamError) => {
          source.close()
          reject(streamError)
        },
      )
    })
  }

  async function runFrontendMock(): Promise<void> {
    const id = crypto.randomUUID()
    taskId.value = id
    for (const event of mockEvents(id)) {
      await new Promise((resolve) => window.setTimeout(resolve, 360))
      applyEvent(event)
    }
  }

  return {
    title,
    repository,
    diff,
    maxRounds,
    running,
    loadingChanges,
    loadingDiff,
    mode,
    taskId,
    error,
    repositorySource,
    selectedChangeId,
    selectedChange,
    changes,
    events,
    messages,
    report,
    latestRound,
    latestMessages,
    findingCount,
    loadRepositoryChanges,
    loadSelectedDiff,
    startReview,
    resetRuntime,
  }
})
