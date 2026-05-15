<template>
  <section class="panel">
    <div class="panel-header">
      <div>
        <h2 class="panel-title">实时辩论</h2>
        <p class="panel-subtitle">独立审查、交叉辩论、裁判收敛</p>
      </div>
      <span class="pill"><strong>{{ store.events.length }}</strong> events</span>
    </div>

    <div v-if="store.events.length === 0" class="empty">等待任务启动</div>
    <div v-else class="event-list">
      <article v-for="(event, index) in store.events" :key="`${event.type}-${index}`" class="event-row">
        <div class="event-meta">
          <span>Round {{ event.round }} · {{ label(event.type) }}</span>
          <time>{{ time(event.timestamp) }}</time>
        </div>
        <AgentCard v-if="event.agent_message" :message="event.agent_message" />
        <p v-else class="summary">{{ event.message }}</p>
      </article>
    </div>
  </section>
</template>

<script setup lang="ts">
import { useReviewStore } from '../stores/review'
import type { EventType } from '../types'
import AgentCard from './AgentCard.vue'

const store = useReviewStore()

function label(type: EventType): string {
  const map: Record<EventType, string> = {
    round_start: '轮次开始',
    agent_output: 'Agent 输出',
    judge_comment: '裁判评估',
    round_end: '轮次结束',
    review_complete: '最终报告',
  }
  return map[type]
}

function time(value: string): string {
  return new Date(value).toLocaleTimeString('zh-CN', { hour12: false })
}
</script>
