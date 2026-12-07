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

    <div class="rounded-xl border border-nf-border bg-nf-card">
      <el-table :data="rows" v-loading="loading" empty-text="暂无欠费记录">
        <el-table-column prop="student_no" :label="t('学号')" width="130" />
        <el-table-column prop="student_name" :label="t('学生')" width="110" />
        <el-table-column prop="class_name" :label="t('班级')" min-width="140" />
        <el-table-column prop="total_amount" :label="t('欠费金额')" width="120" align="right">
          <template #default="{ row }">
            <span class="text-[var(--nf-danger-text)]">¥{{ row.total_amount ?? 0 }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="level_name" :label="t('欠费等级')" width="110" />
        <el-table-column prop="overdue_days" :label="t('逾期天数')" width="110" align="right" />
        <el-table-column prop="notify_count" :label="t('催缴次数')" width="110" align="right" />
        <el-table-column prop="last_notify_date" :label="t('最近催缴')" width="150" />
        <el-table-column :label="t('操作')" width="110" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" @click="notify(row)">{{ t('催缴') }}</el-button>
          </template>
        </el-table-column>
      </el-table>
    </div>
  </section>
</template>
