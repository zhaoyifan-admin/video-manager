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
        <el-button type="primary" plain :size="size" :loading="refreshing" @click="reload">
          {{ t("刷新") }}
        </el-button>
        <span class="ml-2 text-xs text-[var(--el-text-color-secondary)]">
          {{ t("目录类型选文件夹，页面类型选 .vue 文件；未创建的路径可直接手动填写") }}
        </span>
      </template>
      <template #subCode="{ row }">
        <el-tag size="small" effect="plain" :type="(row as ComponentItem).subCode ? 'success' : 'info'">
          {{ systemName((row as ComponentItem).subCode) }}
        </el-tag>
      </template>
      <template #enabled="{ row }">
        <el-tag :type="(row as ComponentItem).enabled ? 'success' : 'warning'" size="small" effect="plain">
          {{ (row as ComponentItem).enabled ? t('启用') : t('停用') }}
        </el-tag>
      </template>
    </tvue-crud>
  </div>
</template>

<script setup lang="ts">
import { t } from '@/locales'
import { crudPermission } from '@/utils/permission'
import { queryValue, useCrudSearch } from '@/utils/crud'
import { onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { useRegistryStore } from '@/stores/registry'

// 组件标识写操作后失效候选缓存（菜单管理表单/表格解析复用）。
const registryStore = useRegistryStore()
import {
  createComponent, deleteComponent, listComponents, updateComponent,
  type ComponentItem, type SubsystemChoice,
} from '@/api'

const permission = crudPermission({
  addBtn: 'system:component:create',
  editBtn: 'system:component:update',
  delBtn: 'system:component:delete',
})

const data = ref<ComponentItem[]>([])
const page = reactive({ currentPage: 1, pageSize: 20, total: 0 })
const search = reactive<Record<string, unknown>>({})
const subsystemChoices = ref<SubsystemChoice[]>([])
const refreshing = ref(false)

const yesNo = [{ label: t('启用'), value: true }, { label: t('停用'), value: false }]

const columnOf = (prop: string): Record<string, unknown> | undefined =>
  (option.column as Array<Record<string, unknown>>).find((item) => item.prop === prop)

/** view-paths 返回「值即标签」的目录 / 文件列表，直接作为 tvue 字典。 */
const formatViewPathDic = (
  res: { data?: { items?: Array<{ label?: string; value?: string }> } },
): Array<{ label: string; value: string }> =>
  (res?.data?.items || []).flatMap((item) =>
    item.value ? [{ label: item.label || item.value, value: item.value }] : [],
  )

const pathTypes = [
  { label: t('目录'), value: 'DIR' },
  { label: t('页面'), value: 'MENU' },
]

const option = reactive<Record<string, unknown>>({
  card: true, border: false, stripe: true,
  rowKey: 'id', page: true, menuWidth: 220, menuAlign: 'right',
  header: true, searchShow: true, searchSpan: 6,
  searchBtnText: t('搜索'), emptyBtnText: t('重置'),
  addBtn: true, editBtn: true, delBtn: true, refreshBtn: true, columnBtn: true,
  viewBtn: false, copyBtn: false, searchMenuSpan: 24,
  gridBtn: false, dataToolsBtn: false, queryViewBtn: false, excelBtn: false, importBtn: false,
  addBtnText: t('新增'), editBtnText: t('编辑'), delBtnText: t('删除'),
  dialogTop: '8vh', searchLabelWidth: 110, labelWidth: 120, span: 12,
  saveBtnText: t('确定'), updateBtnText: t('确定'), cancelBtnText: t('取消'),
  addTitle: t('新增组件标识'), editTitle: t('编辑组件标识'),
  column: [
    { label: 'ID', prop: 'id', width: 70, addDisplay: false, editDisplay: false, display: false, index: 1 },
    {
      label: t('所属系统'), prop: 'subCode', width: 130, type: 'select', dicData: [],
      // tvue 内置级联：本值变化时清空组件路径，并按子列 dicUrl 重载本系统候选。
      cascader: ['componentPath'],
      search: true, searchSpan: 6, span: 12,
      rules: [{ required: true, message: t('请选择所属系统'), trigger: 'change' }],
    },
    {
      label: t('路径类型'), prop: 'pathType', width: 110, span: 12, type: 'radio',
      dicData: pathTypes, search: true, searchSpan: 6,
      // 与所属系统共用 cascader 子列：切换类型时由 tvue 清空路径并重载对应候选。
      cascader: ['componentPath'],
      rules: [{ required: true, message: t('请选择路径类型'), trigger: 'change' }],
    },
    {
      label: t('组件标识'), prop: 'componentKey', minWidth: 200, span: 12,
      search: true, searchSpan: 6,
      rules: [
        { required: true, message: t('请输入组件标识'), trigger: 'blur' },
        { pattern: /^[A-Za-z0-9_-]{1,64}$/, message: t('只能包含字母、数字、下划线和短横线'), trigger: 'blur' },
      ],
    },
    {
      label: t('组件路径'), prop: 'componentPath', minWidth: 250, span: 12,
      type: 'select',
      // {{subCode}} / {{pathType}} 从表单快照取值，两个 cascader 父列变化时都会重载。
      dicUrl: '/api/system/components/view-paths?subCode={{subCode}}&pathType={{pathType}}',
      dicFormatter: formatViewPathDic,
      filterable: true, allowCreate: true,
      placeholder: t('选择或手动填写组件路径'),
      search: true, searchSpan: 6,
      rules: [{ required: true, message: t('请选择或填写组件路径'), trigger: 'blur' }],
    },
    { label: t('显示名称'), prop: 'label', minWidth: 160, span: 12, index: 2,
      rules: [{ required: true, message: t('请输入显示名称'), trigger: 'blur' }] },
    { label: t('排序'), prop: 'sortNo', width: 90, span: 12, type: 'number' },
    {
      label: t('状态'), prop: 'enabled', width: 90, span: 12, type: 'radio',
      dicData: yesNo,
    },
  ],
})

const systemName = (code: string): string =>
  subsystemChoices.value.find(s => s.code === code)?.name || (code || t('主系统'))

const fetchRows = async (
  current: unknown,
  params: Record<string, unknown>,
  done?: () => void,
): Promise<void> => {
  const pg = (current as { currentPage?: number; pageSize?: number }) || {}
  if (pg.currentPage) page.currentPage = pg.currentPage
  if (pg.pageSize) page.pageSize = pg.pageSize
  const subCode = queryValue(params, 'subCode')
  const keyword = queryValue(params, 'componentKey')
  const componentPath = queryValue(params, 'componentPath')
  refreshing.value = true
  try {
    const res = await listComponents({
      page: page.currentPage,
      pageSize: page.pageSize,
      subCode: subCode || 'all',
      keyword,
      componentPath,
      pathType: queryValue(params, 'pathType'),
    })
    data.value = res.items
    page.total = res.total
    subsystemChoices.value = res.subsystems
    const col = columnOf('subCode')
    if (col) col.dicData = res.subsystems.map(s => ({ label: s.name, value: s.code }))
  } finally {
    refreshing.value = false
    done?.()
  }
}

const { onLoad, onSearchChange, onSearchReset } = useCrudSearch(fetchRows, page, search)
const reload = (): void => { void onLoad(page, search) }

const onSave = async (row: Record<string, unknown>, done: () => void, loading?: () => void): Promise<void> => {
  try {
    await createComponent({
      subCode: row.subCode || '',
      componentKey: String(row.componentKey || '').trim(),
      componentPath: String(row.componentPath || '').trim(),
      pathType: (row.pathType || 'MENU') as 'DIR' | 'MENU',
      label: String(row.label || '').trim(),
      sortNo: Number(row.sortNo) || 0,
      enabled: row.enabled !== false,
    })
    registryStore.invalidatePrefix('component-options')
    ElMessage.success(t('组件标识已创建'))
    done()
    await reload()
  } catch (error) {
    ElMessage.error((error as Error).message)
    loading?.()
  }
}

const onUpdate = async (row: Record<string, unknown>, _i: number, done: () => void, loading?: () => void): Promise<void> => {
  try {
    await updateComponent(Number(row.id), {
      subCode: row.subCode || '',
      componentKey: String(row.componentKey || '').trim(),
      componentPath: String(row.componentPath || '').trim(),
      pathType: (row.pathType || 'MENU') as 'DIR' | 'MENU',
      label: String(row.label || '').trim(),
      sortNo: Number(row.sortNo) || 0,
      enabled: row.enabled !== false,
    })
    registryStore.invalidatePrefix('component-options')
    ElMessage.success(t('组件标识已更新'))
    done()
    await reload()
  } catch (error) {
    ElMessage.error((error as Error).message)
    loading?.()
  }
}

const onDelete = (row: ComponentItem, _i: number, done: () => void): void => {
  ElMessageBox.confirm(t('确认删除该组件标识？已引用它的菜单需先改用其他标识。'), t('提示'),
    { type: 'warning', confirmButtonText: t('确认'), cancelButtonText: t('取消') })
    .then(async () => {
      try {
        await deleteComponent(row.id)
        registryStore.invalidatePrefix('component-options')
        ElMessage.success(t('组件标识已删除'))
        done()
        await reload()
      } catch (error) {
        ElMessage.error((error as Error).message)
      }
    })
    .catch(() => { /* 取消 */ })
}

onMounted(() => { void onLoad(null, search) })
</script>
