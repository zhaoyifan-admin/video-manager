<script setup lang="ts">
import { ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElMessage } from 'element-plus'
import SchoolResourcePage from '@/components/SchoolResourcePage.vue'
import { fetchResources } from '@/api'

const { t } = useI18n()

const dialogVisible = ref(false)
const activities = ref<Array<Record<string, unknown>>>([])
const submitting = ref(false)
const form = ref({ activityId: 0, remark: '' })

const openSignup = async (): Promise<void> => {
  try {
    const all = await fetchResources()
    const target = all.find((item) => item.name === 'evt_activity')
    if (!target) return
    const { listResource } = await import('@/api')
    const result = await listResource<Record<string, unknown>>(target.url, { pageNum: 1, pageSize: 100 })
    activities.value = result.records || []
    dialogVisible.value = true
  } catch (error) {
    ElMessage.error((error as Error).message)
  }
}
</script>

<template>
  <SchoolResourcePage resource="evt_activity">
    <template #actions="{ reload }">
      <el-button @click="openSignup">{{ t('活动报名') }}</el-button>
    </template>
  </SchoolResourcePage>

  <el-dialog v-model="dialogVisible" :title="t('选择活动')" width="min(94vw, 760px)">
    <el-table :data="activities" empty-text="暂无活动">
      <el-table-column prop="activity_title" :label="t('活动名称')" min-width="200" />
      <el-table-column prop="activity_type" :label="t('类型')" width="120" />
      <el-table-column prop="start_time" :label="t('开始时间')" width="170" />
      <el-table-column prop="space_id" :label="t('活动场地')" width="120" />
      <el-table-column prop="max_count" :label="t('人数上限')" width="110" align="right" />
      <el-table-column prop="signup_count" :label="t('已报名')" width="110" align="right" />
    </el-table>
    <el-empty v-if="!activities.length" :description="t('暂无可报名的活动')" />
  </el-dialog>
</template>
