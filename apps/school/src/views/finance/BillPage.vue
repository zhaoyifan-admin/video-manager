<script setup lang="ts">
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElMessage } from 'element-plus'
import SchoolResourcePage from '@/components/SchoolResourcePage.vue'
import { fetchFinanceOverview, generateBills, listResource } from '@/api'

const { t } = useI18n()

interface FeeItemRow {
  id: number
  fee_name?: string
  fee_item_name?: string
  amount?: number
}

const overview = ref<Record<string, unknown> | null>(null)
const dialogVisible = ref(false)
const submitting = ref(false)
const feeItems = ref<FeeItemRow[]>([])
const form = ref({ feeItemId: 0, termId: 0, classId: 0, dueDate: '' })

const openGenerate = async (): Promise<void> => {
  try {
    overview.value = await fetchFinanceOverview()
  } catch {
    overview.value = null
  }
  try {
    const page = await listResource<FeeItemRow>('/fin/feeItems', { pageSize: 100 })
    const records = (page.records || []) as FeeItemRow[]
    feeItems.value = records
    if (!form.value.feeItemId && records.length) {
      form.value.feeItemId = records[0].id
    }
  } catch {
    feeItems.value = []
  }
  dialogVisible.value = true
}

const submit = async (reload: () => void): Promise<void> => {
  if (!form.value.feeItemId) {
    ElMessage.warning(t('请选择收费项目'))
    return
  }
  submitting.value = true
  try {
    const result = await generateBills({
      fee_item_id: form.value.feeItemId,
      term_id: form.value.termId || undefined,
      class_id: form.value.classId || undefined,
      due_date: form.value.dueDate || undefined,
    })
    ElMessage.success(`${t('已生成账单')} ${result.created ?? 0} ${t('条')}`)
    dialogVisible.value = false
    reload()
  } catch (error) {
    ElMessage.error((error as Error).message)
  } finally {
    submitting.value = false
  }
}

/** 财务总览统计卡片（接口返回 stats / byStatus）。 */
interface FinanceOverview {
  stats?: {
    receivable?: number
    received?: number
    arrears?: number
    paymentCount?: number
    billCount?: number
  }
  byStatus?: Array<{ status: string; cnt: number; amount: number }>
}

const overviewCards = computed<Array<{ label: string; value: string }>>(() => {
  if (!overview.value) return []
  const stats = (overview.value as FinanceOverview).stats || {}
  return [
    { label: '应收总额', value: `¥${stats.receivable ?? 0}` },
    { label: '实收总额', value: `¥${stats.received ?? 0}` },
    { label: '欠费总额', value: `¥${stats.arrears ?? 0}` },
    { label: '账单数', value: String(stats.billCount ?? 0) },
    { label: '缴费笔数', value: String(stats.paymentCount ?? 0) },
  ]
})
</script>

<template>
  <SchoolResourcePage resource="fin_fee_bill">
    <template #actions="{ reload }">
      <el-button type="primary" @click="openGenerate">{{ t('批量生成账单') }}</el-button>
    </template>

    <template #extra>
      <div v-if="overviewCards.length" class="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <div
          v-for="card in overviewCards"
          :key="card.label"
          class="rounded-xl border border-nf-border bg-nf-card px-4 py-3"
        >
          <p class="text-xs text-nf-text-muted">{{ card.label }}</p>
          <p class="mt-1.5 text-xl font-medium tabular-nums text-nf-text">{{ card.value }}</p>
        </div>
      </div>
    </template>
  </SchoolResourcePage>

  <el-dialog v-model="dialogVisible" :title="t('批量生成账单')" width="min(92vw, 460px)">
    <el-form label-position="top">
      <el-form-item :label="t('收费项目')" required>
        <el-select v-model="form.feeItemId" :placeholder="t('请选择收费项目')" class="!w-full">
          <el-option
            v-for="item in feeItems"
            :key="item.id"
            :label="item.fee_name || item.fee_item_name"
            :value="item.id"
          />
        </el-select>
      </el-form-item>
      <el-form-item :label="t('学期 ID（留空表示全部）')">
        <el-input-number v-model="form.termId" :min="0" class="!w-full" />
      </el-form-item>
      <el-form-item :label="t('班级 ID（留空表示全部）')">
        <el-input-number v-model="form.classId" :min="0" class="!w-full" />
      </el-form-item>
      <el-form-item :label="t('缴费截止日期')">
        <el-date-picker v-model="form.dueDate" type="date" value-format="YYYY-MM-DD" class="!w-full" />
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="dialogVisible = false">{{ t('取消') }}</el-button>
      <el-button type="primary" :loading="submitting" @click="submit(() => {})">{{ t('生成') }}</el-button>
    </template>
  </el-dialog>
</template>
