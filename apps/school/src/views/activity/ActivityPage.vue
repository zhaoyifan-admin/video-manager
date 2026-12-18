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

/** 活动选择列表：tvue-crud 纯只读。 */
const activityOption = {
  addBtn: false,
  editBtn: false,
  delBtn: false,
  searchShow: false,
  refreshBtn: false,
  menu: false,
  column: [
    { label: t('活动名称'), prop: 'activity_title', minWidth: 200 },
    { label: t('类型'), prop: 'activity_type', width: 120 },
    { label: t('开始时间'), prop: 'start_time', width: 170 },
    { label: t('活动场地'), prop: 'space_id', width: 120 },
    { label: t('人数上限'), prop: 'max_count', width: 110, align: 'right' },
    { label: t('已报名'), prop: 'signup_count', width: 110, align: 'right' },
  ],
}
</script>

<template>
  <SchoolResourcePage resource="evt_activity">
    <template #actions="{ reload }">
      <el-button @click="openSignup">{{ t('活动报名') }}</el-button>
    </template>
  </SchoolResourcePage>

  <el-dialog v-model="dialogVisible" :title="t('选择活动')" width="min(94vw, 760px)">
    <tvue-crud :option="activityOption" :data="activities" />
  </el-dialog>
</template>
