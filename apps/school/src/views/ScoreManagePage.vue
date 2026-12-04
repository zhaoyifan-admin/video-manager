<script setup lang="ts">
import { reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { useI18n } from 'vue-i18n'
import { createScore, listScores, listTerms, transitionScore, updateScore } from '../api'
import { useSchoolCrud } from '../composables/useSchoolCrud'
import { crudPermission } from '../utils/permission'
import type { RecordItem } from '../types/extended'

const { t } = useI18n()
const permission = crudPermission({ addBtn: 'school:score:create', editBtn: 'school:score:update' })
const terms = ref<RecordItem[]>([])
const showForm = ref(false)
const editing = ref(false)
const form = reactive({
  id: 0, termId: 0, studentId: 0, courseId: 0, examType: 'FINAL',
  score: 0, credit: 0, teacherId: 0, remark: '',
})

const statusTag = (status: string): string => ({
  DRAFT: 'info', SUBMITTED: 'warning', APPROVED: 'success', REJECTED: 'danger',
}[status] || 'info')

const crud = useSchoolCrud<RecordItem>({
  api: {
    list: listScores,
    create: (data) => createScore(data),
    update: (id, data) => updateScore(id, data),
  },
  searchKeys: [],
  permission,
  extra: { menuWidth: 240 },
  columns: () => [
    { label: t('学生'), prop: 'studentName', width: 120 },
    { label: t('课程'), prop: 'courseName', minWidth: 150 },
    { label: t('考试类型'), prop: 'examType', width: 110 },
    { label: t('分数'), prop: 'score', type: 'number', width: 90 },
    { label: t('学分'), prop: 'credit', width: 80 },
    { label: t('状态'), prop: 'streamStatus', width: 110 },
  ],
})

const openCreate = async (): Promise<void> => {
  try {
    const data = await listTerms()
    terms.value = data.items as unknown as RecordItem[]
  } catch { terms.value = [] }
  editing.value = false
  Object.assign(form, {
    id: 0, termId: terms.value[0] ? Number(terms.value[0].id) : 0,
    studentId: 0, courseId: 0, examType: 'FINAL', score: 0, credit: 0, teacherId: 0, remark: '',
  })
  showForm.value = true
}

const openEdit = (row: RecordItem): void => {
  editing.value = true
  Object.assign(form, {
    id: Number(row.id), termId: Number(row.termId || 0), studentId: Number(row.studentId || 0),
    courseId: Number(row.courseId || 0), examType: String(row.examType || 'FINAL'),
    score: Number(row.score || 0), credit: Number(row.credit || 0),
    teacherId: Number(row.teacherId || 0), remark: String(row.remark || ''),
  })
  showForm.value = true
}

const save = async (): Promise<void> => {
  try {
    const payload = { ...form }
    if (editing.value) await updateScore(form.id, payload)
    else await createScore(payload)
    showForm.value = false
    ElMessage.success(t('已保存'))
    await crud.reload()
  } catch (error) {
    ElMessage.error((error as Error).message)
  }
}

const doTransition = async (row: RecordItem, action: string): Promise<void> => {
  try {
    const result = await transitionScore(Number(row.id), action)
    ElMessage.success(t('操作成功'))
    row.streamStatus = result.streamStatus
    await crud.reload()
  } catch (error) {
    ElMessage.error((error as Error).message)
  }
}
</script>

<template>
  <section class="space-y-3">
    <div class="flex justify-end">
      <el-button v-permission="'school:score:create'" type="primary" size="small" @click="openCreate">
        {{ t('录入成绩') }}
      </el-button>
    </div>
    <tvue-crud
      :permission="permission"
      :option="crud.option"
      :data="crud.data"
      :page="crud.page"
      v-model:search="crud.search"
      @on-load="crud.onLoad"
      @search-change="crud.onSearchChange"
      @search-reset="crud.onSearchReset"
    >
      <template #streamStatus="{ row }">
        <el-tag :type="statusTag(String(row.streamStatus))" size="small">{{ row.streamStatus }}</el-tag>
      </template>
      <template #menu="{ row }">
        <el-button v-if="row.streamStatus === 'DRAFT'" v-permission="'school:score:update'" link type="primary" size="small" @click="openEdit(row as RecordItem)">
          {{ t('编辑') }}
        </el-button>
        <el-button v-if="row.streamStatus === 'DRAFT'" v-permission="'school:score:update'" link type="warning" size="small" @click="doTransition(row as RecordItem, 'submit')">
          {{ t('提交') }}
        </el-button>
        <el-button v-if="row.streamStatus === 'SUBMITTED'" v-permission="'school:score:approve'" link type="success" size="small" @click="doTransition(row as RecordItem, 'approve')">
          {{ t('审核') }}
        </el-button>
        <el-button v-if="row.streamStatus === 'SUBMITTED'" v-permission="'school:score:approve'" link type="danger" size="small" @click="doTransition(row as RecordItem, 'reject')">
          {{ t('退回') }}
        </el-button>
      </template>
    </tvue-crud>

    <el-dialog v-model="showForm" :title="editing ? t('编辑成绩') : t('录入成绩')" width="520px">
      <el-form :model="form" label-width="90px">
        <el-form-item :label="t('学期')"><el-select v-model="form.termId" class="w-full">
          <el-option v-for="term in terms" :key="String(term.id)" :label="String(term.termName)" :value="Number(term.id)" />
        </el-select></el-form-item>
        <el-form-item :label="t('学生ID')"><el-input-number v-model="form.studentId" :min="0" class="w-full" /></el-form-item>
        <el-form-item :label="t('课程ID')"><el-input-number v-model="form.courseId" :min="0" class="w-full" /></el-form-item>
        <el-form-item :label="t('考试类型')"><el-input v-model="form.examType" /></el-form-item>
        <el-form-item :label="t('分数')"><el-input-number v-model="form.score" :min="0" :max="100" /></el-form-item>
        <el-form-item :label="t('学分')"><el-input-number v-model="form.credit" :min="0" :step="0.5" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button size="small" @click="showForm = false">{{ t('取消') }}</el-button>
        <el-button type="primary" size="small" @click="save">{{ t('保存') }}</el-button>
      </template>
    </el-dialog>
  </section>
</template>
