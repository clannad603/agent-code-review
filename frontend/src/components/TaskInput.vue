<template>
  <section class="panel">
    <div class="panel-header">
      <div>
        <h2 class="panel-title">审查任务</h2>
        <p class="panel-subtitle">提交 diff 后启动多 Agent 辩论</p>
      </div>
    </div>
    <form class="hint-card" @submit.prevent="store.startReview">
      <div class="field">
        <label for="title">任务标题</label>
        <input id="title" v-model.trim="store.title" class="input" :disabled="store.running" />
      </div>
      <div class="field">
        <label for="repository">目标仓库</label>
        <div class="inline-control">
          <input
            id="repository"
            v-model.trim="store.repository"
            class="input"
            placeholder="owner/repo，例如 kweaver-ai/kweaver"
            :disabled="store.running || store.loadingChanges"
          />
          <button
            class="secondary-btn"
            type="button"
            :disabled="store.running || store.loadingChanges || store.repository.length < 3"
            @click="store.loadRepositoryChanges"
          >
            {{ store.loadingChanges ? '加载中' : '加载提交' }}
          </button>
        </div>
      </div>
      <div v-if="store.changes.length" class="field">
        <label for="change">选择 diff</label>
        <select
          id="change"
          v-model="store.selectedChangeId"
          class="select"
          :disabled="store.running || store.loadingDiff"
          @change="store.loadSelectedDiff"
        >
          <option v-for="change in store.changes" :key="change.id" :value="change.id">
            {{ change.title }} · {{ change.author }}
          </option>
        </select>
        <p class="panel-subtitle">来源：{{ store.repositorySource }} · {{ shortSha }}</p>
      </div>
      <div class="field">
        <label for="rounds">最大辩论轮次</label>
        <select id="rounds" v-model.number="store.maxRounds" class="select" :disabled="store.running">
          <option :value="2">2</option>
          <option :value="3">3</option>
          <option :value="4">4</option>
        </select>
      </div>
      <button class="primary-btn" type="submit" :disabled="store.running || store.loadingDiff || store.diff.length < 20">
        {{ store.running ? '审查进行中' : '开始审查' }}
      </button>
      <div v-if="store.error" class="error-banner">
        <p>{{ store.error }}</p>
        <p v-if="store.repositorySource === 'mock'" class="error-hint">
          GitHub 连接失败，请直接在下方「Diff 输入」面板粘贴 diff 后手动审查。
        </p>
      </div>
    </form>
  </section>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useReviewStore } from '../stores/review'

const store = useReviewStore()
const shortSha = computed(() => store.selectedChangeId.slice(0, 7))
</script>
