<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElMessage } from 'element-plus'
import { fetchTodo, handleTask } from '@/api'

const { t } = useI18n()

interface TodoRow {
  id: number
  task_name: string
  arrive_time: string
  instance_id: number
  node_key: string
  biz_type: string
  biz_title: string
  apply_user_name: string
}

const rows = ref<TodoRow[]>([])
const loading = ref(false)
const dialogVisible = ref(false)
const current = ref<TodoRow | null>(null)
const opinion = ref('')
const submitting = ref(false)

const BIZ_LABELS: Record<string, string> = {
  LEAVE: '请假',
  REIMBURSE: '报销',
  SEAL: '用章',
  CERTIFICATE: '证明',
  CONTRACT: '合同',
  PURCHASE: '采购',
  REPAIR: '报修',
  BOOKING: '预约',
  STATUS_CHANGE: '学籍异动',
  HR_TRANSFER: '人事异动',
}

const bizLabel = (key: string): string => BIZ_LABELS[key] || key

const load = async (): Promise<void> => {
  loading.value = true
  try {
    const data = await fetchTodo()
    rows.value = (Array.isArray(data) ? data : (data.items as TodoRow[]) || []) as TodoRow[]
  } catch (error) {
    ElMessage.error((error as Error).message)
  } finally {
    loading.value = false
  }
}

onMounted(load)

const openHandle = (row: TodoRow): void => {
  current.value = row
  opinion.value = ''
  dialogVisible.value = true
}

const submit = async (action: 'APPROVE' | 'REJECT'): Promise<void> => {
  if (!current.value) return
  submitting.value = true
  try {
    await handleTask(current.value.id, { action, opinion: opinion.value })
    ElMessage.success(action === 'APPROVE' ? t('已同意') : t('已驳回'))
    dialogVisible.value = false
    await load()
  } catch (error) {
    ElMessage.error((error as Error).message)
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <section class="space-y-4">
    <div class="flex flex-wrap items-end justify-between gap-3">
      <div>
        <h2 class="text-lg font-medium text-nf-text">{{ t('待办中心') }}</h2>
        <p class="mt-1 text-xs text-nf-text-muted">{{ t('按角色授权的审批任务，支持同意与驳回') }}</p>
      </div>
      <el-button :loading="loading" @click="load">{{ t('刷新') }}</el-button>
    </div>

    <div class="rounded-xl border border-nf-border bg-nf-card">
      <el-table :data="rows" v-loading="loading" empty-text="暂无待办任务">
        <el-table-column prop="biz_title" :label="t('业务标题')" min-width="220" show-overflow-tooltip />
        <el-table-column :label="t('业务类型')" width="120">
          <template #default="{ row }">
            <el-tag size="small" effect="plain">{{ bizLabel(row.biz_type) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="task_name" :label="t('审批节点')" width="160" />
        <el-table-column prop="apply_user_name" :label="t('发起人')" width="120" />
        <el-table-column prop="arrive_time" :label="t('到达时间')" width="180" />
        <el-table-column :label="t('操作')" width="140" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" @click="openHandle(row)">{{ t('处理') }}</el-button>
          </template>
        </el-table-column>
      </el-table>
    </div>

    <el-dialog v-model="dialogVisible" :title="t('审批处理')" width="min(92vw, 480px)">
      <div v-if="current" class="space-y-3">
        <el-descriptions :column="1" size="small" border>
          <el-descriptions-item :label="t('业务标题')">{{ current.biz_title }}</el-descriptions-item>
          <el-descriptions-item :label="t('业务类型')">{{ bizLabel(current.biz_type) }}</el-descriptions-item>
          <el-descriptions-item :label="t('审批节点')">{{ current.task_name }}</el-descriptions-item>
          <el-descriptions-item :label="t('发起人')">{{ current.apply_user_name || '—' }}</el-descriptions-item>
        </el-descriptions>
        <el-input
          v-model="opinion"
          type="textarea"
          :rows="4"
          :placeholder="t('请输入审批意见')"
        />
      </div>
      <template #footer>
        <el-button @click="dialogVisible = false">{{ t('取消') }}</el-button>
        <el-button type="danger" :loading="submitting" @click="submit('REJECT')">
          {{ t('驳回') }}
        </el-button>
        <el-button type="primary" :loading="submitting" @click="submit('APPROVE')">
          {{ t('同意') }}
        </el-button>
      </template>
    </el-dialog>
  </section>
</template>
