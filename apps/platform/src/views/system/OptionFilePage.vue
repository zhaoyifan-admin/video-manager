<template>
  <div class="console-page">
    <tvue-crud
        :permission="permission"
        :option="option"
        :data="data"
        :page="page"
        v-model:search="search"
        @on-load="onLoad"
        @search-change="onSearchChange"
        @search-reset="onSearchReset"
        @row-del="onDelete"
    >
      <template #menu="{ row, size }">
        <el-button link type="primary" :size="size" @click="openView(row)">
          {{ t('查看') }}
        </el-button>
        <el-button link type="primary" :size="size" @click="download(row)">
          {{ t('下载') }}
        </el-button>
      </template>
      <template #sizeBytes="{ row }">{{ formatSize(row.sizeBytes) }}</template>
      <template #contentHash="{ row }">
        <span class="font-mono text-xs text-nf-text-secondary">{{ String(row.contentHash).slice(0, 12) }}</span>
      </template>
      <template #subCode="{ row }">
        <el-tag size="small" :type="row.subCode === 'main' ? 'success' : 'info'">
          {{ subLabel(row.subCode) }}
        </el-tag>
      </template>
    </tvue-crud>

    <el-dialog v-model="viewOpen" :title="`${t('配置详情 · ')}${viewRow?.optionKey || ''}`" width="760px">
      <el-descriptions :column="2" border size="small" class="mb-3">
        <el-descriptions-item :label="t('所属系统')">{{ subLabel(viewRow?.subCode) }}</el-descriptions-item>
        <el-descriptions-item :label="t('大小')">{{ formatSize(viewRow?.sizeBytes || 0) }}</el-descriptions-item>
        <el-descriptions-item :label="t('最近更新人')">{{ viewRow?.updatedByName || viewRow?.updatedBy || '-' }}</el-descriptions-item>
        <el-descriptions-item :label="t('最近更新时间')">{{ viewRow?.updatedAt || '-' }}</el-descriptions-item>
        <el-descriptions-item :label="t('内容指纹（SHA-256）')" :span="2">
          <span class="font-mono text-xs">{{ viewRow?.contentHash || '-' }}</span>
        </el-descriptions-item>
      </el-descriptions>
      <pre class="max-h-[420px] overflow-auto rounded bg-nf-bg-soft p-3 font-mono text-xs leading-5 whitespace-pre-wrap">{{ prettyContent }}</pre>
      <template #footer>
        <el-button @click="viewOpen = false">{{ t('关闭') }}</el-button>
        <el-button type="primary" @click="download(viewRow!)">{{ t('下载') }}</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import {t} from '@/locales'
import {crudPermission} from '@/utils/permission'
import {queryValue, useCrudSearch} from '@/utils/crud'
import {computed, reactive, ref} from 'vue'
import {ElMessage, ElMessageBox} from 'element-plus'
import {
  deleteOptionFile, getOptionFileDetail, listOptionFiles,
  type OptionFileDetail, type OptionFileItem,
} from '@/api'

const permission = crudPermission({
  delBtn: 'system:option:delete',
})

const data = ref<OptionFileItem[]>([])
const search = reactive<Record<string, unknown>>({})
const page = reactive({currentPage: 1, pageSize: 10, total: 0})

const subOptions = [
  {label: t('平台'), value: 'main'},
  {label: t('视频子系统'), value: 'video'},
  {label: t('物业子系统'), value: 'property'},
  {label: t('智慧校园'), value: 'school'},
]

const option = reactive<Record<string, unknown>>({
  card: true, border: false, stripe: true, menuWidth: 170, index: true, searchSpan: 6,
  addBtn: false, editBtn: false, delBtn: true, refreshBtn: true, optionFileBtn: true,
  optionFileUrl: '/school/api/system/option-files?key=school-student-list',
  optionFileUploadUrl: '/school/api/system/option-files?key=school-student-list',
  column: [
    {label: t('配置标识'), prop: 'optionKey', search: true},
    {
      label: t('所属系统'), prop: 'subCode',
      type: 'select', dicData: subOptions, props: {label: 'label', value: 'value'}, search: true,
    },
    {label: t('大小'), prop: 'sizeBytes'},
    {label: t('内容指纹'), prop: 'contentHash'},
    {label: t('最近更新人'), prop: 'updatedByName'},
    {label: t('最近更新时间'), prop: 'updatedAt'},
  ],
})

const subLabel = (subCode?: string): string =>
  subOptions.find((item) => item.value === subCode)?.label || subCode || '-'

const formatSize = (bytes?: number): string => {
  const size = Number(bytes || 0)
  return size >= 1024 ? `${(size / 1024).toFixed(1)} KB` : `${size} B`
}

const fetchRows = async (paged: {
  currentPage: number;
  pageSize: number
}, params: Record<string, unknown>, done?: () => void): Promise<void> => {
  if (paged) {
    page.currentPage = paged.currentPage;
    page.pageSize = paged.pageSize
  }
  try {
    const result = await listOptionFiles({
      page: page.currentPage, pageSize: page.pageSize,
      keyword: queryValue(params, 'keyword', 'optionKey'), subCode: params?.subCode,
    })
    data.value = result.items
    page.total = result.total
  } finally {
    done?.()
  }
}

const {onLoad, onSearchChange, onSearchReset} = useCrudSearch(fetchRows, page, search)

// ===== 查看 =====
const viewOpen = ref(false)
const viewRow = ref<OptionFileDetail>()
const prettyContent = computed(() =>
  viewRow.value ? JSON.stringify(viewRow.value.content, null, 2) : '',
)

const openView = async (row: OptionFileItem): Promise<void> => {
  try {
    viewRow.value = await getOptionFileDetail(row.optionKey)
    viewOpen.value = true
  } catch (error) {
    ElMessage.error((error as Error).message)
  }
}

// ===== 下载 =====
const download = (row: OptionFileItem): void => {
  if (!viewRow.value || viewRow.value.optionKey !== row.optionKey) {
    // 列表行直接下载：先取详情，保证内容与库内一致
    getOptionFileDetail(row.optionKey).then((detail) => {
      saveBlob(detail)
    }).catch((error: Error) => ElMessage.error(error.message))
    return
  }
  saveBlob(viewRow.value)
}

const saveBlob = (detail: OptionFileDetail): void => {
  const blob = new Blob([JSON.stringify(detail.content, null, 2)], {type: 'application/json'})
  const url = URL.createObjectURL(blob)
  const anchor = document.createElement('a')
  anchor.href = url
  anchor.download = `${detail.optionKey}.json`
  anchor.click()
  URL.revokeObjectURL(url)
}

// ===== 删除 =====
const onDelete = async (row: OptionFileItem, done: () => void): Promise<void> => {
  try {
    await ElMessageBox.confirm(
        t('删除后，对应 crud 页面下次加载将回到默认列配置。确认删除？'),
        t('删除配置文件'),
        {type: 'warning'},
    )
  } catch {
    return
  }
  try {
    await deleteOptionFile(row.optionKey)
    ElMessage.success(t('配置文件已删除'))
    done()
    await onLoad(page, search)
  } catch (error) {
    ElMessage.error((error as Error).message)
    done()
  }
}
</script>
