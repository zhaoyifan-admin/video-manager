<template>
  <div class="console-page">
  <!-- 按系统分栏管理：主系统 + 当前客户已订阅子系统；切换后菜单树与组件候选同步切片 -->
  <el-tabs v-model="activeSubCode" class="menu-subsystem-tabs" @tab-change="onSubsystemChange">
    <el-tab-pane v-for="sys in systemTabs" :key="sys.code" :label="sys.name" :name="sys.code" />
  </el-tabs>
  <tvue-crud
    ref="crudRef"
    :option="option"
    :data="data"
    :permission="permission"
    v-model:search="search"
    :before-open="onBeforeOpen"
    :before-close="onBeforeClose"
    @on-load="onLoad"
    @search-change="onSearchChange"
    @search-reset="onSearchReset"
    @selection-change="onSelectionChange"
    @refresh-change="reload"
    @row-del="onRowDel"
    @row-save="onRowSave"
    @row-update="onRowUpdate"
    @change="onFormChange"
  >
    <!-- crud 没有内置“批量删除”，用官方插槽追加，保持同一按钮组 -->
    <template #menu-left="{ size }">
      <el-button v-permission="'system:menu:delete'" type="danger" plain :size="size"
                 :disabled="!selectedRows.length" :loading="deleting" @click="doBatchDelete">
        <el-icon><Delete /></el-icon><span>{{ t("批量删除") }}</span>
      </el-button>
      <span class="menu-home-tip">{{ t('每个系统只能有一个主页，设置后原主页自动取消') }}</span>
    </template>

    <!-- 图标列：Element Plus / FontAwesome / iconfont / SVG 统一预览 -->
    <template #icon="{ row }">
      <AppIcon v-if="resolveIcon((row as MenuItem).icon).kind !== 'none'" :name="(row as MenuItem).icon" :size="16" />
      <span v-else style="color: var(--el-text-color-placeholder)">—</span>
    </template>

    <!-- 类型 / 状态 / 显示 用标签呈现 -->
    <template #type="{ row }">
      <el-tag :type="typeTag[(row as MenuItem).type]" size="small" effect="plain">
        {{ typeText[(row as MenuItem).type] }}
      </el-tag>
    </template>
    <template #enabled="{ row }">
      <el-tag :type="(row as MenuItem).enabled ? 'success' : 'warning'" size="small" effect="plain">
        {{ (row as MenuItem).enabled ? t('启用') : t('停用') }}
      </el-tag>
    </template>
    <template #visible="{ row }">
      <el-tag :type="(row as MenuItem).visible ? 'info' : 'danger'" size="small" effect="plain">
        {{ (row as MenuItem).visible ? t('显示') : t('隐藏') }}
      </el-tag>
    </template>
    <template #isHome="{ row }">
      <el-tag v-if="(row as MenuItem).isHome" type="success" size="small" effect="dark">
        {{ t('主页') }}
      </el-tag>
      <span v-else style="color: var(--el-text-color-placeholder)">—</span>
    </template>

    <!-- crud 没有内置“新增子级”，用官方插槽追加在原生编辑/删除之前 -->
    <template #menu-before="{ row, size }">
      <el-button v-if="(row as MenuItem).type === 'DIR'" v-permission="'system:menu:create'"
                 type="text" plain :size="size" @click="openAddChild(row as MenuItem)">
        <el-icon><Plus /></el-icon> <span>{{ t("新增子级") }}</span>
      </el-button>
    </template>

    <!-- 复用 crud 自带弹窗的字段插槽：父级只读 -->
    <template #parentId-form>
      <el-tag type="primary" effect="plain">{{ parentPathText }}</el-tag>
    </template>

    <!-- 国际化词条：中文源文案在上面的「菜单名称」录入，译文列由「国际化管理」的语言注册表驱动 -->
    <template #i18n-form="{ value, size }">
      <div class="w-full flex flex-col gap-2">
        <div v-for="lang in locale.translateOptions" :key="lang.code" class="flex items-center gap-3">
          <el-tag type="primary" :size="size" class="w-20 shrink-0 truncate text-xs text-[var(--el-text-color-secondary)]">{{ lang.label }}</el-tag>
          <el-input class="flex-1" :model-value="String(value?.[lang.code] || '')"
                    :placeholder="t('选填，留空则显示中文')"
                    @update:model-value="setI18nField(value, lang.code, $event)" />
        </div>
        <div v-if="!locale.translateOptions.length" class="text-xs text-[var(--el-text-color-placeholder)]">
          {{ t('请先在「国际化管理」中启用一种非中文语言') }}
        </div>
      </div>
    </template>

    <!-- 菜单弹窗底部的按钮动态列表，增删按钮不建菜单树节点 -->
    <template #buttons-form="{ value }">
      <div class="button-editor">
        <el-button v-if="!value || !value.length" class="button-add-empty" @click="addButton(-1)">
          <el-icon><Plus /></el-icon><span>{{ t("新增") }}</span>
        </el-button>
        <div v-for="(item, index) in (value || [])" :key="index" class="button-row">
          <el-input v-model="item.code" :placeholder="t('请输入按钮编码')" />
          <el-input v-model="item.desc" :placeholder="t('请输入按钮描述（中文）')" />
          <div class="flex flex-1 flex-wrap items-center gap-2">
            <div v-for="lang in locale.translateOptions" :key="lang.code"
                 class="flex min-w-[190px] flex-1 items-center gap-2">
              <el-tag class="w-16 shrink-0 truncate text-xs text-[var(--el-text-color-secondary)]">{{ lang.label }}</el-tag>
              <el-input class="flex-1" :model-value="String(item.i18n?.[lang.code] || '')"
                        :placeholder="t('{lang} 描述（选填）', { lang: lang.label })"
                        @update:model-value="setButtonI18n(item, lang.code, $event)" />
            </div>
          </div>
          <el-button size="small" @click="addButton(index)"><el-icon><Plus /></el-icon></el-button>
          <el-button size="small" @click="removeButton(index)"><el-icon><Minus /></el-icon></el-button>
        </div>
      </div>
    </template>
  </tvue-crud>
  </div>
</template>

<script setup lang="ts">
import { t } from '@/locales'
import { crudPermission } from '../../utils/permission'
import { useCrudSearch } from '@/utils/crud'
import { computed, nextTick, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  createMenu, deleteMenu, listActiveSubsystems, listMenus, updateMenu,
  type MenuButton, type MenuItem,
} from '../../api'
import AppIcon from '../../components/AppIcon.vue'
import { useLocaleStore } from '../../stores/locale'
import { iconList, normalizeIcon, resolveIcon } from '../../utils/icons'

type MenuType = MenuItem['type']
type OperateType = 'add' | 'addChild' | 'edit'

type FormColumn = {
  prop: string
  label: string
  hide?: boolean
  display?: boolean
  disabled?: boolean
  rules?: Array<Record<string, unknown>>
  dicData?: Array<{ label: string; value: unknown }>
  [key: string]: unknown
}

const typeText: Record<MenuType, string> = { DIR: t("目录"), MENU: t("菜单"), BUTTON: t("按钮") }
const typeTag: Record<MenuType, 'info' | 'primary' | 'warning'> = {
  DIR: 'info', MENU: 'primary', BUTTON: 'warning',
}
const yesNo = [{ label: '是', value: true }, { label: '否', value: false }]

const locale = useLocaleStore()
const data = ref<MenuItem[]>([])
const crudRef = ref<{
  tableForm?: Record<string, unknown>
  rowAdd?: () => void
  clearSelection?: () => void
}>()
const componentWhitelist = ref<string[]>([])
// 按系统分组的组件标识候选；菜单表单的 componentKey 下拉由「归属系统」联动过滤。
const componentOptionsBySub = ref<Record<string, Array<{ label: string; value: string }>>>({})
const subsystemOptions = ref<Array<{ label: string; value: string }>>([])
// 菜单管理按系统分栏：主系统固定第一栏，其余为当前客户已订阅且启用的子系统。
const activeSubCode = ref('main')
const systemTabs = ref<Array<{ code: string; name: string }>>([{ code: 'main', name: t('主系统') }])
const pathMap = new Map<number, string>()
const loading = ref(false)
const search = reactive<Record<string, unknown>>({})
const selectedRows = ref<MenuItem[]>([])
const deleting = ref(false)

// crud 原生按钮（新增/编辑/删除）的权限交给组件内置的 v-permission 指令校验
const permission = crudPermission({
  addBtn: 'system:menu:create',
  editBtn: 'system:menu:update',
  delBtn: 'system:menu:delete',
})

const option = reactive<Record<string, unknown>>({
  card: true, border: false, stripe: true,
  selection: true, selectionWidth: 46, selectionFixed: 'left',
  rowKey: 'id', tree: true, treeProps: { children: 'children' }, defaultExpandAll: false,
  page: false, menuWidth: 300, menuAlign: 'right',
  header: true, tip: false, height: 'auto', index: true,
  // 原生搜索表单：由 column 上的 search:true 自动生成，搜索/清空按钮用组件默认
  searchShow: true, searchSpan: 6, searchBtnText: t("搜索"), emptyBtnText: t("重置"),
  // 启用 crud 原生按钮：顶部新增/刷新/列设置，行内编辑/删除
  addBtn: true, editBtn: true, delBtn: true,
  refreshBtn: true, columnBtn: true,
  viewBtn: false, copyBtn: false,
  gridBtn: false, dataToolsBtn: false, queryViewBtn: false, excelBtn: false, importBtn: false,
  addBtnText: t("新增"), editBtnText: t("编辑"), delBtnText: t("删除"),
  dialogTop: '6vh', searchLabelWidth: 140, labelWidth: 140, span: 12,
  saveBtnText: t("确定"), updateBtnText: t("确定"), cancelBtnText: t("取消"),
  addTitle: t("新增菜单"), editTitle: t("编辑菜单"),
  column: [
    // { label: 'ID', prop: 'id', width: 70, addDisplay: false, editDisplay: false, viewDisplay: false, display: false },
    {
      label: t("菜单类型"), prop: 'type', width: 100, type: 'radio', span: 12,
      dicData: [
        { label: t("目录"), value: 'DIR' }, { label: t("菜单"), value: 'MENU' },
      ],
      rules: [{ required: true, message: t("请选择菜单类型"), trigger: 'change' }],
    },
    {
      label: t("菜单名称 / 编码"), prop: 'title', minWidth: 210, span: 12,
      search: true, searchSpan: 6,
      rules: [{ required: true, message: t("请输入菜单名称"), trigger: 'blur' }],
    },
    { label: t("菜单编码"), prop: 'code', minWidth: 150, span: 12,
      rules: [{ required: true, message: t("请输入菜单编码"), trigger: 'blur' }] },
    {
      label: t("图标"), prop: 'icon', width: 100, span: 12,
      // tvue 原生图标选择器：支持 el-icon-xxx / fa-solid fa-house / iconfont icon-home / #icon-home
      type: 'icon', iconList, clearable: true, placeholder: t("请选择图标"),
    },
    { label: t("路由路径"), prop: 'path', minWidth: 180, span: 12,
      rules: [{ required: true, message: t("请输入路由路径"), trigger: 'blur' }]},
    {
      label: t("归属系统"), prop: 'subCode', width: 120, span: 12, type: 'select', dicData: [],
      clearable: false,
    },
    { label: t("组件标识"), prop: 'componentKey', width: 180, span: 12, type: 'select', dicData: [] },
    { label: t("权限码"), prop: 'permission', minWidth: 180, span: 12 },
    {
      label: t("状态"), prop: 'enabled', width: 90, span: 12, type: 'radio',
      dicData: [{ label: t("启用"), value: true }, { label: t("停用"), value: false }],
    },
    { label: t("显示"), prop: 'visible', width: 90, span: 12, type: 'radio', dicData: yesNo },
    {
      label: t("设为主页"), prop: 'isHome', width: 90, span: 12, type: 'radio', dicData: yesNo,
      // 每个系统唯一，设置后同系统其他菜单的标记由后端在同事务中清除。
    },
    { label: t("父级菜单"), prop: 'parentId', width: 100, span: 24, disabled: true },
    { label: t("排序"), prop: 'sortNo', width: 70, span: 12, type: 'number' },
    { label: t("缓存页面"), prop: 'cache', hide: true, span: 12, type: 'radio', dicData: yesNo },
    { label: t("国际化词条"), prop: 'i18n', hide: true, span: 24, display: false },
    { label: t("按钮"), prop: 'buttons', hide: true, span: 24, display: false },
  ],
})

const columns = option.column as FormColumn[]
const columnOf = (prop: string): FormColumn | undefined => columns.find(c => c.prop === prop)

const operateType = ref<OperateType>('add')
const editingData = ref<MenuItem | null>(null)
const parentPathText = ref(t("顶级（无父级）"))

const allowedTypes = computed<MenuType[]>(() => {
  if (operateType.value === 'edit') return editingData.value ? [editingData.value.type] : []
  if (operateType.value === 'addChild') {
    const parentType = editingData.value?.type
    return parentType === 'DIR' ? ['DIR', 'MENU'] : []
  }
  return ['DIR', 'MENU']
})

/** 只改表单字段的 display/rules，不影响表格列（表格列用 hide） */
const applyFormConfig = (type: MenuType, subCode = activeSubCode.value): void => {
  const setDisplay = (prop: string, display: boolean): void => {
    const col = columnOf(prop)
    if (col) col.display = display
  }
  setDisplay('path', type !== 'BUTTON')
  // 归属系统由当前 tab 决定，表单内只读展示，避免跨系统误挂。
  setDisplay('subCode', false)
  setDisplay('componentKey', type === 'MENU')
  setDisplay('icon', type !== 'BUTTON')
  setDisplay('visible', type !== 'BUTTON')
  setDisplay('isHome', type !== 'BUTTON')
  setDisplay('cache', type === 'MENU')
  // 目录/菜单都需要维护名称译文，必须 display:true，否则 tvue-crud 不渲染字段插槽
  setDisplay('i18n', true)
  setDisplay('buttons', type === 'MENU')

  const component = columnOf('componentKey')
  if (component) {
    // 严格隔离：只显示当前归属系统下已登记的组件标识。
    component.dicData = componentOptionsBySub.value[subCode] || []
    component.rules = type === 'MENU'
      ? [{ required: true, message: t("请选择页面组件"), trigger: 'change' }] : []
  }
  const typeColumn = columnOf('type')
  if (typeColumn) {
    typeColumn.dicData = allowedTypes.value.map(t => ({ label: typeText[t], value: t }))
    typeColumn.disabled = operateType.value === 'edit'
  }
}

const resetFormDefaults = (): void => {
  Object.assign(crudRef.value?.tableForm || {}, {
    parentId: 0, type: 'DIR', code: '', title: '', path: '', subCode: activeSubCode.value, componentKey: '',
    icon: '', permission: '', sortNo: 0, visible: true, cache: false, enabled: true, isHome: false,
    i18n: {}, buttons: [],
  })
}

const onBeforeOpen = (callback: () => void, boxType: string): void => {
  const form = crudRef.value?.tableForm || {}
  if (boxType === 'edit') {
    operateType.value = 'edit'
    editingData.value = { ...form } as unknown as MenuItem
    parentPathText.value = form.parentId ? (pathMap.get(Number(form.parentId)) || t("未知父级")) : t("顶级（无父级）")
    option.editTitle = t("编辑菜单")
  } else {
    // 原生“新增”按钮：operateType 已在 beforeClose 复位为 add
    if (operateType.value !== 'addChild') resetFormDefaults()
    option.addTitle = operateType.value === 'addChild' ? '新增子菜单' : t("新增菜单")
  }
  if (!Array.isArray(form.buttons)) form.buttons = []
  form.buttons = (form.buttons as MenuButton[]).map(b => ({ ...b, i18n: { ...(b.i18n || {}) } }))
  form.i18n = { ...((form.i18n as Record<string, string>) || {}) }
  // 存量菜单的 gear/user 等短名映射到 Element Plus；FA / iconfont 显式值补齐为可渲染 class
  form.icon = normalizeIcon(form.icon) || form.icon
  // 归属系统强制取当前 tab，防止编辑历史跨系统数据时把菜单挂到别的系统。
  form.subCode = activeSubCode.value
  applyFormConfig((form.type as MenuType) || 'DIR', activeSubCode.value)
  callback()
}

const onBeforeClose = (callback: () => void): void => {
  option.addTitle = t("新增菜单")
  option.editTitle = t("编辑菜单")
  operateType.value = 'add'
  editingData.value = null
  callback()
}

const onFormChange = (form: Record<string, unknown>): void => {
  const type = form?.type as MenuType | undefined
  if (!type || !['DIR', 'MENU'].includes(type)) return
  const subCode = activeSubCode.value
  // 组件标识严格按当前系统隔离；切换 tab 后残留的旧标识必须清空。
  const choices = componentOptionsBySub.value[subCode] || []
  if (form && form.componentKey && !choices.some(c => c.value === form.componentKey)) {
    form.componentKey = ''
  }
  applyFormConfig(type, subCode)
}

const onLoad = async (_paged: unknown, params: Record<string, unknown>, done?: () => void): Promise<void> => {
  loading.value = true
  try {
    const res = await listMenus(activeSubCode.value)
    componentWhitelist.value = res.componentWhitelist || []
    componentOptionsBySub.value = Object.fromEntries(
      Object.entries(res.componentOptions || {}).map(([sub, opts]) => [
        sub, opts.map(o => ({ label: o.label, value: o.value })),
      ]),
    )
    subsystemOptions.value = (res.subsystems || []).map(s => ({ label: s.name, value: s.code }))
    const subCol = columnOf('subCode')
    if (subCol) subCol.dicData = subsystemOptions.value
    // 归属系统列在表格里仍可读：显示当前 tab 名称。
    if (subCol) subCol.formatter = (_row: unknown, _col: unknown, value: unknown) =>
      subsystemOptions.value.find(s => s.value === value)?.label || String(value || '')
    pathMap.clear()
    const walk = (nodes: MenuItem[], prefix: string): void => {
      nodes.forEach(n => {
        const full = prefix ? `${prefix} / ${n.title}` : n.title
        pathMap.set(n.id, full)
        walk(n.children || [], full)
      })
    }
    walk(res.items, '')
    // 原生搜索表单字段为 title；与菜单编码、按钮编码/描述一并做前端匹配
    const kw = String(params?.title ?? params?.code ?? '').trim()
    data.value = kw ? filterTree(res.items, kw) : res.items
    selectedRows.value = []
    void nextTick(() => crudRef.value?.clearSelection?.())
  } finally {
    loading.value = false
    done?.()
  }
}

const filterTree = (nodes: MenuItem[], kw: string): MenuItem[] => {
  const result: MenuItem[] = []
  nodes.forEach(n => {
    const children = filterTree(n.children || [], kw)
    const hitButton = (n.buttons || []).some(b => b.code.includes(kw) || b.desc.includes(kw))
    if (n.title.includes(kw) || n.code.includes(kw) || hitButton || children.length) {
      result.push({ ...n, children })
    }
  })
  return result
}

const { onSearchChange, onSearchReset } = useCrudSearch(onLoad)
const onSelectionChange = (rows: MenuItem[]): void => { selectedRows.value = rows || [] }
const reload = (): void => { void onLoad(null, search) }

/** 切换系统 tab：重置表单到当前系统并重新拉取菜单树。 */
const onSubsystemChange = (): void => {
  selectedRows.value = []
  resetFormDefaults()
  applyFormConfig('DIR', activeSubCode.value)
  reload()
}

/** tab 数据源：主系统 + 当前客户已订阅且启用的子系统。 */
const loadSystemTabs = async (): Promise<void> => {
  try {
    const res = await listActiveSubsystems()
    systemTabs.value = [
      { code: 'main', name: t('主系统') },
      ...(res.items || [])
        .filter(sys => sys.enabled && sys.subscribed)
        .map(sys => ({ code: sys.code, name: sys.name })),
    ]
    if (!systemTabs.value.some(tab => tab.code === activeSubCode.value)) {
      activeSubCode.value = 'main'
    }
  } catch {
    // 拉取失败时保留仅主系统 tab，不阻塞菜单管理。
  }
}

/** 弹窗内的词条输入：直接写回 crud 的 tableForm，随保存一起提交 */
const setI18nField = (target: Record<string, unknown> | undefined, lang: string, text: unknown): void => {
  if (!target) return
  target[lang] = String(text ?? '')
}

const setButtonI18n = (item: MenuButton, lang: string, text: unknown): void => {
  if (!item.i18n) item.i18n = {}
  item.i18n[lang] = String(text ?? '')
}

const addButton = (rawIndex: number | string): void => {
  const form = crudRef.value?.tableForm
  if (!form) return
  if (!Array.isArray(form.buttons)) form.buttons = []
  const index = Number(rawIndex)
  ;(form.buttons as MenuButton[]).splice(index + 1, 0, { id: 0, code: '', desc: '', i18n: {} })
}

const removeButton = (rawIndex: number | string): void => {
  const form = crudRef.value?.tableForm
  if (!form || !Array.isArray(form.buttons)) return
  ;(form.buttons as MenuButton[]).splice(Number(rawIndex), 1)
}

/** 行内“新增子级”：组件无原生按钮，注入父级上下文后再走 crud 的 rowAdd 流程 */
const openAddChild = (row: MenuItem): void => {
  operateType.value = 'addChild'
  editingData.value = { ...row }
  parentPathText.value = pathMap.get(row.id) || row.title
  Object.assign(crudRef.value?.tableForm || {}, {
    id: undefined, parentId: row.id, type: 'MENU',
    code: '', title: '', path: '', subCode: activeSubCode.value, componentKey: '',
    icon: '', permission: '',
    sortNo: 0, visible: true, cache: false, enabled: true, isHome: false, i18n: {}, buttons: [],
  })
  crudRef.value?.rowAdd?.()
}

const buildPayload = (row: Record<string, unknown>): Record<string, unknown> => ({
  code: String(row.code || '').trim(),
  title: String(row.title || '').trim(),
  i18n: (row.i18n as Record<string, string>) || {},
  type: row.type,
  parentId: Number(row.parentId) || 0,
  path: String(row.path || '').trim(),
  subCode: activeSubCode.value,
  componentKey: row.type === 'MENU' ? String(row.componentKey || '') : '',
  icon: normalizeIcon(row.icon),
  permission: String(row.permission || '').trim(),
  sortNo: Number(row.sortNo) || 0,
  visible: Boolean(row.visible),
  cache: Boolean(row.cache),
  enabled: Boolean(row.enabled),
  isHome: Boolean(row.isHome),
  redirectPath: '', linkUrl: '',
  buttons: row.type === 'MENU'
    ? ((row.buttons as MenuButton[]) || []).map(b => ({
      id: Number(b.id) || 0, code: String(b.code || '').trim(), desc: String(b.desc || '').trim(),
      i18n: b.i18n || {},
    }))
    : [],
})

const onRowSave = async (row: Record<string, unknown>, done: () => void, loading?: () => void): Promise<void> => {
  try {
    await createMenu(buildPayload(row))
    ElMessage.success(t("菜单已创建"))
    done()
    await onLoad(null, search)
  } catch (error) {
    ElMessage.error((error as Error).message)
    loading?.()
  }
}

const onRowUpdate = async (row: Record<string, unknown>, _index: number, done: () => void, loading?: () => void): Promise<void> => {
  try {
    await updateMenu(Number(row.id), buildPayload(row))
    ElMessage.success(t("菜单已更新"))
    done?.()
    await onLoad(null, search)
  } catch (error) {
    ElMessage.error((error as Error).message)
    loading?.()
  }
}

/** 原生删除按钮：crud 只负责 emit，确认与接口调用在这里完成 */
const onRowDel = (row: MenuItem, _index: number, done: () => void): void => {
  ElMessageBox.confirm(t("确认删除该菜单？其下按钮会一并删除"), t("提示"),
    { type: 'warning', confirmButtonText: t("确认"), cancelButtonText: t("取消") })
    .then(async () => {
      try {
        await deleteMenu(row.id)
        ElMessage.success(t("菜单已删除"))
        done()
        await onLoad(null, search)
      } catch (error) {
        ElMessage.error((error as Error).message)
      }
    })
    .catch(() => { /* 取消删除不做处理 */ })
}

const doBatchDelete = async (): Promise<void> => {
  const rows = [...selectedRows.value]
  if (!rows.length) return
  try {
    await ElMessageBox.confirm(t('确认删除选中的 {count} 项菜单？存在子菜单的项会被跳过。', { count: rows.length }), t("提示"),
      { type: 'warning', confirmButtonText: t("确认"), cancelButtonText: t("取消") })
  } catch { return }
  const depthOf = (row: MenuItem): number => (pathMap.get(row.id) || '').split(' / ').length
  const ordered = rows.sort((a, b) => depthOf(b) - depthOf(a))
  deleting.value = true
  let success = 0
  let failed = 0
  try {
    for (const row of ordered) {
      try { await deleteMenu(row.id); success += 1 } catch { failed += 1 }
    }
    if (failed) ElMessage.warning(`已删除 ${success} 项，${failed} 项删除失败（请先删除其子菜单）`)
    else ElMessage.success(`${t('已删除 ')}${success}${t(' 项菜单')}`)
    await onLoad(null, search)
  } finally { deleting.value = false }
}

// 弹窗里的译文输入列依赖语言注册表；进入页面时确保已加载最新语言与系统 tab。
onMounted(() => {
  void locale.loadLanguages()
  void loadSystemTabs()
})
</script>

<style scoped>
.menu-subsystem-tabs { margin-bottom: 12px; }
.menu-home-tip { margin-left: 10px; font-size: 12px; color: var(--el-text-color-secondary); }
.button-editor { width: 100%; }
.button-add-empty {
  width: 100%;
  border-style: dashed;
  color: var(--el-color-primary);
}
.button-row {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 8px;
}
.button-row :deep(.el-input) { flex: 1; }
</style>
