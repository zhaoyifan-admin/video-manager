<script setup lang="ts">
import { onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import {
  listTerms, viewClassSchedule, viewParentSchedule, viewStudentSchedule, viewTeacherSchedule,
} from '../../api'
import type { ScheduleDay, TermItem } from '../../types'

const { t } = useI18n()
const mode = ref<'student' | 'class' | 'teacher' | 'parent'>('student')
const termId = ref<number>(0)
const classOrgId = ref<number>(0)
const days = ref<ScheduleDay[]>([])
const terms = ref<TermItem[]>([])
const loading = ref(false)

const weekLabels = ['周一', '周二', '周三', '周四', '周五', '周六', '周日']

const load = async (): Promise<void> => {
  loading.value = true
  try {
    const params: Record<string, unknown> = { termId: termId.value }
    if (mode.value === 'class') params.classOrgId = classOrgId.value
    const result = await ({
      student: viewStudentSchedule, class: viewClassSchedule,
      teacher: viewTeacherSchedule, parent: viewParentSchedule,
    }[mode.value])(params)
    days.value = result || []
  } finally {
    loading.value = false
  }
}

onMounted(async () => {
  try {
    const result = await listTerms()
    terms.value = result.items || []
    termId.value = terms.value.find((item) => item.status)?.id || terms.value[0]?.id || 0
  } finally {
    await load()
  }
})

watch([mode, termId, classOrgId], () => { void load() })
</script>

<template>
  <section class="space-y-4">
    <div class="flex flex-wrap items-center justify-between gap-3">
      <div>
        <h2 class="text-lg font-medium text-nf-text">{{ t('我的课表') }}</h2>
        <p class="mt-1 text-xs text-nf-muted">{{ t('班级课表 + 个人走班课程，按学期与周次展示') }}</p>
      </div>
      <div class="flex flex-wrap gap-2">
        <el-radio-group v-model="mode" size="small">
          <el-radio-button value="student">{{ t('学生') }}</el-radio-button>
          <el-radio-button value="class">{{ t('班级') }}</el-radio-button>
          <el-radio-button value="teacher">{{ t('教师') }}</el-radio-button>
          <el-radio-button value="parent">{{ t('家长') }}</el-radio-button>
        </el-radio-group>
        <el-select v-model="termId" size="small" class="w-56" :placeholder="t('学期')">
          <el-option v-for="term in terms" :key="term.id" :value="term.id" :label="term.termName" />
        </el-select>
        <el-input-number v-if="mode === 'class'" v-model.number="classOrgId" size="small" :min="0" :placeholder="t('班级组织 ID')" />
      </div>
    </div>

    <div class="overflow-x-auto rounded-xl border border-nf-line bg-nf-card" v-loading="loading">
      <div class="min-w-[1100px]">
        <div class="grid grid-cols-[120px_repeat(7,minmax(130px,1fr))] border-b border-nf-line text-xs font-medium text-nf-muted">
          <div class="p-3">{{ t('节次') }}</div>
          <div v-for="(label, index) in weekLabels" :key="label" class="p-3 text-center">{{ t(label) }} <span class="text-[10px]">周{{ index + 1 }}</span></div>
        </div>
        <div v-for="periodIndex in (days[0]?.periods.length || 0)" :key="periodIndex" class="grid grid-cols-[120px_repeat(7,minmax(130px,1fr))] border-b border-nf-line last:border-0">
          <div class="p-3 text-xs text-nf-text">
            <div class="font-medium">{{ days[0]?.periods[periodIndex - 1]?.periodName }}</div>
            <div class="mt-1 text-[10px] text-nf-muted">{{ days[0]?.periods[periodIndex - 1]?.startTime }}~{{ days[0]?.periods[periodIndex - 1]?.endTime }}</div>
          </div>
          <div v-for="day in days" :key="`${day.weekday}-${periodIndex}`" class="min-h-[76px] border-l border-nf-line p-1.5">
            <div
              v-for="item in day.periods[periodIndex - 1]?.items || []"
              :key="item.id"
              class="mb-1 rounded-lg bg-sky-500/10 px-2 py-1.5 text-[11px] text-nf-text"
            >
              <div class="font-medium">{{ item.courseName || item.courseId }}</div>
              <div class="mt-0.5 text-nf-muted">{{ item.room }} · {{ item.teacherName || item.teacherId }}</div>
              <div class="mt-0.5 text-nf-muted">{{ item.weekMask }} · {{ item.startWeek }}-{{ item.endWeek }}{{ t('周') }}</div>
            </div>
          </div>
        </div>
        <div v-if="!days.length || !days[0]?.periods.length" class="p-8 text-center text-xs text-nf-muted">
          {{ t('暂无课表数据，请先在管理端维护节次与排课') }}
        </div>
      </div>
    </div>
  </section>
</template>
