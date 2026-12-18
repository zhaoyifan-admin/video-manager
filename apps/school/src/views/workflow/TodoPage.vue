<script setup lang="ts">
import { computed, reactive, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElMessage } from 'element-plus'
import { fetchTodo, handleTask } from '@/api'
import { useCrudSearch } from '@/utils/crud'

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

/** 业务类型字典：表格渲染与搜索下拉共用 tvue 列内置 dicData。 */
const bizDic = Object.entries(BIZ_LABELS).map(([value, label]) => ({ value, label }))

const search = reactive<Record<string, unknown>>({})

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

// 列表首载与刷新统一走 crud 的 @on-load（tvue 本地 :data 模式挂载即触发，与 SchoolResourcePage 同口径）；
// 搜索绑定：接口不支持筛选参数，onSearchChange 同步 search 并重拉列表，展示侧 filteredRows 本地过滤，done 由 useCrudSearch 内部必调。
const { onLoad, onSearchChange, onSearchReset } = useCrudSearch(load, undefined, search)

const filteredRows = computed<TodoRow[]>(() => {
  const title = String(search.biz_title || '').trim().toLowerCase()
  const type = String(search.biz_type || '')
  const user = String(search.apply_user_name || '').trim().toLowerCase()
  if (!title && !type && !user) return rows.value
  return rows.value.filter((row) => {
    if (title && !String(row.biz_title || '').toLowerCase().includes(title)) return false
    if (type && row.biz_type !== type) return false
    if (user && !String(row.apply_user_name || '').toLowerCase().includes(user)) return false
    return true
  })
})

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

/** 待办列表：tvue-crud 只读。类型→文案走列内置 dicData（表格自动渲染标签），搜索区按 tvue search 口径。 */
const todoOption = {
  card: true,
  addBtn: false,
  editBtn: false,
  delBtn: false,
  menuWidth: 100,
  searchMenuSpan: 6,
  column: [
    { label: t('业务标题'), prop: 'biz_title', minWidth: 220, overHidden: true, search: true },
    { label: t('业务类型'), prop: 'biz_type', width: 120, dicData: bizDic, search: true },
    { label: t('审批节点'), prop: 'task_name', width: 160, overHidden: true },
    { label: t('发起人'), prop: 'apply_user_name', width: 120, search: true },
    { label: t('到达时间'), prop: 'arrive_time', width: 180 },
  ],
}
</script>

<template>
  <section class="console-page">
    <div class="rounded-xl" v-loading="loading">
      <tvue-crud
        :option="todoOption"
        :data="filteredRows"
        v-model:search="search"
        @on-load="onLoad"
        @search-change="onSearchChange"
        @search-reset="onSearchReset"
        @refresh-change="onLoad"
      >
        <template #menu="{ row }">
          <el-button link type="primary" @click="openHandle(row)">{{ t('处理') }}</el-button>
        </template>
      </tvue-crud>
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
