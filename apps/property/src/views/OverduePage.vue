<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElMessage } from 'element-plus'
import { fetchOverdueReport, listBillingOptions } from '../api'
import { queryValue, useCrudSearch } from '../utils/crud'
import type { BillItem, OptionItem, OverdueReport } from '../types'

const { t } = useI18n()
const report = ref<OverdueReport | null>(null)
const data = ref<BillItem[]>([])
const search = reactive<Record<string, unknown>>({})
const page = reactive({ currentPage: 1, pageSize: 10, total: 0 })
const communities = ref<OptionItem[]>([])

const cards = computed(() => {
  const value = report.value
  const dash = '—'
  return [
    { label: t('应收总额'), value: value?.receivable ?? dash, suffix: '¥' },
    { label: t('已收总额'), value: value?.received ?? dash, suffix: '¥' },
    { label: t('欠费金额'), value: value?.outstanding ?? dash, suffix: '¥' },
    { label: t('收缴率'), value: value?.collectionRate ?? dash, suffix: '%' },
    { label: t('欠费账单数'), value: value?.overdueCount ?? dash, suffix: '' },
  ]
})

const columns = computed(() => [
  { label: t('所属项目'), prop: 'communityName', minWidth: 140 },
  { label: t('账单号'), prop: 'billNo', width: 160 },
  { label: t('账期'), prop: 'billingPeriod', width: 100 },
  { label: t('房屋'), prop: 'roomName', width: 100 },
  { label: t('业主'), prop: 'ownerName', width: 100 },
  { label: t('收费项目'), prop: 'feeName', width: 130 },
  { label: t('应收金额'), prop: 'receivableAmount', width: 120 },
  { label: t('已收金额'), prop: 'receivedAmount', width: 120 },
  { label: t('应收日期'), prop: 'dueDate', width: 120 },
])

const onLoad = async (
  paged: { currentPage: number; pageSize: number },
  params: Record<string, unknown>,
  done?: () => void,
): Promise<void> => {
  if (paged) {
    page.currentPage = paged.currentPage
    page.pageSize = paged.pageSize
  }
  const query: Record<string, unknown> = {
    page: page.currentPage, pageSize: page.pageSize,
  }
  const communityId = queryValue(params, 'communityId')
  const billingPeriod = queryValue(params, 'billingPeriod')
  if (communityId) query.communityId = communityId
  if (billingPeriod) query.billingPeriod = billingPeriod
  try {
    const result = await fetchOverdueReport(query)
    report.value = result
    data.value = result.items || []
    page.total = result.total
  } catch (error) {
    ElMessage.error((error as Error).message)
  } finally {
    done?.()
  }
}

const { onSearchChange, onSearchReset } = useCrudSearch(onLoad, page, search)
const option = computed(() => ({
  card: true, border: false, stripe: true, index: true, height: 'auto',
  searchSpan: 6, column: [
    { label: t('所属项目'), prop: 'communityId', type: 'select', dicData: communities.value, props: { label: 'label', value: 'value' }, search: true, hide: true },
    { label: t('账期'), prop: 'billingPeriod', search: true, hide: true },
    ...columns.value,
  ],
}))

onMounted(async () => {
  try {
    communities.value = await listBillingOptions('communities')
  } catch { /* 候选失败不阻塞 */ }
})
</script>

<template>
  <section class="space-y-6">
    <div>
      <h2 class="text-lg font-medium">{{ t('欠费统计') }}</h2>
      <p class="mt-1 text-xs text-[#757575]">{{ t('按项目与账期汇总欠费，受数据范围约束') }}</p>
    </div>

    <div class="grid grid-cols-2 gap-4 lg:grid-cols-5">
      <article
        v-for="{ label, value, suffix } in cards"
        :key="label"
        class="rounded-xl border border-[#26262b] bg-[#181818] p-4"
      >
        <p class="text-xs text-[#757575]">{{ label }}</p>
        <p class="mt-2 text-xl font-medium">
          <span v-if="suffix" class="mr-0.5 text-xs text-[#b3b3b3]">{{ suffix }}</span>{{ value }}
        </p>
      </article>
    </div>

    <tvue-crud
      :option="option"
      :data="data"
      :page="page"
      v-model:search="search"
      @on-load="onLoad"
      @search-change="onSearchChange"
      @search-reset="onSearchReset"
    />
  </section>
</template>
