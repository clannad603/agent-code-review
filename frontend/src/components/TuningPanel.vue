<template>
  <section class="panel">
    <div class="panel-header">
      <div>
        <h2 class="panel-title">调优面板</h2>
        <p class="panel-subtitle">裁判提示注入与覆盖率变化</p>
      </div>
    </div>

    <div v-if="!hints.length" class="empty">暂无调优提示</div>
    <div v-else class="hint-card">
      <article v-for="hint in hints" :key="`${hint.target_agent}-${hint.prompt}`" class="finding">
        <div class="finding-title">
          <span>{{ agentName(hint.target_agent) }}</span>
          <span>{{ hint.coverage_before }} → {{ hint.coverage_after }}</span>
        </div>
        <div class="meter" :style="{ '--value': `${hint.coverage_after}%` }">
          <span />
        </div>
        <p class="summary">{{ hint.prompt }}</p>
        <p class="panel-subtitle">{{ hint.reason }}</p>
      </article>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useReviewStore } from '../stores/review'
import type { AgentId } from '../types'

const store = useReviewStore()
const hints = computed(() => store.report?.tuning_hints ?? [])

function agentName(agent: AgentId): string {
  const map: Record<AgentId, string> = {
    style: '风格审查 Agent',
    logic: '逻辑审查 Agent',
    security: '安全审查 Agent',
    judge: '裁判 Agent',
  }
  return map[agent]
}
</script>
