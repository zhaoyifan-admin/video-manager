<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { fetchDashboardOverview } from '../api'
import type { DashboardOverview } from '../types'

const { t } = useI18n()
const overview = ref<DashboardOverview | null>(null)
const loading = ref(true)

onMounted(async () => {
  try {
    overview.value = await fetchDashboardOverview()
  } finally {
    loading.value = false
  }
})

const cards = computed(() => {
  const {
    communityCount,
    roomCount,
    ownerCount,
    receivableThisMonth,
    collectedThisMonth,
    collectionRate,
    pendingRepairCount,
    overdueBillCount,
    equipmentAlertCount,
  } = overview.value || {}
  const dash = '—'
  return [
    { label: t('在管项目'), value: communityCount ?? dash, suffix: '' },
    { label: t('房屋总数'), value: roomCount ?? dash, suffix: '' },
    { label: t('业主/住户'), value: ownerCount ?? dash, suffix: '' },
    { label: t('本月应收'), value: receivableThisMonth ?? dash, suffix: '¥' },
    { label: t('本月实收'), value: collectedThisMonth ?? dash, suffix: '¥' },
    { label: t('收缴率'), value: collectionRate ?? dash, suffix: '%' },
    { label: t('待处理工单'), value: pendingRepairCount ?? dash, suffix: '' },
    { label: t('逾期账单'), value: overdueBillCount ?? dash, suffix: '' },
    { label: t('设备告警'), value: equipmentAlertCount ?? dash, suffix: '' },
  ]
})
</script>

<template>
  <section class="space-y-6">
    <div class="flex items-center justify-between">
      <div>
        <h2 class="text-lg font-medium">{{ t('经营看板') }}</h2>
        <p class="mt-1 text-xs text-[#757575]">{{ t('基础档案已接入，收费与报修将在后续阶段开放') }}</p>
      </div>
      <span class="rounded-full border border-[#333338] px-3 py-1 text-xs text-[#b3b3b3]">
        {{ overview?.stage || 'phase-0' }}
      </span>
    </div>

    <p v-if="loading" class="text-sm text-[#757575]">{{ t('加载中…') }}</p>

    <div v-else class="grid grid-cols-2 gap-4 lg:grid-cols-4">
      <article
        v-for="{ label, value, suffix } in cards"
        :key="label"
        class="rounded-xl border border-[#26262b] bg-[#181818] p-5"
      >
        <p class="text-xs text-[#757575]">{{ label }}</p>
        <p class="mt-3 text-2xl font-medium">
          <span v-if="suffix" class="mr-0.5 text-sm text-[#b3b3b3]">{{ suffix }}</span>{{ value }}
        </p>
      </article>
    </div>
  </section>
</template>
