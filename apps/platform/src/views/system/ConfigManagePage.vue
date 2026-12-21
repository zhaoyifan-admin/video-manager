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
        @row-save="onSave"
        @row-update="onUpdate"
        @row-del="onDelete"
    >
      <template #menu-left="{ size }">
        <el-button v-if="can('system:config:refresh')" :size="size" :loading="refreshing" @click="doRefreshCache">
          刷新参数缓存
        </el-button>
      </template>
      <template #cache="{ row }">
        <el-tag :type="row.cache ? 'success' : 'danger'" size="small">
          {{ row.cache ? t('是') : t('否') }}
        </el-tag>
      </template>
      <template #builtIn="{ row }">
        <el-tag :type="row.builtIn ? 'success' : 'danger'" size="small">
          {{ row.builtIn ? t('是') : t('否') }}
        </el-tag>
      </template>
    </tvue-crud>
  </div>
</template>

<script setup lang="ts">
import {t} from '@/locales'
import {can, crudPermission} from '@/utils/permission'
import {queryValue, useCrudSearch} from '@/utils/crud'
import {reactive, ref} from 'vue'
import {ElMessage, ElMessageBox} from 'element-plus'
import {
  createConfig, deleteConfig, listConfigs, refreshConfigCache, updateConfig,
  type ConfigItem,
} from '@/api'

const permission = crudPermission({
  addBtn: 'system:config:create',
  editBtn: 'system:config:update',
  delBtn: 'system:config:delete',
})

const data = ref<ConfigItem[]>([])
const search = reactive<Record<string, unknown>>({})
const page = reactive({currentPage: 1, pageSize: 10, total: 0})
const refreshing = ref(false)
const valueTypes = [
  {label: t("字符串"), value: 'string'},
  {label: t("数字"), value: 'number'},
  {label: t("布尔"), value: 'bool'},
  {label: 'JSON', value: 'json'},
]

const option = reactive<Record<string, unknown>>({
  card: true, border: false, stripe: true, menuWidth: 150, index: true, searchSpan: 6,
  addBtn: true, editBtn: true, delBtn: true,
  column: [
    {label: t("参数键"), prop: 'key', search: true, width: 190},
    {label: t("参数值"), prop: 'value'},
    {label: t("分组"), prop: 'group', search: true, value: 'system'},
    {
      label: t("值类型"), prop: 'valueType', type: 'select', dicData: valueTypes,
      props: {label: 'label', value: 'value'}, value: 'string',
    },
    {label: t("参与缓存"), prop: 'cache', type: 'switch', value: true},
    {label: t("内核参数"), prop: 'builtIn', addDisplay: false, editDisplay: false, width: 90},
    {label: t("备注"), prop: 'remark', type: 'textarea', span: 24},
  ],
})

const fetchRows = async (paged: {
  currentPage: number;
  pageSize: number
}, params: Record<string, unknown>, done?: () => void): Promise<void> => {
  if (paged) {
    page.currentPage = paged.currentPage;
    page.pageSize = paged.pageSize
  }
  try {
    const result = await listConfigs({
      page: page.currentPage, pageSize: page.pageSize,
      keyword: queryValue(params, 'keyword', 'key'), group: params?.group,
    })
    data.value = result.items
    page.total = result.total
  } finally {
    done?.()
  }
}

const {onLoad, onSearchChange, onSearchReset} = useCrudSearch(fetchRows, page, search)

const onSave = async (form: Record<string, unknown>, done: () => void, loading?: () => void): Promise<void> => {
  try {
    await createConfig(form)
    ElMessage.success(t("参数已创建"))
    done()
    await onLoad(page, search)
  } catch (error) {
    ElMessage.error((error as Error).message)
    loading?.()
  }
}

const onUpdate = async (
    form: Record<string, unknown> & { id: number },
    _index: number,
    done: () => void,
    loading?: () => void,
): Promise<void> => {
  try {
    const {id, ...payload} = form
    await updateConfig(id, payload)
    ElMessage.success(t("参数已更新并刷新缓存"))
    done?.()
    await onLoad(page, search)
  } catch (error) {
    ElMessage.error((error as Error).message)
    loading?.()
  }
}

const onDelete = async (row: ConfigItem, index: number, done: () => void): Promise<void> => {
  try {
    await ElMessageBox.confirm(`${t('确认删除参数「')}${row.key}」？`, t("提示"), {type: 'warning'})
    await deleteConfig(row.id)
    ElMessage.success(t("参数已删除并刷新缓存"))
    done?.()
    await onLoad(page, search)
  } catch (error) {
    if ((error as Error).message !== 'cancel') ElMessage.error((error as Error).message)
  }
}

const doRefreshCache = async (): Promise<void> => {
  refreshing.value = true
  try {
    await refreshConfigCache()
    ElMessage.success(t("参数缓存已刷新"))
  } catch (error) {
    ElMessage.error((error as Error).message)
  } finally {
    refreshing.value = false
  }
}
</script>
