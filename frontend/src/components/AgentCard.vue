<template>
  <div class="agent-card" :style="{ '--agent-color': message.color }">
    <div class="agent-head">
      <div class="agent-badge">{{ initials }}</div>
      <div>
        <h3 class="agent-name">{{ message.agent_name }}</h3>
        <p class="panel-subtitle">置信度 {{ confidence }}%</p>
      </div>
    </div>
    <p class="summary">{{ message.summary }}</p>

    <div v-if="message.findings.length" class="finding-list">
      <div v-for="finding in message.findings" :key="`${finding.file}-${finding.line}-${finding.title}`" class="finding">
        <div class="finding-title">
          <span>{{ finding.title }}</span>
          <span class="severity" :class="finding.severity">{{ finding.severity }}</span>
        </div>
        <p class="panel-subtitle">{{ finding.file }}:{{ finding.line }}<span v-if="finding.diff_line"> · Diff 行 {{ finding.diff_line }}</span></p>
        <p class="summary">{{ finding.detail }}</p>
        <p class="panel-subtitle">建议：{{ finding.suggestion }}</p>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import type { AgentMessage } from '../types'

const props = defineProps<{ message: AgentMessage }>()

const confidence = computed(() => Math.round(props.message.confidence * 100))
const initials = computed(() => {
  const map: Record<string, string> = { style: 'ST', logic: 'LG', security: 'SC', judge: 'JD' }
  return map[props.message.agent_id] ?? 'AG'
})
</script>
