<template>
  <div class="console-page">
    <tvue-crud
      :option="option"
      :data="data"
      :page="page"
      v-model:search="search"
      @on-load="onLoad"
      @search-change="onSearchChange"
      @search-reset="onSearchReset"
    >
      <template #menu-left="{ row, size }">
        <div v-permission="'system:audit:toggle'" class="flex items-center gap-2 text-sm text-slate-400">
          <span>{{ t('日志记录') }}</span>
          <el-switch v-model="audit.enabled" :loading="switching" :before-change="onBeforeToggle" @change="onChange" />
          <span :class="audit.enabled ? 'text-emerald-400' : 'text-slate-500'">
            {{ audit.enabled ? t('已开启') : t('已关闭') }}
          </span>
          <el-button v-permission="'log:operation:clear'" type="warning" plain size="small"
                   :disabled="!page.total" @click="onClear('filtered')">
            {{ t('清空筛选结果') }}
          </el-button>
          <el-button v-permission="'log:operation:clear'" type="danger" plain size="small"
                     :disabled="!page.total" @click="onClear('all')">
            {{ t('清空全部') }}
          </el-button>
        </div>
      </template>
      <template #operator="{ row }">
        <span>{{ operatorText(row) }}</span>
      </template>
      <template #success="{ row }">
        <el-tag :type="row.success ? 'success' : 'danger'" size="small">{{ row.success ? t('成功') : t('失败') }}</el-tag>
      </template>
      <template #target="{ row }">
        <el-popover placement="top-start" :width="420" trigger="click">
          <template #reference>
            <el-button link type="primary" size="small">{{ t("查看快照") }}</el-button>
          </template>
          <pre class="text-xs whitespace-pre-wrap break-all">{{ formatJson(row.target) }}</pre>
        </el-popover>
      </template>
    </tvue-crud>
  </div>
</template>

<script setup lang="ts">
import { t } from '@/locales'
import { useCrudSearch } from '@/utils/crud'
import { onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { clearOperationLogs, listOperationLogs, type OperationLogItem } from '@/api'
import { useAuditStore } from '@/stores/audit'
import { useAuditToggle } from '@/composables/useAuditToggle'

const audit = useAuditStore()
const { switching, onBeforeToggle, onChange } = useAuditToggle(audit)
onMounted(() => { void audit.refresh() })

const data = ref<OperationLogItem[]>([])
const search = reactive<Record<string, unknown>>({})
const page = reactive({ currentPage: 1, pageSize: 10, total: 0 })

const option = reactive<Record<string, unknown>>({
  card: true, border: false, stripe: true, menuWidth: 60, index: true, searchSpan: 6,
  addBtn: false, editBtn: false, delBtn: false, menu: false, searchMenuSpan: 12, height: 'auto',
  column: [
    { label: t("客户ID"), prop: 'customerId', search: true, width: 100 },
    { label: t("子系统"), prop: 'subCode', search: true, width: 120 },
    { label: t("权限码"), prop: 'permissionCode', search: true, width: 180 },
    { label: t("操作人"), prop: 'operator', width: 140 },
    { label: t("模块"), prop: 'moduleCode', search: true, width: 170 },
    { label: t("动作"), prop: 'actionCode', width: 110 },
    { label: t("请求路径"), prop: 'requestPath', search: true, minWidth: 210 },
    { label: t("结果"), prop: 'success', width: 90 },
    { label: t("耗时(ms)"), prop: 'costMs', width: 100 },
    { label: t("参数快照"), prop: 'target', width: 100 },
    { label: t("操作时间"), prop: 'createdAt', width: 170 },
  ],
})

const onLoad = async (
  paged: { currentPage: number; pageSize: number },
  params: Record<string, unknown>,
  done?: () => void,
): Promise<void> => {
  if (paged) { page.currentPage = paged.currentPage; page.pageSize = paged.pageSize }
  try {
    const result = await listOperationLogs({
      page: page.currentPage, pageSize: page.pageSize,
      moduleCode: params?.moduleCode, requestPath: params?.requestPath,
      customerId: params?.customerId, subCode: params?.subCode,
      permissionCode: params?.permissionCode,
    })
    data.value = result.items
    page.total = result.total
  } finally { done?.() }
}

const { onSearchChange, onSearchReset } = useCrudSearch(onLoad, page, search)

const filterParams = (): Record<string, unknown> => ({
  moduleCode: search?.moduleCode, requestPath: search?.requestPath,
  customerId: search?.customerId, subCode: search?.subCode,
  permissionCode: search?.permissionCode,
})

const onClear = async (mode: 'all' | 'filtered'): Promise<void> => {
  const isAll = mode === 'all'
  try {
    if (isAll) {
      await ElMessageBox.prompt(
        t('此操作将清空当前可见范围内的全部操作日志，且不可恢复。请输入「清空」确认。'),
        t('危险操作'),
        { type: 'warning', confirmButtonText: t('清空'), cancelButtonText: t('取消'),
          inputValidator: (v: string | null) => v?.trim() === t('清空') || t('请输入「清空」') },
      )
    } else {
      await ElMessageBox.confirm(t('确认清空当前筛选结果？不可恢复。'), t('提示'),
        { type: 'warning', confirmButtonText: t('清空'), cancelButtonText: t('取消') })
    }
  } catch { return }
  try {
    const result = await clearOperationLogs(
      isAll ? { mode: 'all' } : { mode: 'filtered', ...filterParams() },
    )
    ElMessage.success(t('已清空 {count} 条', { count: result.deleted }))
    onSearchReset()
  } catch (err) {
    ElMessage.error((err as Error).message || t('清空失败'))
  }
}

const operatorText = (row: OperationLogItem): string => {
  const op = row.operator
  if (op && typeof op === 'object' && !Array.isArray(op)) {
    return String(op.username || op.id || '-')
  }
  return op ? String(op) : `#${row.operatorId}`
}

const formatJson = (value: unknown): string => {
  if (value == null) return '-'
  if (typeof value === 'string') return value
  try { return JSON.stringify(value, null, 2) } catch { return String(value) }
}
</script>
