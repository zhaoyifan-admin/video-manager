<script setup lang="ts">
import { ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElMessage } from 'element-plus'
import SchoolResourcePage from '@/components/SchoolResourcePage.vue'
import { fetchReconcileDiff } from '@/api'
import { useCrudSearch } from '@/utils/crud'

const { t } = useI18n()

const diffs = ref<Array<Record<string, unknown>>>([])
const loading = ref(false)

const load = async (): Promise<void> => {
  loading.value = true
  try {
    const data = await fetchReconcileDiff({})
    diffs.value = (data.items as Array<Record<string, unknown>>) || (data.diffs as Array<Record<string, unknown>>) || []
  } catch (error) {
    ElMessage.error((error as Error).message)
  } finally {
    loading.value = false
  }
}

// 首载/刷新统一走 crud 内置链路（对账差异清单自带 refreshBtn）：@on-load 首载，@refresh-change 重拉。
const { onLoad, onSearchChange, onSearchReset } = useCrudSearch(load, undefined)

/** 对账差异清单：tvue-crud 纯只读。 */
const diffOption = {
  addBtn: false,
  editBtn: false,
  delBtn: false,
  searchShow: false,
  menu: false,
  column: [
    { label: t('对账日期'), prop: 'reconcile_date', width: 130 },
    { label: t('商户'), prop: 'merchant_name', minWidth: 140 },
    { label: t('系统金额'), prop: 'system_amount', width: 120, align: 'right' },
    { label: t('实际金额'), prop: 'actual_amount', width: 120, align: 'right' },
    { label: t('差异'), prop: 'diff_amount', width: 110, align: 'right' },
    { label: t('差异原因'), prop: 'diff_reason', minWidth: 160 },
  ],
}
</script>

<template>
  <SchoolResourcePage resource="ecard_reconcile">
    <template #extra>
      <article class="rounded-xl bg-nf-card p-4">
        <h3 class="mb-3 text-sm font-medium text-nf-text">{{ t('对账差异清单') }}</h3>
        <tvue-crud
          :option="diffOption"
          :data="diffs"
          v-loading="loading"
          @on-load="onLoad"
          @search-change="onSearchChange"
          @search-reset="onSearchReset"
          @refresh-change="onLoad"
        />
      </article>
    </template>
  </SchoolResourcePage>
</template>
