<template>
  <div class="console-page">
    <!-- 左树 + 右表：左侧系统树取代原 tab 切换（主系统 + 已订阅子系统），节点计数与右侧列表同源 -->
    <div class="flex h-full min-h-0 gap-3">
      <aside
          class="flex w-56 shrink-0 flex-col overflow-hidden rounded-lg border border-[var(--el-border-color-lighter)] bg-[var(--nf-bg-card)]">
        <div class="flex items-center gap-1.5 border-b border-[var(--el-border-color-lighter)] px-3 py-2.5">
        <span class="flex items-center gap-1.5 text-sm font-semibold text-[var(--nf-text-primary)]">
          <el-icon class="text-[var(--el-color-primary)]"><Menu/></el-icon>
          {{ t("管理系统") }}
        </span>
        </div>
        <el-tree ref="systemTreeRef" :data="systemTree" node-key="code"
                 :props="{ label: 'name', children: 'children' }"
                 :expand-on-click-node="false" :indent="16" highlight-current default-expand-all
                 class="system-tree min-h-0 flex-1 overflow-auto px-2 py-1.5"
                 @node-click="onSystemNodeClick" @current-change="onSystemCurrentChange">
          <template #default="{ data }">
            <div class="flex w-full min-w-0 items-center gap-2 rounded-md py-1 pr-1 transition-colors">
            <span class="flex h-6 w-6 shrink-0 items-center justify-center rounded-md">
              <el-icon :size="14"><component :is="systemIcon(data)"/></el-icon>
            </span>
              <span class="min-w-0 flex-1 truncate text-sm font-medium"
                    :class="currentSystemKey === data.code ? 'text-[var(--el-color-primary)]' : 'text-[var(--nf-text-primary)]'">
              {{ data.name }}
            </span>
              <span
                  class="shrink-0 rounded-full bg-[var(--el-fill-color)] px-1.5 py-0.5 text-[11px] leading-none tabular-nums text-[var(--nf-text-muted)]">
              {{ data.menuCount ?? '—' }}
            </span>
            </div>
          </template>
        </el-tree>
      </aside>

      <section class="min-w-0 flex-1">
        <tvue-crud
            ref="crudRef"
            v-model="formModel"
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
              <el-icon>
                <Delete/>
              </el-icon>
              <span>{{ t("批量删除") }}</span>
            </el-button>
            <!-- 第三方图标源管理：保存 iconfont 等外链后，「阿里图标」页签自动接入源内真实图标 -->
            <el-button v-permission="'system:config:update'" plain :size="size" @click="iconSourceOpen = true">
              <el-icon>
                <PictureFilled/>
              </el-icon>
              <span>{{ t("图标源") }}</span>
            </el-button>
            <span class="menu-home-tip">{{ t('每个系统只能有一个主页，设置后原主页自动取消') }}</span>
          </template>

          <!-- 图标列：Element Plus / FontAwesome / iconfont / SVG 统一预览 -->
          <template #icon="{ row }">
            <AppIcon v-if="resolveIcon((row as MenuItem).icon).kind !== 'none'" :name="(row as MenuItem).icon"
                     :size="16"/>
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
              <el-icon>
                <Plus/>
              </el-icon>
              <span>{{ t("新增子级") }}</span>
            </el-button>
          </template>

          <!-- 复用 crud 自带弹窗的字段插槽：父级只读 -->
          <template #parentId-form>
            <el-tag type="primary" effect="plain">{{ parentPathText }}</el-tag>
          </template>

          <!-- 国际化词条：中文源文案在上面的「菜单名称」录入；译文为「语言下拉 + 输入框」形态，
               下拉切换语言（候选由「国际化管理」的语言注册表驱动），输入框编辑当前语言译文 -->
          <template #i18n-form="{ value, size }">
            <div v-if="locale.translateOptions.length" class="flex w-full items-center gap-2">
              <el-select class="shrink-0" :model-value="currentI18nLang"
                         @update:model-value="i18nLang = $event" :size="size" style="width: 23%">
                <el-option v-for="lang in locale.translateOptions" :key="lang.code"
                           :label="lang.label" :value="lang.code"/>
              </el-select>
              <el-input class="flex-1" :model-value="String(value?.[currentI18nLang] || '')"
                        :placeholder="t('选填，留空则显示中文')" :size="size"
                        @update:model-value="setI18nField(value, currentI18nLang, $event)"/>
            </div>
            <div v-else class="text-xs text-[var(--el-text-color-placeholder)]">
              {{ t('请先在「国际化管理」中启用一种非中文语言') }}
            </div>
          </template>

          <!-- 菜单弹窗底部的按钮动态列表，增删按钮不建菜单树节点；译文同为「语言下拉 + 输入框」形态 -->
          <template #buttons-form="{ value, size }">
            <div class="button-editor">
              <el-button v-if="!value || !value.length" :size="size" class="button-add-empty" @click="addButton(-1)">
                <el-icon>
                  <Plus/>
                </el-icon>
                <span>{{ t("新增") }}</span>
              </el-button>
              <div v-for="(item, index) in (value || [])" :key="index" class="button-row items-center">
                <el-input v-model="item.code" :size="size" :placeholder="t('请输入按钮编码')"/>
                <el-input v-model="item.desc" :size="size" :placeholder="t('请输入按钮描述（中文）')"/>
                <el-select v-model="item.lang" :size="size" class="shrink-0" style="width: 15%">
                  <el-option v-for="lang in locale.translateOptions" :key="lang.code"
                             :label="lang.label" :value="lang.code"/>
                </el-select>
                <el-input class="flex-1" :size="size"
                          :model-value="String(item.i18n?.[item.lang || defaultLang()] || '')"
                          :placeholder="t('选填，留空则显示中文')"
                          @update:model-value="setButtonI18n(item, item.lang || defaultLang(), $event)"/>
                <el-button type="primary" :size="size" @click="addButton(index)">
                  <el-icon>
                    <Plus/>
                  </el-icon>
                </el-button>
                <el-button type="danger" :size="size" @click="removeButton(index)">
                  <el-icon>
                    <Minus/>
                  </el-icon>
                </el-button>
              </div>
            </div>
          </template>
        </tvue-crud>
      </section>
    </div>

    <!-- 第三方图标源管理：保存后图标选择器与各端菜单渲染即时生效 -->
    <IconSourceManager v-model:visible="iconSourceOpen" />
  </div>
</template>

<script setup lang="ts">
import {t} from '@/locales'
import {crudPermission} from '@/utils/permission'
import {useCrudSearch} from '@/utils/crud'
import {computed, nextTick, onMounted, reactive, ref} from 'vue'
import {ElMessage, ElMessageBox} from 'element-plus'
import {
  createMenu, deleteMenu, getComponentOptions, listActiveSubsystems, listMenus,
  updateMenu, type MenuButton, type MenuItem,
} from '@/api'
import AppIcon from '../../components/AppIcon.vue'
import IconSourceManager from '../../components/IconSourceManager.vue'
import {Delete, Folder, House, Menu, Monitor, PictureFilled, Plus, School, VideoPlay} from '@element-plus/icons-vue'
import {useLocaleStore} from '@/stores/locale'
import {iconList, normalizeIcon, resolveIcon} from '@/utils/icons'

type MenuType = MenuItem['type']
type OperateType = 'add' | 'addChild' | 'edit'

// ---------- 第三方图标源管理（弹窗逻辑见 IconSourceManager 组件） ----------
const iconSourceOpen = ref(false)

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

/** 组件标识候选缓存（按系统缓存 DIR/MENU 两类），供弹窗下拉与表格行级解析共用。 */
type ComponentDic = Array<{ label: string; value: string }>
const componentDicCache = new Map<string, Record<'DIR' | 'MENU', ComponentDic>>()

const toComponentDic = (items: Array<{ value?: string; label?: string }>): ComponentDic =>
    (items || []).flatMap((item) =>
        item.value ? [{label: item.label || item.value, value: item.value}] : [],
    )

/** 取指定系统的组件候选：已缓存直接复用，未缓存才请求一次（DIR/MENU 并行，去重并发）。 */
const componentDicPending = new Map<string, Promise<Record<'DIR' | 'MENU', ComponentDic> | null>>()
const ensureComponentDic = (
    subCode: string,
): Promise<Record<'DIR' | 'MENU', ComponentDic> | null> => {
  const cached = componentDicCache.get(subCode)
  if (cached) return Promise.resolve(cached)
  let task = componentDicPending.get(subCode)
  if (!task) {
    task = Promise.all([
      getComponentOptions(subCode, 'DIR'),
      getComponentOptions(subCode, 'MENU'),
    ])
        .then(([dirDic, menuDic]) => {
          const dic = {DIR: toComponentDic(dirDic.items), MENU: toComponentDic(menuDic.items)}
          componentDicCache.set(subCode, dic)
          return dic
        })
        .catch(() => null)
        .finally(() => componentDicPending.delete(subCode))
    componentDicPending.set(subCode, task)
  }
  return task
}

/** 组件标识 value → 名称映射：表格单元格行级解析用。 */
const fillComponentNameMap = (dic: Record<'DIR' | 'MENU', ComponentDic> | null): void => {
  if (!dic) return
  componentNameMap.clear()
  ;[...dic.DIR, ...dic.MENU].forEach((item) =>
      componentNameMap.set(String(item.value), item.label),
  )
}

const typeText: Record<MenuType, string> = {DIR: t("目录"), MENU: t("菜单"), BUTTON: t("按钮")}
const typeTag: Record<MenuType, 'warning' | 'primary' | 'success'> = {
  DIR: 'warning', MENU: 'primary', BUTTON: 'success',
}
const yesNo = [{label: '是', value: true}, {label: '否', value: false}]

const locale = useLocaleStore()
const data = ref<MenuItem[]>([])
const crudRef = ref<{
  tableForm?: Record<string, unknown>
  rowAdd?: () => void
  clearSelection?: () => void
}>()
/** 弹窗表单对象（tvue-crud 内置 v-model/modelValue）：新增/编辑/查看共用的表单数据源。
 *  crud 在 rowEdit/rowCopy 时会主动 emit 快照到此对象，本地改动经组件内深度 watcher
 *  回写内部 tableForm；弹窗回显一律以它为准，不再直接读写 crudRef.tableForm。 */
const formModel = ref<Record<string, unknown>>({})
const subsystemOptions = ref<Array<{ label: string; value: string }>>([])
// 菜单管理左侧系统树：主系统固定首个节点，其余为当前客户已订阅且启用的子系统。
const activeSubCode = ref('main')

/** 系统树节点：menuCount 为该系统菜单行数（未知时 null，徽标显示占位符）。 */
interface SystemTreeNode {
  code: string;
  name: string;
  menuCount: number | null
}

const systemTree = ref<SystemTreeNode[]>([{code: 'main', name: t('主系统'), menuCount: null}])
const systemTreeRef = ref<{ setCurrentKey: (key: string, leafOnly?: boolean) => void } | null>(null)
/** 树当前选中节点 key：仅用于节点主色强调，与切换真源 activeSubCode 分离。 */
const currentSystemKey = ref<string | null>('main')
const onSystemCurrentChange = (node: SystemTreeNode | null): void => {
  currentSystemKey.value = node?.code ?? null
}

/** 归属系统 → 树节点图标映射（未知系统兜底 Folder），与角色管理归属树同款。 */
const SYSTEM_ICONS: Record<string, unknown> = {
  main: Monitor, property: House, school: School, video: VideoPlay,
}
const systemIcon = (data: SystemTreeNode): unknown => SYSTEM_ICONS[data.code] ?? Folder

/** 递归统计菜单行数（含按钮行），与右侧表格展示口径一致。 */
const countMenus = (nodes: MenuItem[]): number =>
    nodes.reduce((sum, n) => sum + 1 + countMenus(n.children || []), 0)
const pathMap = new Map<number, string>()
/** 组件标识 value → 名称映射：表格单元格行级解析用（按当前系统的 DIR/MENU 候选构建）。 */
const componentNameMap = new Map<string, string>()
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
  rowKey: 'id', tree: true, treeProps: {children: 'children'}, defaultExpandAll: false,
  page: false, header: true, tip: false, index: true,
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
      label: t("菜单类型"), prop: 'type', width: 150, type: 'radio', span: 12,
      // 组件标识候选由 tvue 官方 control 机制供给：表单初始化（dataFormat→setControl）
      // 与类型变更时，control 回调同步把候选写入表单 DIC，不依赖列 dicData 的
      // 异步 watcher 链路（该链路存在一拍延迟，曾导致首开不回显）；缓存未就绪时
      // 返回 Promise 异步回填。切换类型清空旧标识由 onFormChange 手动完成。
      control: (value: unknown): Record<string, { dicData: ComponentDic }> | Promise<Record<string, { dicData: ComponentDic }>> => {
        const kind = value === 'MENU' ? 'MENU' : 'DIR'
        const subCode = activeSubCode.value
        const dic = componentDicCache.get(subCode)
        if (dic) return {componentKey: {dicData: dic[kind]}}
        return ensureComponentDic(subCode).then((loaded) => ({
          componentKey: {dicData: loaded ? loaded[kind] : []},
        }))
      },
      dicData: [
        {label: t("目录"), value: 'DIR'}, {label: t("菜单"), value: 'MENU'},
      ],
      rules: [{required: true, message: t("请选择菜单类型"), trigger: 'change'}],
    },
    {
      label: t("菜单名称 / 编码"), prop: 'title', minWidth: 210, span: 12,
      search: true, searchSpan: 6,
      rules: [{required: true, message: t("请输入菜单名称"), trigger: 'blur'}],
    },
    {
      label: t("菜单编码"), prop: 'code', minWidth: 150, span: 12,
      rules: [{required: true, message: t("请输入菜单编码"), trigger: 'blur'}]
    },
    {
      label: t("图标"),
      prop: 'icon',
      width: 100,
      span: 12,
      type: 'icon',
      iconList,
      clearable: true,
      placeholder: t("请选择图标"),
    },
    {
      label: t("路由路径"), prop: 'path', minWidth: 180, span: 12,
      rules: [{required: true, message: t("请输入路由路径"), trigger: 'blur'}]
    },
    {label: t("归属系统"), prop: 'subCode', width: 120, span: 12, type: 'select', dicData: [], clearable: false,},
    {
      label: t("组件标识"), prop: 'componentKey', width: 180, span: 12, type: 'select',
      // 候选不走 dicUrl：tvue 的 dicUrl 在弹窗每次打开与级联字段变更时都会重新请求，
      // 造成大量重复调用。候选由上方 type 列的 control 回调写入表单 DIC（本地缓存），
      // 列上仅保留空 dicData 占位；切换类型清空旧值由 onFormChange 手动完成。
      dicData: [],
      filterable: true,
      // 表格单元格行级解析：MENU 行标识不在下拉候选里时 select 只显原始 value，
      // 改用 formatter 按候选映射显示名称（与 subCode 列同先例）。
      formatter: (_row: unknown, _col: unknown, value: unknown) => {
        const key = String(value || '')
        return key ? (componentNameMap.get(key) || key) : ''
      },
    },
    {label: t("权限码"), prop: 'permission', minWidth: 180, span: 12},
    {
      label: t("状态"), prop: 'enabled', width: 90, span: 12, type: 'radio',
      dicData: [{label: t("启用"), value: true}, {label: t("停用"), value: false}],
    },
    {label: t("显示"), prop: 'visible', width: 90, span: 12, type: 'radio', dicData: yesNo},
    {label: t("设为主页"), prop: 'isHome', width: 90, span: 12, type: 'radio', dicData: yesNo,},
    {label: t("父级菜单"), prop: 'parentId', width: 100, span: 24, disabled: true},
    {label: t("排序"), prop: 'sortNo', width: 70, span: 12, type: 'number'},
    {label: t("缓存页面"), prop: 'cache', hide: true, span: 12, type: 'radio', dicData: yesNo},
    {label: t("国际化词条"), prop: 'i18n', hide: true, span: 24, display: false},
    {label: t("按钮"), prop: 'buttons', hide: true, span: 24, display: false},
  ],
})

const columns = option.column as FormColumn[]
const columnOf = (prop: string): FormColumn | undefined => columns.find(c => c.prop === prop)

const operateType = ref<OperateType>('add')
/** 弹窗当前打开时的菜单类型：null 表示弹窗未打开。crud 的 rowEdit/rowCopy 会在
 *  beforeOpen 之前同步 emit 一次 change（初始化快照），若不区分该阶段，类型清空
 *  逻辑会把待回显的 componentKey 误清掉（正是「首次打开不回显」的根因）。 */
const dialogOpenType = ref<MenuType | null>(null)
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
// 当前表单的菜单类型：候选缓存异步回填时按它取对应类别，避免竞态写入错误候选。
const formType = ref<MenuType>('DIR')
const applyFormConfig = (type: MenuType, subCode = activeSubCode.value): void => {
  formType.value = type
  const setDisplay = (prop: string, display: boolean): void => {
    const col = columnOf(prop)
    if (col) col.display = display
  }
  setDisplay('path', type !== 'BUTTON')
  // 归属系统由左侧系统树决定，表单内只读展示，避免跨系统误挂。
  setDisplay('subCode', false)
  // 目录也可以绑定目录标识（可选）；页面必须绑定页面标识。
  setDisplay('componentKey', type === 'DIR' || type === 'MENU')
  setDisplay('icon', type !== 'BUTTON')
  setDisplay('visible', type !== 'BUTTON')
  setDisplay('isHome', type !== 'BUTTON')
  setDisplay('cache', type === 'MENU')
  // 目录/菜单都需要维护名称译文，必须 display:true，否则 tvue-crud 不渲染字段插槽
  setDisplay('i18n', true)
  setDisplay('buttons', type === 'MENU')

  const component = columnOf('componentKey')
  if (component) {
    // 候选由 type 列的 control 回调写入表单 DIC（同步、随表单初始化与类型变更触发），
    // 列上不再维护 dicData；此处只管必填规则。
    component.rules = type === 'MENU'
        ? [{required: true, message: t("请选择页面组件"), trigger: 'change'}] : []
  }
  const typeColumn = columnOf('type')
  if (typeColumn) {
    typeColumn.dicData = allowedTypes.value.map(t => ({label: typeText[t], value: t}))
    typeColumn.disabled = operateType.value === 'edit'
  }
}

const resetFormDefaults = (): void => {
  Object.assign(formModel.value, {
    parentId: 0, type: 'DIR', code: '', title: '', path: '', subCode: activeSubCode.value, componentKey: '',
    icon: '', permission: '', sortNo: 0, visible: true, cache: false, enabled: true, isHome: false,
    i18n: {}, buttons: [],
  })
}

const onBeforeOpen = (callback: () => void, boxType: string): void => {
  // 弹窗表单对象走内置 v-model：rowEdit 已先把行数据快照 emit 到 formModel。
  const form = formModel.value
  if (boxType === 'edit') {
    operateType.value = 'edit'
    editingData.value = {...form} as unknown as MenuItem
    parentPathText.value = form.parentId ? (pathMap.get(Number(form.parentId)) || t("未知父级")) : t("顶级（无父级）")
    option.editTitle = t("编辑菜单")
  } else {
    // 原生“新增”按钮：operateType 已在 beforeClose 复位为 add
    if (operateType.value !== 'addChild') resetFormDefaults()
    option.addTitle = operateType.value === 'addChild' ? '新增子菜单' : t("新增菜单")
  }
  if (!Array.isArray(form.buttons)) form.buttons = []
  form.buttons = (form.buttons as MenuButton[]).map(b => ({...b, i18n: {...(b.i18n || {})}, lang: defaultLang()}))
  form.i18n = {...((form.i18n as Record<string, string>) || {})}
  // 译文语言下拉回落首个已启用语言
  i18nLang.value = ''
  // 存量菜单的 gear/user 等短名映射到 Element Plus；FA / iconfont 显式值补齐为可渲染 class
  form.icon = normalizeIcon(form.icon) || form.icon
  // 归属系统强制取左侧系统树当前节点，防止编辑历史跨系统数据时把菜单挂到别的系统。
  form.subCode = activeSubCode.value
  applyFormConfig((form.type as MenuType) || 'DIR', activeSubCode.value)
  dialogOpenType.value = (form.type as MenuType) || 'DIR'
  callback()
}

const onBeforeClose = (callback: () => void): void => {
  option.addTitle = t("新增菜单")
  option.editTitle = t("编辑菜单")
  operateType.value = 'add'
  editingData.value = null
  dialogOpenType.value = null
  callback()
}

const onFormChange = (form: Record<string, unknown>): void => {
  const type = form?.type as MenuType | undefined
  if (!type || !['DIR', 'MENU'].includes(type)) return
  if (dialogOpenType.value === null) {
    // 弹窗未打开阶段的 change：rowEdit/rowCopy 打开前的初始化快照，
    // 显隐与必填规则由 beforeOpen 统一设置，此处绝不能清空字段（否则首开不回显）。
    return
  }
  // 替代原 cascader 联动的清空行为：类型实际变化时清空旧组件标识，防止目录/页面标识错挂。
  if (formType.value !== type) {
    formModel.value.componentKey = ''
  }
  // 组件标识候选按新类型从本地缓存切换，并同步字段显隐与必填规则。
  applyFormConfig(type, activeSubCode.value)
}

const fetchRows = async (_paged: unknown, params: Record<string, unknown>, done?: () => void): Promise<void> => {
  loading.value = true
  try {
    const res = await listMenus(activeSubCode.value)
    subsystemOptions.value = (res.subsystems || []).map(s => ({label: s.name, value: s.code}))
    // 组件标识候选：按系统缓存 DIR/MENU 两类（已缓存不重复请求），
    // 同时构建 value→名称映射供表格行级解析；缺失时单元格回落显示原始 value。
    fillComponentNameMap(await ensureComponentDic(activeSubCode.value))
    const subCol = columnOf('subCode')
    if (subCol) subCol.dicData = subsystemOptions.value
    // 归属系统列在表格里仍可读：显示当前系统树节点名称。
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
    // 同步系统树当前节点的计数徽标，新增/删除后保持一致。
    const treeNode = systemTree.value.find(s => s.code === activeSubCode.value)
    if (treeNode) treeNode.menuCount = countMenus(res.items)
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
      result.push({...n, children})
    }
  })
  return result
}

const {onLoad, onSearchChange, onSearchReset} = useCrudSearch(fetchRows, undefined, search)
const onSelectionChange = (rows: MenuItem[]): void => {
  selectedRows.value = rows || []
}
const reload = (): void => {
  void onLoad(null, search)
}

/** 点击系统树节点：切换当前系统，重置表单并重新拉取菜单树。 */
const onSystemNodeClick = (node: SystemTreeNode): void => {
  if (node.code === activeSubCode.value) return
  activeSubCode.value = node.code
  selectedRows.value = []
  resetFormDefaults()
  applyFormConfig('DIR', activeSubCode.value)
  reload()
}

/** 系统树数据源：主系统 + 当前客户已订阅且启用的子系统；并行统计各系统菜单数。 */
const loadSystemTree = async (): Promise<void> => {
  try {
    const res = await listActiveSubsystems()
    const systems = [
      {code: 'main', name: t('主系统')},
      ...(res.items || [])
          .filter(sys => sys.enabled && sys.subscribed)
          .map(sys => ({code: sys.code, name: sys.name})),
    ]
    if (!systems.some(sys => sys.code === activeSubCode.value)) {
      activeSubCode.value = 'main'
    }
    const counts = await Promise.all(systems.map(async (sys) => {
      try {
        return countMenus((await listMenus(sys.code)).items)
      } catch {
        return null
      }
    }))
    systemTree.value = systems.map((sys, index) => ({...sys, menuCount: counts[index]}))
    void nextTick(() => systemTreeRef.value?.setCurrentKey(activeSubCode.value))
  } catch {
    // 拉取失败时保留仅主系统节点，不阻塞菜单管理。
  }
}

/** 弹窗内的词条输入：直接写回 crud 的 tableForm，随保存一起提交 */
const setI18nField = (target: Record<string, unknown> | undefined, lang: string, text: unknown): void => {
  if (!target) return
  target[lang] = String(text ?? '')
}

const setButtonI18n = (item: MenuButton & { lang?: string }, lang: string, text: unknown): void => {
  if (!item.i18n) item.i18n = {}
  item.i18n[lang] = String(text ?? '')
}

/** 弹窗译文「下拉 + 输入框」形态：i18nLang 为菜单译文的下拉选中语言（空值回落首个语言），
 *  按钮行译文语言存到行数据的临时字段 lang（仅表单内使用，提交 payload 不含它）。 */
const defaultLang = (): string => locale.translateOptions[0]?.code || ''
const i18nLang = ref('')
const currentI18nLang = computed(() => i18nLang.value || defaultLang())

const addButton = (rawIndex: number | string): void => {
  const form = crudRef.value?.tableForm
  if (!form) return
  if (!Array.isArray(form.buttons)) form.buttons = []
  const index = Number(rawIndex)
  ;(form.buttons as MenuButton[]).splice(index + 1, 0, {id: 0, code: '', desc: '', i18n: {}, lang: defaultLang()} as MenuButton)
}

const removeButton = (rawIndex: number | string): void => {
  const form = crudRef.value?.tableForm
  if (!form || !Array.isArray(form.buttons)) return
      ;
  (form.buttons as MenuButton[]).splice(Number(rawIndex), 1)
}

/** 行内“新增子级”：组件无原生按钮，注入父级上下文后再走 crud 的 rowAdd 流程 */
const openAddChild = (row: MenuItem): void => {
  operateType.value = 'addChild'
  editingData.value = {...row}
  parentPathText.value = pathMap.get(row.id) || row.title
  Object.assign(formModel.value, {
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
      {type: 'warning', confirmButtonText: t("确认"), cancelButtonText: t("取消")})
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
      .catch(() => { /* 取消删除不做处理 */
      })
}

const doBatchDelete = async (): Promise<void> => {
  const rows = [...selectedRows.value]
  if (!rows.length) return
  try {
    await ElMessageBox.confirm(t('确认删除选中的 {count} 项菜单？存在子菜单的项会被跳过。', {count: rows.length}), t("提示"),
        {type: 'warning', confirmButtonText: t("确认"), cancelButtonText: t("取消")})
  } catch {
    return
  }
  const depthOf = (row: MenuItem): number => (pathMap.get(row.id) || '').split(' / ').length
  const ordered = rows.sort((a, b) => depthOf(b) - depthOf(a))
  deleting.value = true
  let success = 0
  let failed = 0
  try {
    for (const row of ordered) {
      try {
        await deleteMenu(row.id);
        success += 1
      } catch {
        failed += 1
      }
    }
    if (failed) ElMessage.warning(`已删除 ${success} 项，${failed} 项删除失败（请先删除其子菜单）`)
    else ElMessage.success(`${t('已删除 ')}${success}${t(' 项菜单')}`)
    await onLoad(null, search)
  } finally {
    deleting.value = false
  }
}

// 弹窗里的译文输入列依赖语言注册表；进入页面时确保已加载最新语言与系统树。
onMounted(() => {
  void locale.loadLanguages()
  void loadSystemTree()
})
</script>

<style scoped>
/* ⚖️ Element Plus 组件深度覆盖：系统树取消默认样式、跟随主题——
   全部颜色走主题 CSS 变量（--el-* / --nf-*），深浅色主题自动适配（与角色管理归属树同款）。 */
.system-tree :deep(.el-tree-node) {
  background: transparent;
}

.system-tree :deep(.el-tree-node__content) {
  height: 34px;
  margin-bottom: 2px;
  border-radius: 8px;
  background-color: transparent;
  transition: background-color 0.2s ease;
}

.system-tree :deep(.el-tree-node__content:hover) {
  background-color: var(--el-fill-color-light);
}

/* highlight-current 的选中背景：主色浅底跟随主题；文字主色由模板类控制。 */
.system-tree :deep(.el-tree-node.is-current > .el-tree-node__content) {
  background-color: var(--el-color-primary-light-9);
}

/* 展开箭头弱化为占位色，融入卡片背景。 */
.system-tree :deep(.el-tree-node__expand-icon) {
  font-size: 12px;
  color: var(--el-text-color-placeholder);
}

.system-tree :deep(.el-tree-node__expand-icon:not(.is-leaf)) {
  transition: transform 0.2s ease, color 0.2s ease;
}

.system-tree :deep(.el-tree-node__content:hover .el-tree-node__expand-icon:not(.is-leaf)) {
  color: var(--el-text-color-secondary);
}

.menu-home-tip {
  margin-left: 10px;
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

.button-editor {
  width: 100%;
}

.button-add-empty {
  width: 100%;
  border-style: dashed;
  color: var(--el-color-primary);
}

.button-row {
  display: flex;
  gap: 12px;
  margin-bottom: 8px;
}

.button-row :deep(.el-input) {
  flex: 1;
}
</style>
