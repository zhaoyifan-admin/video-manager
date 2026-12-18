<script setup lang="ts">
import { ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElMessage } from 'element-plus'
import SchoolResourcePage from '@/components/SchoolResourcePage.vue'
import { fetchChildScores, fetchMyChildren } from '@/api'

const { t } = useI18n()

const dialogVisible = ref(false)
const children = ref<Array<Record<string, unknown>>>([])
const scores = ref<Array<Record<string, unknown>>>([])
const currentName = ref('')

const openChildren = async (): Promise<void> => {
  try {
    const data = await fetchMyChildren()
    children.value = (Array.isArray(data) ? data : (data.items as Array<Record<string, unknown>>) || []) as Array<Record<string, unknown>>
    if (!children.value.length) {
      ElMessage.info(t('暂无绑定的学生'))
      return
    }
    dialogVisible.value = true
  } catch (error) {
    ElMessage.error((error as Error).message)
  }
}

const viewScores = async (child: Record<string, unknown>): Promise<void> => {
  try {
    currentName.value = String(child.student_name || child.studentName || '')
    const data = await fetchChildScores(Number(child.id))
    scores.value = (data.scores as Array<Record<string, unknown>>) || (data.items as Array<Record<string, unknown>>) || []
  } catch (error) {
    ElMessage.error((error as Error).message)
  }
}

/** 子女列表：tvue-crud 只读 + 自定义操作列（查看成绩）。 */
const childOption = {
  addBtn: false,
  editBtn: false,
  delBtn: false,
  searchShow: false,
  refreshBtn: false,
  menu: true,
  menuWidth: 110,
  column: [
    { label: t('姓名'), prop: 'student_name', width: 120 },
    { label: t('学号'), prop: 'student_no', width: 130 },
    { label: t('班级'), prop: 'class_name', minWidth: 150 },
    { label: t('关系'), prop: 'relation_type', width: 100 },
  ],
}

/** 成绩单：tvue-crud 纯只读。 */
const scoreOption = {
  addBtn: false,
  editBtn: false,
  delBtn: false,
  searchShow: false,
  refreshBtn: false,
  menu: false,
  column: [
    { label: t('课程'), prop: 'course_name', minWidth: 150 },
    { label: t('学期'), prop: 'term_name', width: 140 },
    { label: t('总分'), prop: 'total_score', width: 100, align: 'right' },
    { label: t('学分'), prop: 'credit', width: 90, align: 'right' },
    { label: t('绩点'), prop: 'grade_point', width: 90, align: 'right' },
  ],
}
</script>

<template>
  <SchoolResourcePage resource="stu_student">
    <template #actions="{ reload }">
      <el-button @click="openChildren">{{ t('我的子女') }}</el-button>
    </template>
  </SchoolResourcePage>

  <el-dialog v-model="dialogVisible" :title="t('我的子女')" width="min(94vw, 720px)">
    <tvue-crud :option="childOption" :data="children">
      <template #menu="{ row }">
        <el-button link type="primary" @click="viewScores(row)">{{ t('查看成绩') }}</el-button>
      </template>
    </tvue-crud>

    <el-divider v-if="scores.length" />

    <div v-if="scores.length">
      <p class="mb-2 text-sm font-medium text-nf-text">{{ currentName }} · {{ t('成绩单') }}</p>
      <tvue-crud :option="scoreOption" :data="scores" />
    </div>
  </el-dialog>
</template>
