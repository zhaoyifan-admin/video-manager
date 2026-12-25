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
      <template #menu-before="{ row, size }">
        <el-button v-if="can('system:option:view')" link type="primary" :size="size" @click="openView(row)">
          {{ t('查看') }}
        </el-button>
        <el-button v-if="can('system:option:edit')" link type="primary" :size="size" @click="openEdit(row)">
          {{ t('编辑') }}
        </el-button>
        <el-button v-if="can('system:option:download')" link type="primary" :size="size" @click="download(row)">
          {{ t('下载') }}
        </el-button>
      </template>
      <template #componentLabel="{ row }">
        <el-tag v-if="row.componentLabel" size="small" effect="plain" type="success">
          {{ row.componentLabel }}
        </el-tag>
        <span v-else class="text-xs text-nf-text-secondary">{{ t('未关联组件') }}</span>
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
        <el-descriptions-item :label="t('关联组件')">{{ viewRow?.componentLabel || t('未关联组件') }}</el-descriptions-item>
        <el-descriptions-item :label="t('所属系统')">{{ subLabel(viewRow?.subCode) }}</el-descriptions-item>
        <el-descriptions-item :label="t('大小')">{{ formatSize(viewRow?.sizeBytes || 0) }}</el-descriptions-item>
        <el-descriptions-item :label="t('最近更新人')">{{ viewRow?.updatedByName || viewRow?.updatedBy || '-' }}</el-descriptions-item>
        <el-descriptions-item :label="t('最近更新时间')">{{ viewRow?.updatedAt || '-' }}</el-descriptions-item>
        <el-descriptions-item :label="t('内容指纹（SHA-256）')" :span="2">
          <span class="font-mono text-xs block" style="width: 220px">{{ viewRow?.contentHash || '-' }}</span>
        </el-descriptions-item>
      </el-descriptions>
      <pre class="max-h-[420px] overflow-auto rounded bg-nf-bg-soft p-3 font-mono text-xs leading-5 whitespace-pre-wrap">{{ prettyContent }}</pre>
      <template #footer>
        <el-button @click="viewOpen = false">{{ t('关闭') }}</el-button>
        <el-button type="primary" @click="download(viewRow!)">{{ t('下载') }}</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="editOpen" :title="`${t('配置编辑 · ')}${editKey}`" width="760px">
      <el-alert type="info" :closable="false" class="mb-3" :title="t('内容必须是一个 JSON 对象（{ ... }）；保存后对应 crud 页面重新进入即生效')" />
      <el-input v-model="editContent" type="textarea" :rows="18" class="font-mono" spellcheck="false" />
      <template #footer>
        <el-button @click="editOpen = false">{{ t('取消') }}</el-button>
        <el-button type="primary" :loading="saving" @click="saveEdit">{{ t('保存') }}</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import {t} from '@/locales'
import {can, crudPermission} from '@/utils/permission'
import {usePageOptionFileUrl} from '@/utils/optionFileUrl'
import {queryValue, useCrudSearch} from '@/utils/crud'
import {computed, reactive, ref, watch} from 'vue'
import {ElMessage, ElMessageBox} from 'element-plus'
import {
  deleteOptionFile, getOptionFileDetail, listOptionFiles, request, updateOptionFile,
  type OptionFileDetail, type OptionFileItem,
} from '@/api'

const optionFileUrl = usePageOptionFileUrl()
const absoluteUrl = (path: string): string => new URL(path, location.origin).href

// 复用平台 http 实例：自动携带标签会话头与凭据；GET 走 _raw 透传无信封配置对象。
const fetchOptionConfig = (url: string): Promise<Record<string, unknown>> =>
  request({url: absoluteUrl(url), _raw: true})

const uploadOptionConfig = (config: Record<string, unknown>): Promise<unknown> =>
  request({url: absoluteUrl(optionFileUrl.value), method: 'POST', data: config})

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
  card: true, border: false, stripe: true, menuWidth: 210, index: true, searchSpan: 6,
  addBtn: false, editBtn: false, delBtn: true, refreshBtn: true, optionFileBtn: false,
  optionFileFetch: fetchOptionConfig,
  optionFileUpload: uploadOptionConfig,
  column: [
    {label: t('配置标识'), prop: 'optionKey', search: true},
    {
      label: t('所属系统'), prop: 'subCode',
      type: 'select', dicData: subOptions, props: {label: 'label', value: 'value'}, search: true,
    },
    {label: t('关联组件'), prop: 'componentLabel'},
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

// 配置标识来自当前路由 meta（组件标识管理统一声明）；路由切换时同步 tvue option
watch(optionFileUrl, (url) => {
  option.optionFileUrl = url
  option.optionFileUploadUrl = url
}, { immediate: true })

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

// ===== 编辑 =====
const editOpen = ref(false)
const editKey = ref('')
const editContent = ref('')
const saving = ref(false)

const openEdit = async (row: OptionFileItem): Promise<void> => {
  try {
    // 先取详情再入编辑态，保证文本框内容与库内一致
    const detail = await getOptionFileDetail(row.optionKey)
    editKey.value = detail.optionKey
    editContent.value = JSON.stringify(detail.content, null, 2)
    editOpen.value = true
  } catch (error) {
    ElMessage.error((error as Error).message)
  }
}

const saveEdit = async (): Promise<void> => {
  let payload: Record<string, unknown>
  try {
    payload = JSON.parse(editContent.value)
  } catch {
    ElMessage.error(t('内容不是合法 JSON，请检查后再保存'))
    return
  }
  if (!payload || typeof payload !== 'object' || Array.isArray(payload)) {
    ElMessage.error(t('内容必须是一个 JSON 对象（{ ... }）'))
    return
  }
  saving.value = true
  try {
    const result = await updateOptionFile(editKey.value, payload)
    ElMessage.success(result.deduped ? t('内容未变化，已跳过写入') : t('配置文件已保存'))
    editOpen.value = false
    await onLoad(page, search)
  } catch (error) {
    ElMessage.error((error as Error).message)
  } finally {
    saving.value = false
  }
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
