<template>
  <section class="panel">
    <div class="panel-header">
      <div>
        <h2 class="panel-title">Diff 输入</h2>
        <p class="panel-subtitle">支持粘贴 PR 或 commit diff</p>
      </div>
    </div>
    <div class="hint-card">
      <textarea v-model="store.diff" class="textarea" :disabled="store.running" aria-label="代码 diff" />
    </div>
    <pre class="code-block" aria-label="diff 预览"><div
      v-for="(line, index) in lines"
      :key="`${index}-${line}`"
      class="diff-line"
      :class="[lineClass(line), { 'line-finding': findingDiffLines.has(index + 1) }]"
    ><span class="line-no">{{ index + 1 }}</span><code class="line-code">{{ line }}</code></div></pre>
  </section>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useReviewStore } from '../stores/review'

const store = useReviewStore()
const lines = computed(() => store.diff.split('\n'))
const findingDiffLines = computed(() => {
  const findings = store.report?.findings ?? store.messages.flatMap((message) => message.findings)
  return new Set(findings.map((finding) => finding.diff_line).filter((line): line is number => typeof line === 'number'))
})

function lineClass(line: string): string {
  if (line.startsWith('+++') || line.startsWith('---') || line.startsWith('@@')) return 'line-meta'
  if (line.startsWith('+')) return 'line-add'
  if (line.startsWith('-')) return 'line-del'
  return ''
}
</script>
