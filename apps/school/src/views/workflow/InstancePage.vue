<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElMessage } from 'element-plus'
import SchoolResourcePage from '@/components/SchoolResourcePage.vue'
import { fetchInstanceDetail, fetchMyInstances } from '@/api'

const { t } = useI18n()

const dialogVisible = ref(false)
const instances = ref<Array<Record<string, unknown>>>([])
const detail = ref<Record<string, unknown> | null>(null)
const logs = ref<Array<Record<string, unknown>>>([])
const loading = ref(false)

const STATUS_LABELS: Record<string, string> = {
  RUNNING: '审批中', APPROVED: '已通过', REJECTED: '已驳回', CANCELED: '已撤销',
}

const openMine = async (): Promise<void> => {
  loading.value = true
  try {
    const data = await fetchMyInstances()
    instances.value = (Array.isArray(data) ? data : (data.items as Array<Record<string, unknown>>) || []) as Array<Record<string, unknown>>
    dialogVisible.value = true
  } catch (error) {
    ElMessage.error((error as Error).message)
  } finally {
    loading.value = false
  }
}

const openDetail = async (row: Record<string, unknown>): Promise<void> => {
  try {
    const data = await fetchInstanceDetail(Number(row.id))
    detail.value = data
    logs.value = (data.logs as Array<Record<string, unknown>>) || []
  } catch (error) {
    ElMessage.error((error as Error).message)
  }
}

onMounted(() => { void openMine() })
</script>

<template>
  <SchoolResourcePage resource="wf_instance">
    <template #actions="{ reload }">
      <el-button @click="openMine">{{ t('我发起的') }}</el-button>
    </template>
  </SchoolResourcePage>

  <el-dialog v-model="dialogVisible" :title="t('我发起的流程')" width="min(94vw, 860px)">
    <el-table :data="instances" v-loading="loading" empty-text="暂无流程实例">
      <el-table-column prop="instance_no" :label="t('流程编号')" width="220" />
      <el-table-column prop="biz_title" :label="t('业务标题')" min-width="180" show-overflow-tooltip />
      <el-table-column prop="status" :label="t('状态')" width="110">
        <template #default="{ row }">
          {{ STATUS_LABELS[row.status] || row.status }}
        </template>
      </el-table-column>
      <el-table-column prop="start_time" :label="t('发起时间')" width="170" />
      <el-table-column :label="t('操作')" width="110">
        <template #default="{ row }">
          <el-button link type="primary" @click="openDetail(row)">{{ t('详情') }}</el-button>
        </template>
      </el-table-column>
    </el-table>

    <template v-if="detail">
      <el-divider />
      <el-descriptions :column="2" size="small" border>
        <el-descriptions-item :label="t('流程编号')">{{ detail.instance_no }}</el-descriptions-item>
        <el-descriptions-item :label="t('业务类型')">{{ detail.biz_type }}</el-descriptions-item>
        <el-descriptions-item :label="t('业务标题')">{{ detail.biz_title }}</el-descriptions-item>
        <el-descriptions-item :label="t('当前节点')">{{ detail.current_node_key }}</el-descriptions-item>
      </el-descriptions>

      <el-divider />
      <p class="mb-2 text-sm font-medium text-nf-text">{{ t('审批轨迹') }}</p>
      <el-timeline>
        <el-timeline-item
          v-for="(log, index) in logs"
          :key="index"
          :timestamp="String(log.action_time || '')"
        >
          {{ log.node_key }} · {{ log.action }} · {{ log.opinion }}
        </el-timeline-item>
      </el-timeline>
    </template>
  </el-dialog>
</template>
