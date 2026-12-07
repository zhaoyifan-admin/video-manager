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
</script>

<template>
  <SchoolResourcePage resource="ecard_reconcile">
    <template #extra>
      <article class="rounded-xl border border-nf-border bg-nf-card p-4">
        <div class="mb-3 flex items-center justify-between">
          <h3 class="text-sm font-medium text-nf-text">{{ t('对账差异清单') }}</h3>
          <el-button size="small" :loading="loading" @click="load">{{ t('刷新') }}</el-button>
        </div>
        <el-table :data="diffs" size="small" empty-text="当前无对账差异">
          <el-table-column prop="reconcile_date" :label="t('对账日期')" width="130" />
          <el-table-column prop="merchant_name" :label="t('商户')" min-width="140" />
          <el-table-column prop="system_amount" :label="t('系统金额')" width="120" align="right" />
          <el-table-column prop="actual_amount" :label="t('实际金额')" width="120" align="right" />
          <el-table-column prop="diff_amount" :label="t('差异')" width="110" align="right" />
          <el-table-column prop="diff_reason" :label="t('差异原因')" min-width="160" />
        </el-table>
      </article>
    </template>
  </SchoolResourcePage>
</template>
