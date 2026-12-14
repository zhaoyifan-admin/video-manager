<script setup lang="ts">
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElMessage } from 'element-plus'
import { fetchDashboardBoard, fetchIndicators } from '@/api'
import { useCrudSearch } from '@/utils/crud'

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

// 首载/刷新统一走指标 crud 内置链路：@on-load 首载（看板+指标一次拉取），内置 refreshBtn 触发 @refresh-change 重拉。
const { onLoad, onSearchChange, onSearchReset } = useCrudSearch(load, undefined)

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

/** 指标监控：tvue-crud 纯只读。 */
const indicatorOption = {
  addBtn: false,
  editBtn: false,
  delBtn: false,
  menu: false,
  column: [
    { label: t('指标名称'), prop: 'indicator_name', minWidth: 180 },
    { label: t('指标编码'), prop: 'indicator_code', width: 150 },
    { label: t('业务域'), prop: 'domain_code', width: 110 },
    { label: t('计算方式'), prop: 'calc_type', width: 100 },
    { label: t('目标值'), prop: 'target_value', width: 110, align: 'right' },
    { label: t('预警阈值'), prop: 'warn_threshold', width: 110, align: 'right' },
    { label: t('单位'), prop: 'unit', width: 90 },
    { label: t('刷新周期'), prop: 'refresh_cycle', width: 110 },
  ],
}
</script>

<template>
  <section class="space-y-4">
    <div>
      <h2 class="text-lg font-medium text-nf-text">{{ t('数据驾驶舱') }}</h2>
      <p class="mt-1 text-xs text-nf-text-muted">{{ t('校园核心指标的集中监控视图') }}</p>
    </div>

    <div v-if="boardCards.length" class="grid grid-cols-2 gap-3 lg:grid-cols-4">
      <div
        v-for="card in boardCards"
        :key="card.label"
        class="rounded-xl bg-nf-card px-4 py-3"
      >
        <p class="text-xs text-nf-text-muted">{{ card.label }}</p>
        <p class="mt-1.5 text-xl font-medium tabular-nums text-nf-text">{{ card.value }}</p>
      </div>
    </div>

    <article class="rounded-xl bg-nf-card p-4" v-loading="loading">
      <h3 class="mb-3 text-sm font-medium text-nf-text">{{ t('指标监控') }}</h3>
      <tvue-crud
        :option="indicatorOption"
        :data="indicators"
        @on-load="onLoad"
        @search-change="onSearchChange"
        @search-reset="onSearchReset"
        @refresh-change="onLoad"
      />
    </article>
  </section>
</template>
