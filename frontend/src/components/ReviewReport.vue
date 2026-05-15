<template>
  <section class="panel">
    <div class="panel-header">
      <div>
        <h2 class="panel-title">审查报告</h2>
        <p class="panel-subtitle">最终裁决与质量评估</p>
      </div>
      <div v-if="store.report" class="header-badges">
        <span class="pill" :class="convergenceClass">{{ store.report.converged ? '已收敛' : '有分歧' }}</span>
        <span class="pill">Score <strong>{{ store.report.quality_score }}</strong></span>
      </div>
    </div>

    <div v-if="!store.report" class="empty">审查完成后生成报告</div>
    <div v-else class="report-card">
      <!-- 裁决摘要 -->
      <div class="finding">
        <div class="finding-title">
          <span>{{ verdictText }}</span>
          <span class="severity" :class="verdictSeverity">{{ store.report.verdict }}</span>
        </div>
        <p class="summary">{{ store.report.summary }}</p>
      </div>

      <!-- 多维度评分 -->
      <div v-if="store.report.dimensions.length" class="dimension-list">
        <div class="dimension-header">多维度质量评分</div>
        <div v-for="dim in store.report.dimensions" :key="dim.name" class="dimension-row">
          <div class="dimension-label">
            <span>{{ dim.label }}</span>
            <span class="severity" :class="dim.severity">{{ dim.severity }}</span>
          </div>
          <div class="meter" :style="{ '--value': `${dim.score}%` }">
            <span :class="meterClass(dim.score)" />
          </div>
          <span class="dimension-score">{{ dim.score }}</span>
          <p class="dimension-summary">{{ dim.summary }}</p>
        </div>
      </div>

      <!-- 收敛状态 -->
      <div v-if="!store.report.converged" class="finding" style="border-color: var(--warning);">
        <p class="summary">⚠ 部分维度存在意见分歧，建议人工复核后再合并。</p>
      </div>
      <div v-else-if="store.report.dimensions.length" class="finding" style="border-color: var(--green);">
        <p class="summary">✓ 各维度意见已收敛，可进入合并决策。</p>
      </div>

      <!-- 发现问题 -->
      <div v-for="finding in store.report.findings" :key="`${finding.file}-${finding.line}-${finding.title}`" class="finding">
        <div class="finding-title">
          <span>{{ finding.title }}</span>
          <span class="severity" :class="finding.severity">{{ finding.severity }}</span>
        </div>
        <p class="panel-subtitle">{{ finding.file }}:{{ finding.line }}<span v-if="finding.diff_line"> · Diff 行 {{ finding.diff_line }}</span></p>
        <p class="summary">{{ finding.detail }}</p>
        <p class="panel-subtitle">建议：{{ finding.suggestion }}</p>
      </div>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useReviewStore } from '../stores/review'

const store = useReviewStore()

const verdictText = computed(() => {
  const map: Record<string, string> = { approve: '通过', needs_changes: '需要修改', reject: '拒绝合并' }
  return store.report ? map[store.report.verdict] || store.report.verdict : ''
})

const verdictSeverity = computed(() => {
  if (!store.report) return 'info'
  if (store.report.verdict === 'approve') return 'info'
  if (store.report.verdict === 'needs_changes') return 'warning'
  return 'error'
})

const convergenceClass = computed(() => {
  if (!store.report) return ''
  return store.report.converged ? '' : 'pill-warn'
})

function meterClass(score: number): string {
  if (score >= 80) return 'meter-high'
  if (score >= 60) return 'meter-mid'
  return 'meter-low'
}
</script>
