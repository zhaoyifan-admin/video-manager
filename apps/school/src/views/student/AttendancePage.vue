<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElMessage } from 'element-plus'
import SchoolResourcePage from '@/components/SchoolResourcePage.vue'
import { fetchAttendanceStatistics, fetchTodayAttendance, recordAttendance } from '@/api'

const { t } = useI18n()

interface TodayRow {
  student_id: number
  student_no: string
  student_name: string
  attendance_id: number
  attend_type: string
  check_source: string
  period_seq: number
}

const dialogVisible = ref(false)
const rows = ref<TodayRow[]>([])
const loading = ref(false)
const submitting = ref(false)
const form = ref({ studentId: 0, status: 'PRESENT', remark: '' })

const STATUS_LABELS: Record<string, string> = {
  PRESENT: '出勤', LATE: '迟到', EARLY_LEAVE: '早退', ABSENT: '缺勤', LEAVE: '请假',
}

/** 统计接口的响应结构（summary 汇总 / byType 分状态 / abnormal 异常明细）。 */
interface AttendanceStats {
  summary?: { total?: number; present?: number; abnormal?: number; rate?: number }
  byType?: Array<{ attend_type: string; cnt: number }>
  abnormal?: unknown[]
}

const statistics = ref<AttendanceStats | null>(null)

const openToday = async (): Promise<void> => {
  loading.value = true
  try {
    const data = await fetchTodayAttendance()
    rows.value = (Array.isArray(data) ? data : (data.items as TodayRow[]) || []) as TodayRow[]
    dialogVisible.value = true
  } catch (error) {
    ElMessage.error((error as Error).message)
  } finally {
    loading.value = false
  }
}

const loadStats = async (): Promise<void> => {
  try {
    statistics.value = (await fetchAttendanceStatistics()) as AttendanceStats
  } catch {
    statistics.value = null
  }
}

/** 统计卡片：把接口返回的英文键转成中文语义。 */
const statCards = computed<Array<{ label: string; value: string }>>(() => {
  if (!statistics.value) return []
  const summary = statistics.value.summary || {}
  const cards = [
    { label: '考勤总人次', value: String(summary.total ?? 0) },
    { label: '出勤人次', value: String(summary.present ?? 0) },
    { label: '异常人次', value: String(summary.abnormal ?? 0) },
    { label: '出勤率', value: `${summary.rate ?? 0}%` },
    { label: '异常明细', value: String((statistics.value.abnormal || []).length) },
  ]
  return cards
})

onMounted(loadStats)

/** 状态字典：交给 tvue-crud 内置 dicData 做值→文案映射。 */
const statusDic = Object.entries(STATUS_LABELS).map(([value, label]) => ({ value, label }))

/** 今日点名名单：tvue-crud 只读。 */
const todayOption = {
  addBtn: false,
  editBtn: false,
  delBtn: false,
  searchShow: false,
  refreshBtn: false,
  menu: false,
  column: [
    { label: t('学生'), prop: 'student_name', width: 120 },
    { label: t('学号'), prop: 'student_no', width: 140 },
    { label: t('节次'), prop: 'period_seq', width: 90, align: 'right' },
    { label: t('状态'), prop: 'attend_type', width: 110, dicData: statusDic },
    { label: t('签到来源'), prop: 'check_source', width: 130 },
  ],
}

const submit = async (): Promise<void> => {
  if (!form.value.studentId) {
    ElMessage.warning(t('请选择学生'))
    return
  }
  submitting.value = true
  try {
    await recordAttendance({
      student_id: form.value.studentId,
      attend_type: form.value.status,
      check_source: 'MANUAL',
      remark: form.value.remark,
    })
    ElMessage.success(t('已登记'))
    dialogVisible.value = false
    form.value.studentId = 0
    form.value.remark = ''
    await loadStats()
  } catch (error) {
    ElMessage.error((error as Error).message)
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <SchoolResourcePage resource="stu_attendance">
    <template #actions="{ reload }">
      <el-button @click="openToday">{{ t('今日点名') }}</el-button>
    </template>

    <template #extra>
      <div v-if="statCards.length" class="grid grid-cols-2 gap-3 lg:grid-cols-5">
        <div
          v-for="card in statCards"
          :key="card.label"
          class="rounded-xl bg-nf-card px-4 py-3"
        >
          <p class="text-xs text-nf-text-muted">{{ card.label }}</p>
          <p class="mt-1.5 text-xl font-medium tabular-nums text-nf-text">{{ card.value }}</p>
        </div>
      </div>
    </template>
  </SchoolResourcePage>

  <el-dialog v-model="dialogVisible" :title="t('今日点名')" width="min(94vw, 860px)">
    <tvue-crud :option="todayOption" :data="rows" v-loading="loading" />

    <el-divider />

    <el-form label-position="top" class="grid gap-3 md:grid-cols-3">
      <el-form-item :label="t('学生 ID')">
        <el-input-number v-model="form.studentId" :min="1" class="!w-full" />
      </el-form-item>
      <el-form-item :label="t('考勤状态')">
        <el-select v-model="form.status" class="w-full">
          <el-option v-for="(label, value) in STATUS_LABELS" :key="value" :value="value" :label="label" />
        </el-select>
      </el-form-item>
      <el-form-item :label="t('备注')">
        <el-input v-model="form.remark" />
      </el-form-item>
    </el-form>
    <div class="flex justify-end">
      <el-button type="primary" :loading="submitting" @click="submit">{{ t('登记考勤') }}</el-button>
    </div>
  </el-dialog>
</template>
