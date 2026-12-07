<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElMessage } from 'element-plus'
import { fetchDashboardBoard, fetchIndicators } from '@/api'

const { t } = useI18n()

const board = ref<Record<string, unknown> | null>(null)
const indicators = ref<Array<Record<string, unknown>>>([])
const loading = ref(false)

const load = async (): Promise<void> => {
  loading.value = true
  try {
    board.value = await fetchDashboardBoard()
  } catch (error) {
    ElMessage.error((error as Error).message)
    board.value = null
  }
  try {
    const data = await fetchIndicators()
    indicators.value = (Array.isArray(data) ? data : (data.items as Array<Record<string, unknown>>) || []) as Array<Record<string, unknown>>
  } catch {
    indicators.value = []
  } finally {
    loading.value = false
  }
}

onMounted(load)

/** 驾驶舱统计卡片（接口返回 stats / byType / recent）。 */
interface DashboardBoard {
  stats?: {
    students?: number
    classes?: number
    spaces?: number
    assets?: number
    pendingWarnings?: number
    handledWarnings?: number
    todayAccess?: number
  }
  byType?: Array<{ warn_type: string; warn_level: string; cnt: number }>
  recent?: Array<Record<string, unknown>>
}

/** 英文统计键 → 中文标签。 */
const BOARD_LABELS: Record<string, string> = {
  students: '在校学生',
  classes: '班级数量',
  spaces: '空间总数',
  assets: '资产总数',
  pendingWarnings: '待处理预警',
  handledWarnings: '已处理预警',
  todayAccess: '今日门禁通行',
}

const boardCards = computed<Array<{ label: string; value: string }>>(() => {
  if (!board.value) return []
  const stats = (board.value as DashboardBoard).stats || {}
  return Object.entries(BOARD_LABELS)
    .filter(([key]) => stats[key as keyof typeof stats] !== undefined)
    .map(([key, label]) => ({ label, value: String(stats[key as keyof typeof stats] ?? 0) }))
})
</script>

<template>
  <section class="space-y-4">
    <div class="flex flex-wrap items-end justify-between gap-3">
      <div>
        <h2 class="text-lg font-medium text-nf-text">{{ t('数据驾驶舱') }}</h2>
        <p class="mt-1 text-xs text-nf-text-muted">{{ t('校园核心指标的集中监控视图') }}</p>
      </div>
      <el-button :loading="loading" @click="load">{{ t('刷新') }}</el-button>
    </div>

    <div v-if="boardCards.length" class="grid grid-cols-2 gap-3 lg:grid-cols-4">
      <div
        v-for="card in boardCards"
        :key="card.label"
        class="rounded-xl border border-nf-border bg-nf-card px-4 py-3"
      >
        <p class="text-xs text-nf-text-muted">{{ card.label }}</p>
        <p class="mt-1.5 text-xl font-medium tabular-nums text-nf-text">{{ card.value }}</p>
      </div>
    </div>

    <article class="rounded-xl border border-nf-border bg-nf-card p-4">
      <h3 class="mb-3 text-sm font-medium text-nf-text">{{ t('指标监控') }}</h3>
      <el-table :data="indicators" v-loading="loading" empty-text="暂无指标定义">
        <el-table-column prop="indicator_name" :label="t('指标名称')" min-width="180" />
        <el-table-column prop="indicator_code" :label="t('指标编码')" width="150" />
        <el-table-column prop="domain_code" :label="t('业务域')" width="110" />
        <el-table-column prop="calc_type" :label="t('计算方式')" width="100" />
        <el-table-column prop="target_value" :label="t('目标值')" width="110" align="right" />
        <el-table-column prop="warn_threshold" :label="t('预警阈值')" width="110" align="right" />
        <el-table-column prop="unit" :label="t('单位')" width="90" />
        <el-table-column prop="refresh_cycle" :label="t('刷新周期')" width="110" />
      </el-table>
    </article>
  </section>
</template>
