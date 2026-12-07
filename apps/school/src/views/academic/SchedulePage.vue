<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElMessage } from 'element-plus'
import {
  fetchCurrentTerm,
  fetchScheduleConflicts,
  fetchScheduleGrid,
} from '@/api'

const { t } = useI18n()

interface Period {
  period_seq: number
  period_name: string
  start_time: string
  end_time: string
}

interface ScheduleCell {
  id: number
  course_name: string
  course_code: string
  class_name: string
  teacher_name: string
  space_name: string
  period_seq: number
  weekday: number
}

interface Conflict {
  type: string
  label: string
  weekday: number
  periodSeq: number
  message: string
  courseNames: string[]
}

const periods = ref<Period[]>([])
const grid = ref<Record<string, Record<string, ScheduleCell[]>>>({})
const conflicts = ref<Conflict[]>([])
const loading = ref(false)
const termId = ref<number | null>(null)
const view = ref<'class' | 'teacher' | 'space'>('class')
const filterValue = ref<number | null>(null)

const WEEKDAYS = ['周一', '周二', '周三', '周四', '周五', '周六', '周日']

const typeLabel: Record<string, string> = {
  TEACHER: '教师冲突',
  CLASS: '班级冲突',
  SPACE: '教室冲突',
}

const cellsAt = (weekday: number, period: number): ScheduleCell[] =>
  grid.value[String(weekday)]?.[String(period)] || []

const rows = computed(() =>
  periods.value.map((period) => ({
    period,
    cells: WEEKDAYS.map((_label, index) => cellsAt(index + 1, period.period_seq)),
  })),
)

const loadTerm = async (): Promise<void> => {
  try {
    const term = await fetchCurrentTerm()
    const id = term.id ?? term.termId
    if (id) termId.value = Number(id)
  } catch {
    termId.value = null
  }
}

const load = async (): Promise<void> => {
  loading.value = true
  try {
    const params: Record<string, unknown> = { view: view.value }
    if (termId.value) params.termId = termId.value
    if (filterValue.value) {
      if (view.value === 'class') params.classId = filterValue.value
      if (view.value === 'teacher') params.teacherId = filterValue.value
      if (view.value === 'space') params.spaceId = filterValue.value
    }
    const [gridData, conflictData] = await Promise.all([
      fetchScheduleGrid(params),
      fetchScheduleConflicts(termId.value ? { termId: termId.value } : {}),
    ])
    periods.value = (gridData.periods as Period[]) || []
    grid.value = (gridData.grid as Record<string, Record<string, ScheduleCell[]>>) || {}
    conflicts.value = (conflictData.conflicts as Conflict[]) || []
  } catch (error) {
    ElMessage.error((error as Error).message)
  } finally {
    loading.value = false
  }
}

onMounted(async () => {
  await loadTerm()
  await load()
})

const switchView = async (next: 'class' | 'teacher' | 'space'): Promise<void> => {
  view.value = next
  filterValue.value = null
  await load()
}
</script>

<template>
  <section class="space-y-4">
    <div class="flex flex-wrap items-end justify-between gap-3">
      <div>
        <h2 class="text-lg font-medium text-nf-text">{{ t('排课管理') }}</h2>
        <p class="mt-1 text-xs text-nf-text-muted">
          {{ t('按班级 / 教师 / 教室三个视角查看一周课表，并自动检测三类占用冲突') }}
        </p>
      </div>
      <div class="flex flex-wrap items-center gap-2">
        <el-radio-group v-model="view" size="small" @change="switchView(view)">
          <el-radio-button value="class">{{ t('班级视角') }}</el-radio-button>
          <el-radio-button value="teacher">{{ t('教师视角') }}</el-radio-button>
          <el-radio-button value="space">{{ t('教室视角') }}</el-radio-button>
        </el-radio-group>
        <el-input-number
          v-model="filterValue"
          :min="1"
          :controls="false"
          class="!w-32"
          :placeholder="t('按 ID 过滤')"
        />
        <el-button :loading="loading" @click="load">{{ t('刷新') }}</el-button>
      </div>
    </div>

    <el-alert
      v-if="conflicts.length"
      type="warning"
      :closable="false"
      show-icon
      class="!rounded-lg"
    >
      <template #title>
        {{ t('检测到冲突') }}：{{ conflicts.length }} {{ t('处') }}
      </template>
      <ul class="mt-1 space-y-0.5 text-xs">
        <li v-for="(item, index) in conflicts.slice(0, 8)" :key="index">
          {{ typeLabel[item.type] || item.type }} · {{ item.message }}
        </li>
      </ul>
    </el-alert>

    <div class="overflow-x-auto rounded-xl border border-nf-border bg-nf-card p-3">
      <table class="w-full min-w-[900px] border-collapse text-sm">
        <thead>
          <tr>
            <th class="w-28 border-b border-nf-border px-2 py-2 text-left font-medium text-nf-text-muted">
              {{ t('节次') }}
            </th>
            <th
              v-for="(label, index) in WEEKDAYS"
              :key="label"
              class="border-b border-nf-border px-2 py-2 text-left font-medium text-nf-text-muted"
            >
              {{ label }}
            </th>
          </tr>
        </thead>
        <tbody v-loading="loading">
          <tr v-for="row in rows" :key="row.period.period_seq">
            <td class="border-b border-nf-border px-2 py-2 align-top">
              <p class="text-sm text-nf-text">{{ row.period.period_name }}</p>
              <p class="text-xs text-nf-text-muted">
                {{ row.period.start_time }}–{{ row.period.end_time }}
              </p>
            </td>
            <td
              v-for="(cells, colIndex) in row.cells"
              :key="colIndex"
              class="border-b border-nf-border px-2 py-2 align-top"
            >
              <div
                v-for="cell in cells"
                :key="cell.id"
                class="mb-1 rounded-lg bg-nf-bg-subtle px-2 py-1.5 last:mb-0"
              >
                <p class="truncate text-sm text-nf-text">{{ cell.course_name || '—' }}</p>
                <p class="mt-0.5 truncate text-xs text-nf-text-muted">
                  {{ cell.class_name || '—' }} · {{ cell.teacher_name || '—' }}
                </p>
                <p class="truncate text-xs text-nf-text-muted">
                  {{ cell.space_name || t('待定教室') }}
                </p>
              </div>
              <span v-if="!cells.length" class="text-xs text-nf-text-muted">—</span>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>
</template>
