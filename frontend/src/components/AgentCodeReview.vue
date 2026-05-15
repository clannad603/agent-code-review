<template>
  <main class="app-shell">
    <header class="topbar">
      <div class="brand">
        <div class="brand-mark">ACR</div>
        <div>
          <h1>AgentCodeReview</h1>
          <p>四 Agent 多轮辩论代码审查工作台</p>
        </div>
      </div>
      <div class="status-strip">
        <span class="pill">模式 <strong>{{ store.mode }}</strong></span>
        <span class="pill">轮次 <strong>{{ store.latestRound }}</strong></span>
        <span class="pill">发现 <strong>{{ store.findingCount }}</strong></span>
      </div>
    </header>

    <section class="workspace">
      <div class="stack">
        <TaskInput />
        <DiffViewer />
      </div>
      <DebatePanel />
      <div class="stack">
        <TuningPanel />
        <ReviewReport />
      </div>
    </section>
  </main>
</template>

<script setup lang="ts">
import { useReviewStore } from '../stores/review'
import DebatePanel from './DebatePanel.vue'
import DiffViewer from './DiffViewer.vue'
import ReviewReport from './ReviewReport.vue'
import TaskInput from './TaskInput.vue'
import TuningPanel from './TuningPanel.vue'

const store = useReviewStore()
</script>
