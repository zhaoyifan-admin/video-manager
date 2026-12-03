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
            <el-button v-permission="'log:login:clear'" type="warning" plain size="small"
                     :disabled="!page.total" @click="onClear('filtered')">
            {{ t('清空筛选结果') }}
          </el-button>
          <el-button v-permission="'log:login:clear'" type="danger" plain size="small"
                     :disabled="!page.total" @click="onClear('all')">
            {{ t('清空全部') }}
          </el-button>
        </div>
      </template>
      <template #success="{ row }">
        <el-tag :type="row.success ? 'success' : 'danger'" size="small">{{ row.success ? t('成功') : t('失败') }}</el-tag>
      </template>
    </tvue-crud>
  </div>
</template>

<script setup lang="ts">
import { t } from '@/locales'
import { useCrudSearch } from '@/utils/crud'
import { onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { clearLoginLogs, listLoginLogs, type LoginLogItem } from '@/api'
import { useAuditStore } from '@/stores/audit'
import { useAuditToggle } from '@/composables/useAuditToggle'

const audit = useAuditStore()
const { switching, onBeforeToggle, onChange } = useAuditToggle(audit)
onMounted(() => { void audit.refresh() })

const data = ref<LoginLogItem[]>([])
const search = reactive<Record<string, unknown>>({})
const page = reactive({ currentPage: 1, pageSize: 10, total: 0 })

const option = reactive<Record<string, unknown>>({
  card: true, border: false, stripe: true, menuWidth: 60, index: true, searchSpan: 6,
  addBtn: false, editBtn: false, delBtn: false, menu: false, height: 'auto',
  column: [
    { label: t("客户ID"), prop: 'customerId', search: true, width: 100 },
    { label: t("子系统"), prop: 'subCode', search: true, width: 120 },
    { label: t("账号"), prop: 'account', search: true, width: 160 },
    { label: t("登录 IP"), prop: 'loginIp', width: 150 },
    { label: t("结果"), prop: 'success', width: 90 },
    { label: t("失败原因"), prop: 'failReason', minWidth: 160 },
    { label: t("登录时间"), prop: 'createdAt', width: 170 },
  ],
})

const onLoad = async (
  paged: { currentPage: number; pageSize: number },
  params: Record<string, unknown>,
  done?: () => void,
): Promise<void> => {
  if (paged) { page.currentPage = paged.currentPage; page.pageSize = paged.pageSize }
  try {
    const result = await listLoginLogs({
      page: page.currentPage, pageSize: page.pageSize,
      account: params?.account,
      customerId: params?.customerId, subCode: params?.subCode,
    })
    data.value = result.items
    page.total = result.total
  } finally { done?.() }
}

const { onSearchChange, onSearchReset } = useCrudSearch(onLoad, page, search)

const onClear = async (mode: 'all' | 'filtered'): Promise<void> => {
  const isAll = mode === 'all'
  try {
    if (isAll) {
      await ElMessageBox.prompt(
        t('此操作将清空当前可见范围内的全部登录日志，且不可恢复。请输入「清空」确认。'),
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
    const params = isAll ? { mode: 'all' }
      : { mode: 'filtered', account: search?.account, customerId: search?.customerId, subCode: search?.subCode }
    const result = await clearLoginLogs(params)
    ElMessage.success(t('已清空 {count} 条', { count: result.deleted }))
    onSearchReset()
  } catch (err) {
    ElMessage.error((err as Error).message || t('清空失败'))
  }
}
</script>
