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
      <template #success="{ row }">
        <el-tag :type="row.success ? 'success' : 'danger'" size="small">{{ row.success ? t('成功') : t('失败') }}</el-tag>
      </template>
    </tvue-crud>
  </div>
</template>

<script setup lang="ts">
import { t } from '@/locales'
import { useCrudSearch } from '@/utils/crud'
import { reactive, ref } from 'vue'
import { listLoginLogs, type LoginLogItem } from '../../api'

const data = ref<LoginLogItem[]>([])
const search = reactive<Record<string, unknown>>({})
const page = reactive({ currentPage: 1, pageSize: 10, total: 0 })

const option = reactive<Record<string, unknown>>({
  card: true, border: false, stripe: true, menuWidth: 60, index: true, searchSpan: 6,
  addBtn: false, editBtn: false, delBtn: false, menu: false,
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
</script>
