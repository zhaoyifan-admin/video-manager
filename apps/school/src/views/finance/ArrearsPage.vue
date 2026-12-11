<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElMessage } from 'element-plus'
import { fetchArrears, notifyArrears } from '@/api'

const { t } = useI18n()

interface ArrearsRow {
  id: number
  student_name: string
  student_no: string
  class_name: string
  total_amount: number
  level_name: string
  overdue_days: number
  notify_count: number
  last_notify_date: string
}

const rows = ref<ArrearsRow[]>([])
const loading = ref(false)

const load = async (): Promise<void> => {
  loading.value = true
  try {
    const data = await fetchArrears({})
    rows.value = (Array.isArray(data) ? data : []) as unknown as ArrearsRow[]
  } catch (error) {
    ElMessage.error((error as Error).message)
  } finally {
    loading.value = false
  }
}

onMounted(load)

const notify = async (row: ArrearsRow): Promise<void> => {
  try {
    await notifyArrears(row.id)
    ElMessage.success(t('催缴通知已发送'))
    await load()
  } catch (error) {
    ElMessage.error((error as Error).message)
  }
}

/** 欠费台账：tvue-crud 只读 + 自定义操作列（催缴）与金额高亮。 */
const arrearsOption = {
  addBtn: false,
  editBtn: false,
  delBtn: false,
  menu: true,
  menuWidth: 100,
  column: [
    { label: t('学号'), prop: 'student_no', width: 130 },
    { label: t('学生'), prop: 'student_name', width: 110 },
    { label: t('班级'), prop: 'class_name', minWidth: 140 },
    { label: t('欠费金额'), prop: 'total_amount', width: 120, align: 'right' },
    { label: t('欠费等级'), prop: 'level_name', width: 110 },
    { label: t('逾期天数'), prop: 'overdue_days', width: 110, align: 'right' },
    { label: t('催缴次数'), prop: 'notify_count', width: 110, align: 'right' },
    { label: t('最近催缴'), prop: 'last_notify_date', width: 150 },
  ],
}
</script>

<template>
  <section class="space-y-4">
    <div class="flex flex-wrap items-end justify-between gap-3">
      <div>
        <h2 class="text-lg font-medium text-nf-text">{{ t('欠费台账') }}</h2>
        <p class="mt-1 text-xs text-nf-text-muted">{{ t('按学生归集欠费金额与逾期天数，支持一键催缴') }}</p>
      </div>
      <el-button :loading="loading" @click="load">{{ t('刷新') }}</el-button>
    </div>

    <div class="rounded-xl bg-nf-card" v-loading="loading">
      <tvue-crud :option="arrearsOption" :data="rows">
        <template #total_amount="{ row }">
          <span class="text-[var(--nf-danger-text)]">¥{{ row.total_amount ?? 0 }}</span>
        </template>
        <template #menu="{ row }">
          <el-button link type="primary" @click="notify(row)">{{ t('催缴') }}</el-button>
        </template>
      </tvue-crud>
    </div>
  </section>
</template>
