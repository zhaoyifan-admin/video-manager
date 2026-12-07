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
</script>

<template>
  <SchoolResourcePage resource="stu_student">
    <template #actions="{ reload }">
      <el-button @click="openChildren">{{ t('我的子女') }}</el-button>
    </template>
  </SchoolResourcePage>

  <el-dialog v-model="dialogVisible" :title="t('我的子女')" width="min(94vw, 720px)">
    <el-table :data="children" empty-text="暂无绑定的学生">
      <el-table-column prop="student_name" :label="t('姓名')" width="120" />
      <el-table-column prop="student_no" :label="t('学号')" width="130" />
      <el-table-column prop="class_name" :label="t('班级')" min-width="150" />
      <el-table-column prop="relation_type" :label="t('关系')" width="100" />
      <el-table-column :label="t('操作')" width="120">
        <template #default="{ row }">
          <el-button link type="primary" @click="viewScores(row)">{{ t('查看成绩') }}</el-button>
        </template>
      </el-table-column>
    </el-table>

    <el-divider v-if="scores.length" />

    <div v-if="scores.length">
      <p class="mb-2 text-sm font-medium text-nf-text">{{ currentName }} · {{ t('成绩单') }}</p>
      <el-table :data="scores" size="small">
        <el-table-column prop="course_name" :label="t('课程')" min-width="150" />
        <el-table-column prop="term_name" :label="t('学期')" width="140" />
        <el-table-column prop="total_score" :label="t('总分')" width="100" align="right" />
        <el-table-column prop="credit" :label="t('学分')" width="90" align="right" />
        <el-table-column prop="grade_point" :label="t('绩点')" width="90" align="right" />
      </el-table>
    </div>
  </el-dialog>
</template>
