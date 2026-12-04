<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { useI18n } from 'vue-i18n'
import {
  createAcademicCourse, dropCourse, listAcademicCourses, listTerms,
  listAllSelections, selectCourse,
} from '../api'
import { useSchoolCrud } from '../composables/useSchoolCrud'
import { crudPermission } from '../utils/permission'
import type { RecordItem } from '../types/extended'

const { t } = useI18n()
const permission = crudPermission({ addBtn: 'school:course:create', delBtn: 'school:course:select' })
const courses = ref<RecordItem[]>([])
const terms = ref<RecordItem[]>([])
const selectedTerm = ref<number>(0)
const showCourseForm = ref(false)
const courseForm = reactive({ courseCode: '', courseName: '', credit: 0, courseType: 'REQUIRED', capacity: 0 })

const selectionCrud = useSchoolCrud<RecordItem>({
  api: { list: listAllSelections },
  searchKeys: [],
  permission: crudPermission({ addBtn: 'school:course:create' }),
  extra: { addBtn: false, editBtn: false, delBtn: false, menuWidth: 90 },
  columns: () => [
    { label: t('学生'), prop: 'studentName', width: 120 },
    { label: t('课程'), prop: 'courseName', minWidth: 160 },
    { label: t('类型'), prop: 'selectionType', width: 110 },
    { label: t('学分'), prop: 'credit', width: 90 },
    { label: t('状态'), prop: 'streamStatus', width: 110 },
  ],
})

const loadTerms = async (): Promise<void> => {
  try {
    const data = await listTerms()
    terms.value = data.items as unknown as RecordItem[]
    if (!selectedTerm.value && terms.value.length) selectedTerm.value = Number(terms.value[0].id)
  } catch {
    terms.value = []
  }
}

const loadCourses = async (): Promise<void> => {
  try {
    const data = await listAcademicCourses(selectedTerm.value || undefined)
    courses.value = data.items as RecordItem[]
  } catch {
    courses.value = []
  }
}

const doSelect = async (row: RecordItem): Promise<void> => {
  try {
    await selectCourse({ termId: selectedTerm.value, courseId: row.id })
    ElMessage.success(t('选课成功'))
    await loadCourses()
  } catch (error) {
    ElMessage.error((error as Error).message)
  }
}

const doDrop = async (row: RecordItem): Promise<void> => {
  try {
    await ElMessageBox.confirm(t('确认退选该课程？'), t('提示'), { type: 'warning' })
    await dropCourse(Number(row.selectionId || row.id))
    ElMessage.success(t('已退选'))
    await Promise.all([loadCourses(), selectionCrud.reload()])
  } catch (error) {
    if ((error as Error).message !== 'cancel') ElMessage.error((error as Error).message)
  }
}

const saveCourse = async (): Promise<void> => {
  try {
    await createAcademicCourse({ ...courseForm })
    showCourseForm.value = false
    ElMessage.success(t('课程已新增'))
    await loadCourses()
  } catch (error) {
    ElMessage.error((error as Error).message)
  }
}

onMounted(() => { void loadTerms().then(() => loadCourses()) })
</script>

<template>
  <section class="space-y-4">
    <div class="flex items-center justify-between">
      <div>
        <h2 class="text-lg font-medium">{{ t('选课与选科') }}</h2>
        <p class="mt-1 text-xs text-[var(--el-text-color-secondary)]">{{ t('名额与学分上限由后端强制校验') }}</p>
      </div>
      <div class="flex gap-2">
        <el-select v-model="selectedTerm" :placeholder="t('学期')" clearable size="small" class="w-48" @change="loadCourses">
          <el-option v-for="term in terms" :key="String(term.id)" :label="String(term.termName)" :value="Number(term.id)" />
        </el-select>
        <el-button v-permission="'school:course:create'" type="primary" size="small" @click="showCourseForm = true">
          {{ t('新增课程') }}
        </el-button>
      </div>
    </div>

    <div class="rounded-lg border border-[var(--el-border-color)] p-3">
      <div class="mb-2 text-sm font-medium">{{ t('可选课程') }}</div>
      <el-table :data="courses" size="small" stripe>
        <el-table-column prop="courseName" :label="t('课程名称')" min-width="150" />
        <el-table-column prop="courseType" :label="t('类型')" width="110" />
        <el-table-column prop="credit" :label="t('学分')" width="80" />
        <el-table-column label="已选/名额" width="110">
          <template #default="{ row }">{{ row.selectedCount }}/{{ row.capacity || '∞' }}</template>
        </el-table-column>
        <el-table-column :label="t('操作')" width="100">
          <template #default="{ row }">
            <el-button link type="primary" size="small" @click="doSelect(row as RecordItem)">{{ t('选课') }}</el-button>
          </template>
        </el-table-column>
      </el-table>
    </div>

    <div class="rounded-lg border border-[var(--el-border-color)] p-3">
      <div class="mb-2 text-sm font-medium">{{ t('选课记录') }}</div>
      <tvue-crud
        :permission="permission"
        :option="selectionCrud.option"
        :data="selectionCrud.data"
        :page="selectionCrud.page"
        v-model:search="selectionCrud.search"
        @on-load="selectionCrud.onLoad"
        @search-change="selectionCrud.onSearchChange"
        @search-reset="selectionCrud.onSearchReset"
      >
        <template #menu="{ row }">
          <el-button v-if="row.streamStatus === 'SELECTED'" link type="warning" size="small" @click="doDrop(row as RecordItem)">
            {{ t('退选') }}
          </el-button>
        </template>
      </tvue-crud>
    </div>

    <el-dialog v-model="showCourseForm" :title="t('新增课程')" width="480px">
      <el-form :model="courseForm" label-width="90px">
        <el-form-item :label="t('课程编码')"><el-input v-model="courseForm.courseCode" /></el-form-item>
        <el-form-item :label="t('课程名称')"><el-input v-model="courseForm.courseName" /></el-form-item>
        <el-form-item :label="t('学分')"><el-input-number v-model="courseForm.credit" :min="0" :step="0.5" /></el-form-item>
        <el-form-item :label="t('类型')">
          <el-select v-model="courseForm.courseType" class="w-full">
            <el-option label="必修 REQUIRED" value="REQUIRED" />
            <el-option label="选修 ELECTIVE" value="ELECTIVE" />
            <el-option label="选科 SUBJECT" value="SUBJECT" />
          </el-select>
        </el-form-item>
        <el-form-item :label="t('名额')"><el-input-number v-model="courseForm.capacity" :min="0" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button size="small" @click="showCourseForm = false">{{ t('取消') }}</el-button>
        <el-button type="primary" size="small" @click="saveCourse">{{ t('保存') }}</el-button>
      </template>
    </el-dialog>
  </section>
</template>
