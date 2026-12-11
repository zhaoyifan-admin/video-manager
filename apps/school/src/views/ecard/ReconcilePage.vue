<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElMessage } from 'element-plus'
import SchoolResourcePage from '@/components/SchoolResourcePage.vue'
import { fetchReconcileDiff } from '@/api'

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

onMounted(load)

/** 对账差异清单：tvue-crud 纯只读。 */
const diffOption = {
  addBtn: false,
  editBtn: false,
  delBtn: false,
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
        <div class="mb-3 flex items-center justify-between">
          <h3 class="text-sm font-medium text-nf-text">{{ t('对账差异清单') }}</h3>
          <el-button size="small" :loading="loading" @click="load">{{ t('刷新') }}</el-button>
        </div>
        <tvue-crud :option="diffOption" :data="diffs" v-loading="loading" />
      </article>
    </template>
  </SchoolResourcePage>
</template>
