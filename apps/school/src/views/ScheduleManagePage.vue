<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElMessage } from 'element-plus'
import {
  createCourse, createPeriod, createSchedule, deleteSchedule, listCourses, listPeriods,
  listSchedules, listTerms, swapSchedules, updateSchedule,
} from '../api'
import { useSchoolCrud } from '../composables/useSchoolCrud'
import { crudPermission } from '../utils/permission'
import type { CourseItem, PeriodItem, TermItem } from '../types'

const { t } = useI18n()
const permission = crudPermission({
  addBtn: 'school:schedule:create', editBtn: 'school:schedule:update', delBtn: 'school:schedule:delete',
})
const terms = ref<TermItem[]>([])
const periods = ref<PeriodItem[]>([])
const courses = ref<CourseItem[]>([])
const dictDialog = ref(false)
const swapDialog = ref(false)
const periodForm = reactive<Record<string, unknown>>({ termId: 0, periodName: '', startTime: '08:00', endTime: '08:45', sortNo: 0 })
const courseForm = reactive<Record<string, unknown>>({ courseCode: '', courseName: '', credit: 0 })
const swapForm = reactive<Record<string, unknown>>({ firstId: 0, secondId: 0, reason: '' })

const { data, search, page, option, onLoad, onSearchChange, onSearchReset, reload } = useSchoolCrud({
  api: { list: listSchedules, create: createSchedule, update: updateSchedule, remove: deleteSchedule },
  permission,
  extra: { menuWidth: 160 },
  columns: () => [
    { label: t('学期 ID'), prop: 'termId', type: 'number', search: true, width: 110 },
    { label: t('星期'), prop: 'weekday', type: 'number', width: 90 },
    { label: t('节次 ID'), prop: 'periodId', type: 'number', width: 100 },
    { label: t('课程'), prop: 'courseName', width: 140 },
    { label: t('教师'), prop: 'teacherName', width: 120 },
    { label: t('班级'), prop: 'className', width: 130 },
    { label: t('教室'), prop: 'room', width: 110 },
    { label: t('周次'), prop: 'weekMask', width: 110 },
    { label: t('起止周'), prop: 'startWeek', hide: true },
    { label: t('结束周'), prop: 'endWeek', hide: true },
    { label: t('课程 ID'), prop: 'courseId', type: 'number', span: 12, hide: true },
    { label: t('教师 ID'), prop: 'teacherId', type: 'number', span: 12, hide: true },
    { label: t('班级 ID'), prop: 'classOrgId', type: 'number', span: 12, hide: true },
    { label: t('状态'), prop: 'status', type: 'switch', value: true, width: 90 },
  ],
})

const loadDicts = async (): Promise<void> => {
  try {
    const [termResult, periodResult, courseResult] = await Promise.all([listTerms(), listPeriods(), listCourses()])
    terms.value = termResult.items || []
    periods.value = periodResult.items || []
    courses.value = courseResult.items || []
    if (!periodForm.termId && terms.value.length) periodForm.termId = terms.value[0].id
  } catch {
    // 字典加载失败不阻塞列表
  }
}
onMounted(() => { void loadDicts() })

const savePeriod = async (): Promise<void> => {
  try {
    await createPeriod(periodForm)
    ElMessage.success(t('节次已新增'))
    await loadDicts()
  } catch (error) { ElMessage.error((error as Error).message) }
}

const saveCourse = async (): Promise<void> => {
  try {
    await createCourse(courseForm)
    ElMessage.success(t('课程已新增'))
    await loadDicts()
  } catch (error) { ElMessage.error((error as Error).message) }
}

const doSwap = async (): Promise<void> => {
  try {
    await swapSchedules(swapForm)
    ElMessage.success(t('调换成功'))
    swapDialog.value = false
    await reload()
  } catch (error) { ElMessage.error((error as Error).message) }
}
</script>

<template>
  <section class="space-y-3">
    <div class="flex flex-wrap justify-end gap-2">
      <el-button v-permission="'school:schedule:manage'" size="small" @click="dictDialog = true">{{ t('节次与课程') }}</el-button>
      <el-button v-permission="'school:schedule:swap'" size="small" @click="swapDialog = true">{{ t('调换课程') }}</el-button>
    </div>
    <tvue-crud
      :permission="permission"
      :option="option"
      :data="data"
      :page="page"
      v-model:search="search"
      @on-load="onLoad"
      @search-change="onSearchChange"
      @search-reset="onSearchReset"
    />

    <el-dialog v-model="dictDialog" :title="t('节次与课程')" width="720px">
      <div class="grid gap-5 md:grid-cols-2">
        <div>
          <h4 class="mb-2 text-sm font-medium text-nf-text">{{ t('节次定义') }}</h4>
          <div v-for="item in periods" :key="item.id" class="border-b border-nf-line py-1.5 text-xs text-nf-muted">
            {{ item.periodName }} · {{ item.startTime }}~{{ item.endTime }}
          </div>
          <div class="mt-3 grid grid-cols-2 gap-2">
            <el-input v-model="periodForm.periodName" :placeholder="t('节次名称')" />
            <el-select v-model="periodForm.termId" :placeholder="t('学期')">
              <el-option v-for="item in terms" :key="item.id" :value="item.id" :label="item.termName" />
            </el-select>
            <el-time-picker v-model="periodForm.startTime" value-format="HH:mm" :placeholder="t('开始')" />
            <el-time-picker v-model="periodForm.endTime" value-format="HH:mm" :placeholder="t('结束')" />
          </div>
          <el-button class="mt-2" size="small" @click="savePeriod">{{ t('新增节次') }}</el-button>
        </div>
        <div>
          <h4 class="mb-2 text-sm font-medium text-nf-text">{{ t('课程字典') }}</h4>
          <div v-for="item in courses" :key="item.id" class="border-b border-nf-line py-1.5 text-xs text-nf-muted">
            {{ item.courseCode }} · {{ item.courseName }} · {{ item.credit }}{{ t('学分') }}
          </div>
          <div class="mt-3 grid grid-cols-2 gap-2">
            <el-input v-model="courseForm.courseCode" :placeholder="t('课程编码')" />
            <el-input v-model="courseForm.courseName" :placeholder="t('课程名称')" />
          </div>
          <el-button class="mt-2" size="small" @click="saveCourse">{{ t('新增课程') }}</el-button>
        </div>
      </div>
      <template #footer><el-button @click="dictDialog = false">{{ t('关闭') }}</el-button></template>
    </el-dialog>

    <el-dialog v-model="swapDialog" :title="t('调换课程')" width="460px">
      <el-form label-position="top">
        <el-form-item :label="t('第一节 ID')"><el-input-number v-model.number="swapForm.firstId" :min="1" class="w-full" /></el-form-item>
        <el-form-item :label="t('第二节 ID')"><el-input-number v-model.number="swapForm.secondId" :min="1" class="w-full" /></el-form-item>
        <el-form-item :label="t('原因')"><el-input v-model="swapForm.reason" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="swapDialog = false">{{ t('取消') }}</el-button>
        <el-button type="primary" @click="doSwap">{{ t('确认调换') }}</el-button>
      </template>
    </el-dialog>
  </section>
</template>
