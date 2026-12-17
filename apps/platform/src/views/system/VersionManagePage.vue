<template>
  <div class="console-page">
    <tvue-crud
        ref="crudRef"
        :permission="permission"
        :option="option"
        :data="data"
        :page="page"
        v-model:search="search"
        @on-load="onLoad"
        @search-change="onSearchChange"
        @search-reset="onSearchReset"
        @refresh-change="onLoad"
    >
      <template #menu-left>
        <el-button v-permission="'system:version:create'" type="primary" @click="openUpload">
          {{ t('上传新版本') }}
        </el-button>
      </template>
      <template #status="{ row }">
        <el-tag :type="statusTag((row as AppVersionItem).status)" size="small">
          {{ statusText((row as AppVersionItem).status) }}
        </el-tag>
      </template>
      <template #menu="{ row }">
        <el-button link type="primary" @click="showDescription(row as AppVersionItem)">
          {{ t('更新描述') }}
        </el-button>
        <el-button v-if="(row as AppVersionItem).status === 'DRAFT'"
                   v-permission="'system:version:publish'" link type="success" @click="doPublish(row as AppVersionItem)">
          {{ t('发布') }}
        </el-button>
        <el-button v-if="canApply(row as AppVersionItem)"
                   v-permission="'system:version:apply'" link type="danger" @click="doApply(row as AppVersionItem)">
          {{ t('应用更新') }}
        </el-button>
        <el-button v-if="canRollback(row as AppVersionItem)"
                   v-permission="'system:version:rollback'" link type="warning" @click="doRollback(row as AppVersionItem)">
          {{ t('回滚') }}
        </el-button>
        <el-button v-if="(row as AppVersionItem).status === 'DRAFT'"
                   v-permission="'system:version:delete'" link type="danger" @click="doDelete(row as AppVersionItem)">
          {{ t('删除') }}
        </el-button>
      </template>
    </tvue-crud>

    <el-dialog v-model="uploadVisible" :title="t('上传新版本')" width="560px" @closed="resetUpload">
      <el-form :model="uploadForm" label-width="90px">
        <el-form-item :label="t('所属系统')" required>
          <el-select v-model="uploadForm.subCode" class="w-full" :placeholder="t('选择要更新的系统')">
            <el-option v-for="item in subOptions" :key="item.value" :label="item.label" :value="item.value"/>
          </el-select>
        </el-form-item>
        <el-form-item :label="t('版本号')" required>
          <el-input v-model="uploadForm.version" :placeholder="t('如 1.4.0，同一系统内不可重复')"/>
        </el-form-item>
        <el-form-item :label="t('更新描述')" required>
          <el-input v-model="uploadForm.description" type="textarea" :rows="6"
                    :placeholder="t('本次改了什么、修了什么；发布后随通知下发，用户确认更新时展示')"/>
        </el-form-item>
        <el-form-item :label="t('包文件')" required>
          <el-upload
              ref="uploadRef"
              :auto-upload="false"
              :limit="1"
              accept=".zip"
              :on-change="onFileChange"
              :on-remove="() => (uploadForm.file = null)"
          >
            <el-button type="primary" plain>{{ t('选择 dist 打包的 zip 文件') }}</el-button>
            <template #tip>
              <div class="text-xs" style="color: var(--el-text-color-secondary)">
                {{ t('可直接打包 dist 内容，或仅包含一层 dist 文件夹；根目录（或该层内）需含 index.html，上限 300MB') }}
              </div>
            </template>
          </el-upload>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="uploadVisible = false">{{ t('取消') }}</el-button>
        <el-button type="primary" :loading="uploading" @click="submitUpload">{{ t('上传') }}</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import {t} from '@/locales'
import {crudPermission} from '@/utils/permission'
import {useCrudSearch} from '@/utils/crud'
import {onMounted, reactive, ref} from 'vue'
import {ElMessage, ElMessageBox} from 'element-plus'
import type { UploadFile, UploadInstance } from 'element-plus'
import {
  applyAppVersion, deleteAppVersion, listActiveSubsystems, listAppVersions,
  publishAppVersion, rollbackAppVersion, uploadAppVersion,
  type AppVersionItem, type AppVersionStatus,
} from '@/api'

const permission = crudPermission({
  addBtn: 'system:version:create',
  delBtn: 'system:version:delete',
})

const crudRef = ref()
const data = ref<AppVersionItem[]>([])
const search = reactive<Record<string, unknown>>({})
const page = reactive({currentPage: 1, pageSize: 10, total: 0})

// 端选项：main + 已登记子系统（动态拉取，避免硬编码漏新端）；reactive 引用传入
// tvue dicData，拉取结果 push 进数组即可同步搜索下拉与表格 formatter。
const subOptions = reactive<Array<{ label: string; value: string }>>([
  {label: t('主系统'), value: 'main'},
])
const subLabel = (code: string): string =>
    subOptions.find(item => item.value === code)?.label || code

onMounted(async () => {
  try {
    const result = await listActiveSubsystems()
    for (const item of result.items || []) {
      const value = item.code
      if (value && !subOptions.some(option => option.value === value)) {
        subOptions.push({label: item.name || value, value})
      }
    }
  } catch {
    // 拉取失败保留 main 兜底
  }
})

const statusText = (status: AppVersionStatus): string => {
  if (status === 'PUBLISHED') return t('已发布')
  if (status === 'ROLLED_BACK') return t('已回滚')
  return t('草稿')
}
const statusTag = (status: AppVersionStatus): 'success' | 'warning' | 'info' => {
  if (status === 'PUBLISHED') return 'success'
  if (status === 'ROLLED_BACK') return 'warning'
  return 'info'
}

// 应用过（appliedAt 非空）的可回滚；未应用的发布版可直接应用。
const canApply = (row: AppVersionItem): boolean => row.status === 'PUBLISHED' && !row.appliedAt
const canRollback = (row: AppVersionItem): boolean => row.status === 'PUBLISHED' && Boolean(row.appliedAt)

const formatSize = (size: number): string => {
  if (!size) return '-'
  if (size >= 1024 * 1024) return `${(size / 1024 / 1024).toFixed(1)} MB`
  if (size >= 1024) return `${(size / 1024).toFixed(0)} KB`
  return `${size} B`
}

const option = reactive<Record<string, unknown>>({
  card: true, border: false, stripe: true, index: true, page: true,
  rowKey: 'id', menuWidth: 260, menuAlign: 'right', searchSpan: 6,
  addBtn: false, editBtn: false, delBtn: false,
  viewBtn: false, copyBtn: false, refreshBtn: true, columnBtn: false,
  gridBtn: false, dataToolsBtn: false, queryViewBtn: false, excelBtn: false, importBtn: false,
  labelWidth: 110, span: 24,
  column: [
    {label: t('版本号'), prop: 'version', search: true, searchSpan: 6},
    {label: t('所属系统'), prop: 'subCode', type: 'select', dicData: subOptions, search: true, searchSpan: 6},
    {label: t('状态'), prop: 'status', type: 'select', dicData: [
      {label: t('草稿'), value: 'DRAFT'},
      {label: t('已发布'), value: 'PUBLISHED'},
      {label: t('已回滚'), value: 'ROLLED_BACK'},
    ], search: true, searchSpan: 6, slot: true},
    {label: t('包文件'), prop: 'fileName', addDisplay: false, editDisplay: false},
    {
      label: t('包大小'), prop: 'fileSize', addDisplay: false, editDisplay: false,
      formatter: (row: AppVersionItem) => formatSize(row.fileSize),
    },
    {label: t('更新描述'), prop: 'description', hide: true},
    {label: t('上传人'), prop: 'creatorName', addDisplay: false, editDisplay: false},
    {label: t('上传时间'), prop: 'createdAt', addDisplay: false, editDisplay: false, width: 160},
    {label: t('发布时间'), prop: 'publishedAt', addDisplay: false, editDisplay: false, width: 160},
    {label: t('应用时间'), prop: 'appliedAt', addDisplay: false, editDisplay: false, width: 160},
    {
      label: t('已更新/知晓'), prop: 'updatedCount', addDisplay: false, editDisplay: false, width: 110,
      formatter: (row: AppVersionItem) => `${row.updatedCount || 0} / ${row.ignoredCount || 0}`,
    },
  ],
})

const fetchRows = async (paged: { currentPage: number; pageSize: number },
                         params: Record<string, unknown>, done?: () => void): Promise<void> => {
  page.currentPage = paged.currentPage
  page.pageSize = paged.pageSize
  try {
    const result = await listAppVersions({
      page: page.currentPage, pageSize: page.pageSize,
      version: params?.version, subCode: params?.subCode, status: params?.status,
    })
    data.value = result.items
    page.total = result.total
  } finally {
    done?.()
  }
}

const {onLoad, onSearchChange, onSearchReset} = useCrudSearch(fetchRows, page, search)
const reload = (): Promise<void> => onLoad(page, search)

const showDescription = (row: AppVersionItem): void => {
  ElMessageBox.alert(row.description || t('（无更新描述）'), `${t('版本')} ${row.version} · ${subLabel(row.subCode)}`, {
    confirmButtonText: t('知道了'),
  })
}

const doPublish = async (row: AppVersionItem): Promise<void> => {
  try {
    await ElMessageBox.confirm(
        `${t('发布版本')} ${row.version} ${t('将按启用客户下发更新通知，确认发布？')}`, t('提示'), {type: 'warning'})
    await publishAppVersion(row.id)
    ElMessage.success(t('版本已发布，更新通知已下发'))
    await reload()
  } catch (error) {
    if ((error as Error).message !== 'cancel') ElMessage.error((error as Error).message)
  }
}

const doApply = async (row: AppVersionItem): Promise<void> => {
  try {
    await ElMessageBox.confirm(
        `${t('应用')} ${row.version} ${t('将立即替换该系统的前端包（所有用户下次刷新生效），确认应用？')}`,
        t('提示'), {type: 'warning', confirmButtonText: t('应用更新')})
    await applyAppVersion(row.id)
    ElMessage.success(t('更新已应用，刷新通知已下发'))
    await reload()
  } catch (error) {
    if ((error as Error).message !== 'cancel') ElMessage.error((error as Error).message)
  }
}

const doRollback = async (row: AppVersionItem): Promise<void> => {
  try {
    await ElMessageBox.confirm(
        `${t('回滚将把该系统前端包恢复到上一个备份点，并标记版本')} ${row.version} ${t('为已回滚，确认回滚？')}`,
        t('提示'), {type: 'warning'})
    await rollbackAppVersion(row.id)
    ElMessage.success(t('已回滚，通知已下发'))
    await reload()
  } catch (error) {
    if ((error as Error).message !== 'cancel') ElMessage.error((error as Error).message)
  }
}

const doDelete = async (row: AppVersionItem): Promise<void> => {
  try {
    await ElMessageBox.confirm(`${t('确认删除草稿版本')} ${row.version}？`, t('提示'), {type: 'warning'})
    await deleteAppVersion(row.id)
    ElMessage.success(t('草稿已删除'))
    await reload()
  } catch (error) {
    if ((error as Error).message !== 'cancel') ElMessage.error((error as Error).message)
  }
}

// ---------- 上传弹窗 ----------
const uploadVisible = ref(false)
const uploading = ref(false)
const uploadRef = ref<UploadInstance>()
const uploadForm = reactive({
  subCode: 'main', version: '', description: '', file: null as File | null,
})

const openUpload = (): void => {
  uploadVisible.value = true
}
const resetUpload = (): void => {
  uploadForm.subCode = 'main'
  uploadForm.version = ''
  uploadForm.description = ''
  uploadForm.file = null
  uploadRef.value?.clearFiles()
}
const onFileChange = (file: UploadFile): void => {
  uploadForm.file = file.raw as File
}
const submitUpload = async (): Promise<void> => {
  if (!uploadForm.subCode || !uploadForm.version.trim() || !uploadForm.description.trim()) {
    ElMessage.warning(t('请完整填写所属系统、版本号与更新描述'))
    return
  }
  if (!uploadForm.file) {
    ElMessage.warning(t('请选择要上传的 zip 包'))
    return
  }
  const form = new FormData()
  form.append('subCode', uploadForm.subCode)
  form.append('version', uploadForm.version.trim())
  form.append('description', uploadForm.description.trim())
  form.append('file', uploadForm.file)
  uploading.value = true
  try {
    await uploadAppVersion(form)
    ElMessage.success(t('版本已上传（草稿），发布后才会下发通知'))
    uploadVisible.value = false
    await reload()
  } catch (error) {
    ElMessage.error((error as Error).message)
  } finally {
    uploading.value = false
  }
}
</script>
