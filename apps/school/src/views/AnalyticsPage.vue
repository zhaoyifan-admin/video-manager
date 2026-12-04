<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { getAlertBoard, getAnalyticsOverview, getScoreTrend, type AnalyticsOverview } from '../api'
import type { RecordItem } from '../types/extended'

const { t } = useI18n()
const overview = ref<AnalyticsOverview | null>(null)
const trend = ref<RecordItem[]>([])
const alerts = ref<RecordItem[]>([])
const loading = ref(false)

const load = async (): Promise<void> => {
  loading.value = true
  try {
    const [ov, tr, al] = await Promise.all([getAnalyticsOverview(), getScoreTrend(), getAlertBoard()])
    overview.value = ov
    trend.value = tr.items as RecordItem[]
    alerts.value = al.items as RecordItem[]
  } finally {
    loading.value = false
  }
}

onMounted(() => { void load() })
</script>

<template>
  <section class="space-y-4" v-loading="loading">
    <div>
      <h2 class="text-lg font-medium">{{ t('数据决策') }}</h2>
      <p class="mt-1 text-xs text-[var(--el-text-color-secondary)]">{{ t('校长驾驶舱 · 教学质量 · 预警看板') }}</p>
    </div>

    <div class="grid grid-cols-2 gap-3 md:grid-cols-3 lg:grid-cols-6">
      <div class="rounded-lg border border-[var(--el-border-color)] p-4">
        <div class="text-xs text-[var(--el-text-color-secondary)]">{{ t('学生数') }}</div>
        <div class="mt-2 text-2xl font-medium">{{ overview?.students ?? '—' }}</div>
      </div>
      <div class="rounded-lg border border-[var(--el-border-color)] p-4">
        <div class="text-xs text-[var(--el-text-color-secondary)]">{{ t('教师数') }}</div>
        <div class="mt-2 text-2xl font-medium">{{ overview?.teachers ?? '—' }}</div>
      </div>
      <div class="rounded-lg border border-[var(--el-border-color)] p-4">
        <div class="text-xs text-[var(--el-text-color-secondary)]">{{ t('未读通知') }}</div>
        <div class="mt-2 text-2xl font-medium">{{ overview?.unreadNotices ?? '—' }}</div>
      </div>
      <div class="rounded-lg border border-[var(--el-border-color)] p-4">
        <div class="text-xs text-[var(--el-text-color-secondary)]">{{ t('待办审批') }}</div>
        <div class="mt-2 text-2xl font-medium">{{ overview?.pendingApprovals ?? '—' }}</div>
      </div>
      <div class="rounded-lg border border-[var(--el-border-color)] p-4">
        <div class="text-xs text-[var(--el-text-color-secondary)]">{{ t('开放预警') }}</div>
        <div class="mt-2 text-2xl font-medium text-[var(--el-color-danger)]">{{ overview?.openAlerts ?? '—' }}</div>
      </div>
      <div class="rounded-lg border border-[var(--el-border-color)] p-4">
        <div class="text-xs text-[var(--el-text-color-secondary)]">{{ overview?.focusLabel || t('重点指标') }}</div>
        <div class="mt-2 text-2xl font-medium">{{ overview?.focusValue ?? '—' }}</div>
      </div>
    </div>

    <div class="grid grid-cols-1 gap-3 lg:grid-cols-2">
      <div class="rounded-lg border border-[var(--el-border-color)] p-4">
        <div class="mb-3 text-sm font-medium">{{ t('教学质量分析') }}</div>
        <el-table :data="trend" size="small" stripe>
          <el-table-column prop="courseName" :label="t('课程')" min-width="140" />
          <el-table-column prop="avgScore" :label="t('平均分')" width="100" />
          <el-table-column prop="sampleCount" :label="t('样本数')" width="100" />
        </el-table>
        <div v-if="!trend.length" class="py-6 text-center text-xs text-[var(--el-text-color-secondary)]">{{ t('暂无已审核成绩') }}</div>
      </div>
      <div class="rounded-lg border border-[var(--el-border-color)] p-4">
        <div class="mb-3 text-sm font-medium">{{ t('预警看板') }}</div>
        <el-table :data="alerts" size="small" stripe>
          <el-table-column prop="alertType" :label="t('预警类型')" width="120" />
          <el-table-column prop="alertLevel" :label="t('级别')" width="100" />
          <el-table-column prop="n" :label="t('总数')" width="90" />
          <el-table-column prop="openCount" :label="t('未处理')" width="90" />
        </el-table>
        <div v-if="!alerts.length" class="py-6 text-center text-xs text-[var(--el-text-color-secondary)]">{{ t('暂无预警') }}</div>
      </div>
    </div>
  </section>
</template>
