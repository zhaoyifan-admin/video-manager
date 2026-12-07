<template>
  <div class="console-page">
    <tvue-crud
      ref="crudRef"
      :option="option"
      :data="data"
      v-model:search="search"
      :permission="permission"
      :before-open="onBeforeOpen"
      @on-load="onLoad"
      @row-save="onSave"
      @row-update="onUpdate"
      @row-del="onDelete"
      @refresh-change="reload"
      @search-change="onSearchChange"
      @search-reset="onSearchReset"
    >
      <template #menu-left="{ size }">
        <el-button v-permission="'system:i18n:import'" type="info" plain :size="size" @click="downloadTemplate">
          <el-icon><Download /></el-icon><span>{{ t('下载导入模板') }}</span>
        </el-button>
        <el-upload
          v-permission="'system:i18n:import'"
          class="inline-flex ms-3"
          accept=".csv"
          :show-file-list="false"
          :before-upload="onBeforeImport"
        >
          <el-button type="primary" plain :size="size" :loading="importing">
            <el-icon><Upload /></el-icon><span>{{ t('批量导入词条') }}</span>
          </el-button>
        </el-upload>
      </template>

      <template #builtIn="{ row }">
        <el-tag :type="(row as LanguageItem).builtIn ? 'info' : 'success'" size="small" effect="plain">
          {{ (row as LanguageItem).builtIn ? t('内置') : t('自定义') }}
        </el-tag>
      </template>

      <template #enabled="{ row }">
        <el-tag :type="(row as LanguageItem).enabled ? 'success' : 'warning'" size="small" effect="plain">
          {{ (row as LanguageItem).enabled ? t('启用') : t('停用') }}
        </el-tag>
      </template>
    </tvue-crud>
  </div>
</template>

<script setup lang="ts">
import { t } from '@/locales'
import { crudPermission } from '../../utils/permission'
import { queryValue, useCrudSearch } from '@/utils/crud'
import { reactive, ref } from 'vue'
import { ElMessage, ElMessageBox, type UploadRawFile } from 'element-plus'
import {
  createLanguage,
  deleteLanguage,
  importLanguages,
  languageTemplateUrl,
  listLanguages,
  updateLanguage,
  type LanguageItem,
  type LanguagePayload,
} from '../../api'
import { useLocaleStore } from '../../stores/locale'

type FormRow = Record<string, unknown>

const locale = useLocaleStore()
const data = ref<LanguageItem[]>([])
const search = reactive<Record<string, unknown>>({})
const importing = ref(false)
const crudRef = ref<{ tableForm?: FormRow }>()

const permission = crudPermission({
  addBtn: 'system:i18n:create',
  editBtn: 'system:i18n:update',
  delBtn: 'system:i18n:delete',
})

const option = reactive<Record<string, unknown>>({
  card: true, border: false, stripe: true,
  page: false, index: true, rowKey: 'id',
  menuWidth: 180, menuAlign: 'right',
  addBtn: true, editBtn: true, delBtn: true,
  refreshBtn: true, columnBtn: true,
  viewBtn: false, copyBtn: false,
  gridBtn: false, dataToolsBtn: false, queryViewBtn: false, excelBtn: false, importBtn: false,
  header: true, tip: false, searchSpan: 6,
  addBtnText: t('新增语言'), editBtnText: t('编辑'), delBtnText: t('删除'),
  addTitle: t('新增语言'), editTitle: t('编辑语言'),
  saveBtnText: t('确定'), updateBtnText: t('确定'), cancelBtnText: t('取消'),
  labelWidth: 110, span: 12, dialogTop: '8vh',
  column: [
    { label: t('语言编码'), prop: 'code', width: 130, editDisplay: false, rules: [{ required: true, message: t('请输入语言编码'), trigger: 'blur' }] },
    { label: t('语言名称'), prop: 'name', minWidth: 160, search: true, rules: [{ required: true, message: t('请输入语言名称'), trigger: 'blur' }] },
    { label: t('短标识'), prop: 'short', width: 100, rules: [{ required: true, message: t('请输入短标识'), trigger: 'blur' }] },
    { label: t('类型'), prop: 'builtIn', width: 100, addDisplay: false, editDisplay: false },
    { label: t('排序'), prop: 'sortNo', width: 90, type: 'number', hide: true },
    { label: t('词条数'), prop: 'translationCount', width: 100, addDisplay: false, editDisplay: false },
    { label: t('状态'), prop: 'enabled', width: 100, type: 'switch', value: true },
  ],
})

const columns = option.column as Array<Record<string, unknown>>
const columnOf = (prop: string): Record<string, unknown> | undefined => columns.find((item) => item.prop === prop)

const fetchRows = async (_paged: unknown, params: Record<string, unknown>, done?: () => void): Promise<void> => {
  try {
    const result = await listLanguages()
    const kw = (queryValue(params, 'keyword', 'name', 'code') || '').toLowerCase()
    data.value = kw
      ? result.items.filter((item) => item.name.toLowerCase().includes(kw) || item.code.toLowerCase().includes(kw))
      : result.items
  } finally {
    done?.()
  }
}

const reload = (): void => { void onLoad(null, {}) }
const { onLoad, onSearchChange, onSearchReset } = useCrudSearch(fetchRows, undefined, search)

const onBeforeOpen = (callback: () => void, boxType: string): void => {
  const form = crudRef.value?.tableForm || {}
  const enabledColumn = columnOf('enabled')
  if (boxType === 'edit') {
    // 内置语言可改显示名与短标识，但编码和启用状态不可变
    form.enabled = form.builtIn ? true : form.enabled
    if (enabledColumn) enabledColumn.disabled = Boolean(form.builtIn)
    option.editTitle = `${t('编辑语言')}${form.code ? ` · ${String(form.code)}` : ''}`
  } else {
    Object.assign(form, { code: '', name: '', short: '', sortNo: 100, enabled: true, builtIn: false })
    if (enabledColumn) enabledColumn.disabled = false
    option.addTitle = t('新增语言')
  }
  callback()
}

const payloadOf = (row: FormRow): LanguagePayload => ({
  code: String(row.code || '').trim(),
  name: String(row.name || '').trim(),
  short: String(row.short || '').trim(),
  sortNo: Number(row.sortNo) || 0,
  enabled: Boolean(row.enabled),
})

const refreshLanguageOptions = (): void => {
  void locale.loadLanguages(true).catch(() => {})
}

const onSave = async (row: FormRow, done: () => void, loading?: () => void): Promise<void> => {
  try {
    await createLanguage(payloadOf(row))
    ElMessage.success(t('语言已新增'))
    done()
    refreshLanguageOptions()
    await onLoad(null, {})
  } catch (error) {
    ElMessage.error((error as Error).message)
    loading?.()
  }
}

const onUpdate = async (
  row: FormRow & { id: number },
  _index: number,
  done: () => void,
  loading?: () => void,
): Promise<void> => {
  try {
    const { id, ...payload } = row
    await updateLanguage(id, payloadOf(payload))
    ElMessage.success(t('语言已更新'))
    done?.()
    refreshLanguageOptions()
    await onLoad(null, {})
  } catch (error) {
    ElMessage.error((error as Error).message)
    loading?.()
  }
}

const onDelete = async (row: LanguageItem, index: number, done: () => void): Promise<void> => {
  if (row.builtIn) {
    ElMessage.warning(t('中文与英文为内置语言，不可删除'))
    done()
    return
  }
  try {
    await ElMessageBox.confirm(
      t('删除后会同时清除该语言的所有译文，确认继续？'), t('提示'),
      { type: 'warning', confirmButtonText: t('确认'), cancelButtonText: t('取消') },
    )
    await deleteLanguage(row.id)
    ElMessage.success(t('语言已删除'))
    done()
    refreshLanguageOptions()
    await onLoad(null, {})
  } catch (error) {
    if ((error as Error).message !== 'cancel') ElMessage.error((error as Error).message)
  }
}

const downloadTemplate = (): void => {
  window.location.href = languageTemplateUrl()
}

const onBeforeImport = async (rawFile: UploadRawFile): Promise<boolean> => {
  importing.value = true
  try {
    const result = await importLanguages(rawFile as File)
    if (result.failed?.length) {
      const detail = result.failed.slice(0, 8)
        .map((item) => `${t('第 {row} 行', { row: item.row })}：${item.reason}`)
        .join('\n')
      await ElMessageBox.alert(
        `${t('成功导入 {count} 条词条', { count: result.success })}\n\n${detail}`,
        t('部分词条未导入'),
        { type: 'warning' },
      )
    } else {
      ElMessage.success(t('成功导入 {count} 条词条', { count: result.success }))
    }
    await onLoad(null, {})
  } catch (error) {
    if ((error as Error).message !== 'cancel') ElMessage.error((error as Error).message)
  } finally {
    importing.value = false
  }
  return false
}
</script>
<style scoped>
:deep(.tvue-crud__left) {
  display: flex;
  align-items: baseline;
}
</style>