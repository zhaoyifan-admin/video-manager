<template>
  <div class="console-page">
    <!-- 左树 + 右表：树按「客户 → 归属系统」两级组织（⚖️ 主系统红线：仅主系统自有角色与平台模板角色，子系统管理员自建角色不下发），节点计数与列表口径一致 -->
    <div class="flex h-full min-h-0 gap-3">
      <aside
          class="flex w-64 shrink-0 flex-col overflow-hidden rounded-lg border border-[var(--el-border-color-lighter)] bg-[var(--nf-bg-card)]">
        <div class="flex items-center justify-between border-b border-[var(--el-border-color-lighter)] px-3 py-2.5">
          <span class="flex items-center gap-1.5 text-sm font-semibold text-[var(--nf-text-primary)]">
            <el-icon class="text-[var(--el-color-primary)]"><OfficeBuilding/></el-icon>
            {{ t("归属客户") }}
          </span>
          <el-button v-if="scopeSelection.customerId" link type="primary" size="small" @click="clearScope">
            {{ t("清除") }}
          </el-button>
        </div>
        <el-tree ref="scopeTreeRef" :data="scopeTree" node-key="key" :props="{ label: 'label', children: 'children' }"
                 :expand-on-click-node="false" :indent="16" highlight-current default-expand-all
                 class="scope-tree min-h-0 flex-1 overflow-auto px-2 py-1.5" @node-click="onScopeNodeClick"
                 @current-change="onScopeCurrentChange">
          <template #default="{ data }">
            <div class="group flex w-full min-w-0 items-center gap-2 rounded-md py-1 pr-1.5 transition-colors">
              <span class="flex h-6 w-6 shrink-0 items-center justify-center rounded-md">
                <el-icon :size="14">
                  <component :is="nodeIcon(data)"/>
                </el-icon>
              </span>
              <span class="min-w-0 flex-1 truncate" :class="data.subCode
                ? `text-[13px] ${currentScopeKey === data.key ? 'font-medium text-[var(--el-color-primary)]' : 'text-[var(--nf-text-secondary)]'}`
                : `text-sm font-medium ${currentScopeKey === data.key ? 'text-[var(--el-color-primary)]' : 'text-[var(--nf-text-primary)]'}`">
                {{ data.label }}
              </span>
              <span class="shrink-0 rounded-full px-1.5 py-0.5 text-[11px] leading-none tabular-nums" :class="data.subCode
                ? 'bg-[var(--el-fill-color)] text-[var(--nf-text-muted)]'
                : 'bg-[var(--el-color-primary-light-9)] text-[var(--el-color-primary)]'">
                {{ data.roleCount }}
              </span>
            </div>
          </template>
        </el-tree>
      </aside>

      <section class="min-w-0 flex-1">
        <tvue-crud
            ref="crud"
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
          <template #menu="{ row }">
            <el-button v-permission="'system:role:assign'" link type="primary" @click="openAuth(row as SystemRole)">
              {{ t("分配权限") }}
            </el-button>
          </template>
          <template #enabled="{ row }">
            <el-tag :type="row.enabled ? 'success' : 'danger'" size="small">
              {{ row.enabled ? t('启用') : t('停用') }}
            </el-tag>
          </template>
          <template #builtIn="{ row }">
            <el-tag :type="row.builtIn ? 'success' : 'danger'" size="small">
              {{ row.builtIn ? t('是') : t('否') }}
            </el-tag>
          </template>
        </tvue-crud>
      </section>
    </div>

    <!-- 分配权限：菜单与按钮 + 数据权限，一个入口两个 Tab -->
    <el-dialog
        v-model="authVisible"
        :title="`${t('分配权限 · ')}${authTarget?.roleName || ''}`"
        width="720px"
        @opened="syncTreeChecks"
    >
      <el-tabs v-model="authTab" @tab-change="syncTreeChecks">
        <el-tab-pane :label="t('菜单与按钮')" name="menus">
          <div class="mb-2 flex items-center justify-between gap-2">
            <div class="text-xs text-[var(--el-text-color-secondary)]">
              {{ t('按订阅系统分组显示；勾选菜单会同时勾选其下按钮，按钮也可单独调整') }}
            </div>
            <el-button
                v-permission="'system:role:assign'" size="small" class="!ml-0"
                :type="allChecked ? 'primary' : undefined" :plain="!allChecked"
                @click="selectAllMenus"
            >{{ allChecked ? t('取消全部') : t('全部') }}
            </el-button>
          </div>
          <el-tree
              ref="menuTreeRef"
              :data="grantMenuTree"
              show-checkbox
              node-key="id"
              :props="{ label: 'label', children: 'children' }"
              class="max-h-[340px] overflow-auto"
              @check-change="refreshCheckedState"
          />
        </el-tab-pane>
        <el-tab-pane :label="t('数据权限')" name="scope">
          <div class="rounded-lg bg-[var(--el-fill-color-lighter)] px-4 py-3">
            <div class="mb-2 flex items-center gap-2 text-sm font-medium">
              <el-icon>
                <User/>
              </el-icon>
              <span>{{ t("角色信息") }}</span>
            </div>
            <div class="flex items-center gap-6 text-sm">
              <div class="flex items-center gap-2">
                <span class="text-[var(--el-text-color-secondary)]">{{ t("角色标识") }}</span>
                <el-tag size="small">{{ authTarget?.roleCode }}</el-tag>
              </div>
              <div class="flex items-center gap-2">
                <span class="text-[var(--el-text-color-secondary)]">{{ t("角色名称") }}</span>
                <el-tag size="small" type="success">{{ authTarget?.roleName }}</el-tag>
              </div>
            </div>
          </div>

          <div class="mt-4 rounded-lg bg-[var(--el-fill-color-lighter)] px-4 py-3">
            <div class="mb-3 flex items-center gap-2 text-sm font-medium">
              <el-icon>
                <Lock/>
              </el-icon>
              <span>{{ t("数据权限配置") }}</span>
            </div>
            <div class="flex flex-wrap items-center gap-x-2 gap-y-2">
              <span class="w-20 shrink-0 text-sm text-[var(--el-text-color-secondary)]">
                <span class="text-[var(--el-color-danger)]">*</span> {{ t("权限类型") }}
              </span>
              <el-radio-group v-model="scopeForm.dataScope" class="flex flex-wrap gap-2">
                <el-radio-button v-for="item in scopeCards" :key="item.value" :value="item.value">
                  <el-icon class="mr-1">
                    <component :is="item.icon"/>
                  </el-icon>
                  {{ t(item.label) }}
                </el-radio-button>
              </el-radio-group>
            </div>
            <div v-if="scopeForm.dataScope === 'CUSTOM'" class="mt-3 flex items-center gap-2">
              <span class="w-20 shrink-0 text-sm text-[var(--el-text-color-secondary)]">
                <span class="text-[var(--el-color-danger)]">*</span> {{ t("指定部门") }}
              </span>
              <el-select
                  v-model="scopeForm.deptIds"
                  multiple
                  collapse-tags
                  collapse-tags-tooltip
                  filterable
                  clearable
                  :placeholder="t('请选择部门')"
                  class="flex-1"
              >
                <el-option v-for="dept in deptOptions" :key="dept.id" :label="dept.label" :value="dept.id"/>
              </el-select>
            </div>
          </div>
        </el-tab-pane>
      </el-tabs>
      <template #footer>
        <el-button @click="authVisible = false">{{ t("取消") }}</el-button>
        <el-button type="primary" :loading="saving" @click="submitAuth">{{ t("保存") }}</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import {localizedMenu, t} from '@/locales'
import {queryValue, useCrudSearch} from '@/utils/crud'
import {asCustomerChoices, type CustomerChoice} from '@/utils/customer'
import {computed, nextTick, reactive, ref} from 'vue'
import {useRouter} from 'vue-router'
import {ElMessage, ElMessageBox} from 'element-plus'
import {
  OfficeBuilding, User, Lock, DataAnalysis, UserFilled, Monitor, School, VideoPlay, House, Platform, Folder,
} from '@element-plus/icons-vue'
import {useLocaleStore} from '@/stores/locale'
import {crudPermission} from '@/utils/permission'
import {useAuthStore} from '@/stores/auth'
import {invalidateConsoleRoutes, syncConsoleRoutes} from '@/router/dynamic'
import {
  assignRoleDepts, assignRoleMenus, createRole, deleteRole, getRoleDepts, getRoleMenus,
  listCustomerSubscriptions, listCustomers, listDepartments, listMenus, listRoleScopeTree,
  listRoles, updateRole,
  type DeptItem, type MenuItem, type SystemRole,
} from '@/api'

const crud = ref();
const data = ref<SystemRole[]>([])
const search = reactive<Record<string, unknown>>({})
const page = reactive({currentPage: 1, pageSize: 10, total: 0})
const permission = crudPermission({
  addBtn: 'system:role:create',
  editBtn: 'system:role:update',
  delBtn: 'system:role:delete',
})

type ScopeValue = SystemRole['dataScope']

const scopeOptions = [
  {label: t("全部数据"), value: 'ALL'},
  {label: t("本部门"), value: 'DEPT'},
  {label: t("本部门及下级"), value: 'DEPT_TREE'},
  {label: t("仅本人"), value: 'SELF'},
  {label: t("自定义部门"), value: 'CUSTOM'},
]

/** 数据权限的五种权限类型并列按钮。 */
const scopeCards: Array<{ label: string; value: ScopeValue; icon: unknown }> = [
  {label: t("全部数据权限"), value: 'ALL', icon: DataAnalysis},
  {label: t("指定部门权限"), value: 'CUSTOM', icon: OfficeBuilding},
  {label: t("本部门数据权限"), value: 'DEPT', icon: UserFilled},
  {label: t("本部门及以下"), value: 'DEPT_TREE', icon: OfficeBuilding},
  {label: t("仅本人数据权限"), value: 'SELF', icon: User},
]

const localeStore = useLocaleStore()
const auth = useAuthStore()
const router = useRouter()

interface GrantTreeNode {
  id: number
  label: string
  type: 'DIR' | 'MENU' | 'BUTTON'
  children: GrantTreeNode[]
}

/** 把菜单树和菜单下的按钮合并成同一棵授权树，按钮作为独立可勾选节点。 */
const buildGrantTree = (items: MenuItem[]): GrantTreeNode[] =>
    items.map((item) => ({
      id: item.id,
      label: localizedMenu(item.title, item.i18n, localeStore.locale),
      type: item.type,
      children: [
        ...(item.buttons || []).map((button) => ({
          id: button.id,
          label: `${t('按钮')} · ${localizedMenu(button.desc, button.i18n, localeStore.locale)} · ${button.code}`,
          type: 'BUTTON' as const,
          children: [],
        })),
        ...buildGrantTree(item.children || []),
      ],
    }))

/** 归属客户选项：仅真实客户（含平台运营方），每条角色数据有迹可查。 */
const customerOptions = ref<CustomerChoice[]>([])

const option = reactive<Record<string, unknown>>({
  card: true, border: false, stripe: true, index: true, searchMenuSpan: 6,
  column: [
    {
      // 表单恢复原有联动（tvue 内置 cascader 机制）：客户变化时按该客户订阅
      // 刷新归属系统字典，子字段值自动清空重选。搜索区不重复本列（客户筛选
      // 由左侧归属树承担，单一真源）。
      label: t("归属客户"), prop: 'customerId', type: 'select',
      cascader: ['subCode'],
      dicData: [], props: {label: 'name', value: 'id'},
      span: 12, minWidth: 120,
      rules: [{required: true, message: t('请选择归属客户'), trigger: 'change'}],
    },
    {
      // 表单恢复原有接口联动：字典走客户订阅接口，{{customerId}} 由 tvue
      // cascader 从表单取值替换，客户变化时自动重载。
      // ⚖️ 归属口径封闭：主系统归属仅平台运营方（customerId=1，订阅接口响应
      // 顶层带 customerId 据此过滤）；客户只能建订阅子系统归属角色，后端强校验。
      // 归属不可迁移，编辑时锁定（editDisabled）。
      label: t("归属系统"), prop: 'subCode', type: 'select',
      // 表格单元格显示改走本地映射 formatter，替代 dicInit('cascader') 的逐行请求；
      // 候选仍由 dicUrl 供弹窗表单联动使用。
      formatter: (_row: unknown, _col: unknown, value: unknown): string =>
          systemNameMap.value.get(String(value)) || String(value ?? ''),
      dicUrl: '/api/system/customers/{{customerId}}/subsystems',
      dicFormatter: (res: {
        data?: { customerId?: number; items?: Array<{ subCode: string; subName: string; enabled: boolean }> }
      }) => {
        const items = res?.data?.items || []
        const list: Array<{ code: string; name: string }> = []
        if (res?.data?.customerId === 1) list.push({code: 'main', name: t('主系统')})
        items.filter((item) => item.enabled)
            .forEach((item) => list.push({code: item.subCode, name: item.subName}))
        return list
      },
      dicData: [], props: {label: 'name', value: 'code'},
      span: 12, minWidth: 120,
      placeholder: t('请先选择归属客户'),
    },
    {label: t("角色编码"), prop: 'roleCode', search: true, editDisabled: true, width: 130},
    {label: t("角色名称"), prop: 'roleName', search: true, span: 12},
    {
      label: t("数据范围"), prop: 'dataScope', type: 'select', dicData: scopeOptions,
      props: {label: 'label', value: 'value'}, span: 12, display: false,
    },
    {label: t("排序"), prop: 'sortNo', type: 'number', span: 12, hide: true},
    {label: t("用户数"), prop: 'userCount', display: false, width: 90},
    {label: t("状态"), prop: 'enabled', type: 'switch', span: 12, value: true},
    {label: t("内置"), prop: 'builtIn', type: 'switch', width: 80},
    {label: t("备注"), prop: 'remark', type: 'textarea', span: 24},
  ],
})

/** 客户选项同时回填表单字典（搜索区已由左侧归属树承担）。 */
const applyCustomerChoices = (customers: Array<{ id: number; name: string }>): void => {
  customerOptions.value = asCustomerChoices(customers, t)
  const column = (option.column as Array<Record<string, unknown>>)
      .find((col) => col.prop === 'customerId')
  if (column) column.dicData = customerOptions.value
}

const loadCustomers = async (): Promise<void> => {
  try {
    await auth.ensureLoaded()
    const result = await listCustomers({pageNum: 1, pageSize: 200, status: 1})
    applyCustomerChoices(result.items)
  } catch {
    // 无 system:customer:list 权限时仅保留平台归属选项，后端按操作者归属兜底。
    applyCustomerChoices([])
  }
}
void loadCustomers()

// ===== 左侧归属树：客户 → 归属系统，两级结构 =====
// ⚖️ 主系统红线：子系统管理员自建的角色不下发；
// 可见集合 = 主系统自有角色（main）∪ 平台模板角色（school-admin/property-admin 等）。

/** 树节点：客户节点带 children（归属系统），系统节点为叶子。 */
interface ScopeTreeNode {
  key: string
  label: string
  customerId: number
  subCode?: string
  roleCount: number
  children?: ScopeTreeNode[]
}

const scopeTree = ref<ScopeTreeNode[]>([])
/** 归属系统 code → 名称映射：表格单元格 formatter 用，替代行级字典请求。 */
const systemNameMap = ref(new Map<string, string>())
const scopeTreeRef = ref<{ setCurrentKey: (key: string | null) => void } | null>(null)

/** 归属系统 → 树节点图标映射（未知系统兜底 Folder）。 */
const SYSTEM_ICONS: Record<string, unknown> = {
  main: Monitor, property: House, school: School, video: VideoPlay,
}

/** 节点图标：客户节点按平台/普通客户区分，系统节点按归属系统映射。 */
const nodeIcon = (data: ScopeTreeNode): unknown =>
    data.subCode
        ? (SYSTEM_ICONS[data.subCode] ?? Folder)
        : (data.customerId === 1 ? Platform : OfficeBuilding)
/** 树当前选中节点 key：仅用于节点主色强调，与筛选真源 scopeSelection 分离。 */
const currentScopeKey = ref<string | null>(null)
const onScopeCurrentChange = (node: ScopeTreeNode | null): void => {
  currentScopeKey.value = node?.key ?? null
}

/**
 * 筛选真源分离：customerId 由树选中态承担——单独保存而非塞进 v-model:search，
 * 因为 useCrudSearch 的 onSearchChange 会用表单值整体替换 search 对象，写进去
 * 会被搜索/重置冲掉；subCode 归搜索表单真源（树点击系统节点时代填进 search）。
 */
const scopeSelection = reactive<{ customerId: number | null }>({customerId: null})

/** 归属系统字典兜底：主系统仅平台运营方视角（归属口径封闭，客户只挂订阅系统）。 */
const applySystemChoices = (systemNames: Map<string, string>): void => {
  const column = (option.column as Array<Record<string, unknown>>)
      .find((col) => col.prop === 'subCode')
  if (!column) return
  const list: Array<{ code: string; name: string }> = []
  if (auth.user?.customerId === 1) {
    list.push({code: 'main', name: t('主系统')})
    systemNames.forEach((name, code) => {
      if (code !== 'main') list.push({code, name})
    })
  }
  column.dicData = list
}

const loadScopeTree = async (): Promise<void> => {
  try {
    const result = await listRoleScopeTree()
    const systemNames = new Map<string, string>()
    result.items.forEach((customer) => customer.children.forEach((system) => {
      if (!systemNames.has(system.subCode)) {
        systemNames.set(system.subCode, system.subCode === 'main' ? t('主系统') : system.subName)
      }
    }))
    applySystemChoices(systemNames)
    systemNameMap.value = systemNames
    scopeTree.value = result.items.map((customer) => ({
      key: `c-${customer.customerId}`,
      label: customer.customerName,
      customerId: customer.customerId,
      roleCount: customer.roleCount,
      children: customer.children.map((system) => ({
        key: `c-${customer.customerId}-s-${system.subCode}`,
        label: system.subCode === 'main' ? t('主系统') : system.subName,
        customerId: customer.customerId,
        subCode: system.subCode,
        roleCount: system.roleCount,
      })),
    }))
  } catch {
    // 无权限或接口异常时退化为空树，右侧列表仍可正常加载。
    scopeTree.value = []
  }
}
void loadScopeTree()

/** 点击树节点：客户节点按客户筛选并清空系统条件；系统节点代填搜索表单的归属系统。 */
const onScopeNodeClick = async (node: ScopeTreeNode): Promise<void> => {
  scopeSelection.customerId = node.customerId
  search.subCode = node.subCode ?? ''
  page.currentPage = 1
  await onLoad(page, search)
}

/** 清除归属筛选：回到全量列表。 */
const clearScope = async (): Promise<void> => {
  scopeSelection.customerId = null
  search.subCode = ''
  scopeTreeRef.value?.setCurrentKey(null)
  page.currentPage = 1
  await onLoad(page, search)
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
    // 筛选真源分离：customerId 由左侧树选中态承担；subCode 归搜索表单真源
    // （树点击系统节点时代填进 search），keyword 来自搜索表单。
    const result = await listRoles({
      page: page.currentPage, pageSize: page.pageSize,
      keyword: queryValue(params, 'keyword', 'roleCode', 'roleName'),
      customerId: scopeSelection.customerId ?? undefined,
      subCode: queryValue(params, 'subCode') || undefined,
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
    await createRole(form)
    ElMessage.success(t("角色已创建"))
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
    await updateRole(id, payload)
    ElMessage.success(t("角色已更新"))
    done?.()
    await onLoad(page, search)
  } catch (error) {
    ElMessage.error((error as Error).message)
    loading?.()
  }
}
const onDelete = async (row: SystemRole, index: number, done: () => void): Promise<void> => {
  try {
    await ElMessageBox.confirm(`${t('确认删除角色「')}${row.roleName}」？`, t("提示"), {type: 'warning'})
    await deleteRole(row.id)
    ElMessage.success(t("角色已删除"))
    done?.()
    await onLoad(page, search)
  } catch (error) {
    if ((error as Error).message !== 'cancel') ElMessage.error((error as Error).message)
  }
}

// ===== 分配权限：菜单授权 + 数据权限 =====
const authVisible = ref(false)
const authTarget = ref<SystemRole | null>(null)
const authTab = ref('menus')
const saving = ref(false)

const checkedMenus = ref<number[]>([])
const menuTreeRef = ref<{
  getCheckedKeys: () => number[]
  getHalfCheckedKeys: () => number[]
  setCheckedKeys: (keys: number[], leafOnly?: boolean) => void
  setChecked: (key: number, checked: boolean, deep?: boolean) => void
} | null>(null)

/** 授权菜单按系统分组：主系统 + 该客户订阅启用的子系统。 */
interface MenuGroup {
  code: string;
  name: string;
  menus: MenuItem[]
}

const menuGroups = ref<MenuGroup[]>([])

/**
 * 分组授权树：顶层为订阅系统分组节点（虚拟节点用负数 id，保存时过滤），
 * 组内挂该系统菜单树，与后端「主系统 + 订阅系统」授权白名单同口径。
 */
const grantMenuTree = computed(() => menuGroups.value.map((group, index) => ({
  id: -(index + 1),
  label: group.name,
  type: 'DIR' as const,
  children: buildGrantTree(group.menus),
})))

const scopeForm = reactive<{ dataScope: ScopeValue; deptIds: number[] }>({
  dataScope: 'ALL', deptIds: [],
})
const deptOptions = ref<Array<{ id: number; label: string }>>([])

/** 部门下拉选项：按层级缩进展示，下拉里可看出父子关系。 */
const flattenDepts = (items: DeptItem[], depth = 0): Array<{ id: number; label: string }> =>
    items.flatMap((item) => [
      {id: item.id, label: `${'　'.repeat(depth)}${item.name}`},
      ...flattenDepts(item.children || [], depth + 1),
    ])

/** 递归收集节点下的全部后代 ID（含子菜单与按钮）。 */
const descendantIds = (node: GrantTreeNode): number[] =>
    node.children.flatMap((child) => [child.id, ...descendantIds(child)])

/** 树内全部真实节点 id（排除虚拟分组节点）。 */
const allRealMenuIds = computed(() =>
    grantMenuTree.value.flatMap((group) => descendantIds(group)),
)

/** 叶子节点 id（无子级）：回写勾选只设叶子，父级由 el-tree 内置级联自动推导。 */
const leafMenuIds = computed(() => {
  const ids = new Set<number>()
  const walk = (nodes: GrantTreeNode[]): void =>
      nodes.forEach((node) => (node.children.length ? walk(node.children) : ids.add(node.id)))
  walk(grantMenuTree.value)
  return ids
})

/** 勾选快照：每次 check-change 后从树实例读取，按钮态与树天然一致。 */
const checkedKeyIds = ref<Set<number>>(new Set())
/** 半选快照（父级部分授权）：单独记录，回显与提交都不丢半选父级。 */
const halfCheckedKeyIds = ref<Set<number>>(new Set())
/** 当前角色的后端授权集合（回显真源，与 sys_role_menu 一致）。 */
const grantedKeyIds = ref<Set<number>>(new Set())
/** 程序化回写进行中：期间忽略 check-change，避免快照被中间态污染。 */
let applying = false

/** 节点层级：显式置位时按由深到浅排序，避免子级变化把父级重新派生掉。 */
const nodeDepthMap = computed(() => {
  const map = new Map<number, number>()
  const walk = (nodes: GrantTreeNode[], depth: number): void =>
      nodes.forEach((node) => {
        map.set(node.id, depth)
        walk(node.children, depth + 1)
      })
  walk(grantMenuTree.value, 0)
  return map
})

const refreshCheckedState = (): void => {
  if (applying) return
  const tree = menuTreeRef.value
  if (!tree) return
  checkedKeyIds.value = new Set(tree.getCheckedKeys().map(Number))
  halfCheckedKeyIds.value = new Set(tree.getHalfCheckedKeys().map(Number))
}
const allChecked = computed(() =>
    allRealMenuIds.value.length > 0
    && allRealMenuIds.value.every((id) => checkedKeyIds.value.has(id)),
)

/**
 * 回写授权集合到树，结果与后端授权集合严格对应。
 *
 * ⚖️ el-tree 语义（element-plus tree-store.mjs::_setCheckedKeys / node.mjs::setChecked）：
 *   1) 传入非叶子 id 会级联勾选整棵子树（node.setChecked(true, true)），造成越权回显；
 *   2) 只传叶子 id 时，父级勾选态由 reInitChecked 从子级派生（父已授权、子未全授权 → 半选）；
 *   3) 「已授权但子树全未授权」的父级派生态为未勾选，需显式置位（deep=false 不动子级），
 *      并按层级由深到浅执行，避免后续子级变化把父级重新派生掉。
 */
const applyGrantedKeys = (ids: number[]): void => {
  const tree = menuTreeRef.value
  if (!tree) return
  const granted = new Set(ids)
  applying = true
  try {
    tree.setCheckedKeys([...granted].filter((id) => leafMenuIds.value.has(id)), false)
    const derived = new Set(
        [...tree.getCheckedKeys(), ...tree.getHalfCheckedKeys()].map(Number),
    )
    const explicit = [...granted]
        .filter((id) => !leafMenuIds.value.has(id) && !derived.has(id))
        .sort((a, b) => (nodeDepthMap.value.get(b) ?? 0) - (nodeDepthMap.value.get(a) ?? 0))
    explicit.forEach((id) => tree.setChecked(id, true, false))
  } finally {
    applying = false
  }
  void nextTick().then(refreshCheckedState)
}

/** 以指定集合回写树（只设叶子，父级由内置级联自动补齐），随后刷新快照。 */
const applyCheckedKeys = (leafKeys: number[]): void => {
  const tree = menuTreeRef.value
  if (!tree) return
  applying = true
  try {
    tree.setCheckedKeys(leafKeys, false)
  } finally {
    applying = false
  }
  void nextTick().then(refreshCheckedState)
}

/** 全选 / 取消全选：全选设全部真实节点（父级级联后代），已全选时清空。 */
const selectAllMenus = (): void => {
  applyCheckedKeys(allChecked.value ? [] : [...allRealMenuIds.value])
}

/** 弹窗打开或切换 Tab 后按自维护集合回写树；不覆盖用户已产生的勾选。 */
const syncTreeChecks = async (): Promise<void> => {
  await nextTick()
  applyGrantedKeys([...checkedKeyIds.value, ...halfCheckedKeyIds.value])
}

const openAuth = async (row: SystemRole): Promise<void> => {
  authTarget.value = row
  authTab.value = 'menus'
  // 分组授权树按角色归属系统收口：main 归属角色 = 主系统 + 订阅系统（跨系统
  // 分组授权）；子系统归属角色（如校务管理员）仅其归属系统组，主系统菜单不显示。
  const roleSub = row.subCode || 'main'
  const groups: MenuGroup[] = roleSub === 'main'
      ? [{code: 'main', name: t('主系统'), menus: []}]
      : []
  try {
    const subsResult = await listCustomerSubscriptions(row.customerId)
    if (roleSub === 'main') {
      subsResult.items
          .filter((item) => item.enabled && item.globalEnabled)
          .forEach((item) => groups.push({code: item.subCode, name: item.subName, menus: []}))
    } else {
      // 子系统归属角色：仅其归属系统组，名称取订阅项（匹配不到时兜底编码）。
      const matched = subsResult.items.find((item) => item.subCode === roleSub)
      groups.push({code: roleSub, name: matched?.subName || roleSub, menus: []})
    }
  } catch {
    // 订阅接口不可用：main 角色仅保留主系统组；子系统角色兜底编码作组名。
    if (roleSub !== 'main') groups.push({code: roleSub, name: roleSub, menus: []})
  }
  const [, depts, grantedMenus, grantedDepts] = await Promise.all([
    Promise.all(groups.map(async (group) => {
      const result = await listMenus(group.code)
      group.menus = result.items
    })),
    listDepartments(), getRoleMenus(row.id), getRoleDepts(row.id),
  ])
  menuGroups.value = groups
  deptOptions.value = flattenDepts(depts.items)
  checkedMenus.value = grantedMenus.items.filter((item) => item.granted).map((item) => item.id)
  // 后端授权集合即回显真源：先落快照再回写树。弹窗首次打开时树实例尚未就绪，
  // 由 @opened → syncTreeChecks 用同一份快照补写，保证回显与实际授权一致。
  grantedKeyIds.value = new Set(checkedMenus.value)
  checkedKeyIds.value = new Set(checkedMenus.value)
  halfCheckedKeyIds.value = new Set()
  scopeForm.dataScope = row.dataScope
  scopeForm.deptIds = grantedDepts.items.filter((item) => item.granted).map((item) => item.id)
  authVisible.value = true
  await nextTick()
  applyGrantedKeys([...grantedKeyIds.value])
}

const submitAuth = async (): Promise<void> => {
  if (!authTarget.value) return
  if (scopeForm.dataScope === 'CUSTOM' && !scopeForm.deptIds.length) {
    authTab.value = 'scope'
    ElMessage.warning(t("请选择指定部门"))
    return
  }
  saving.value = true
  try {
    // el-tree 内置级联：勾选含全选节点，半选父目录需一并提交避免漏授权；负数分组节点过滤。
    const menuIds = [
      ...(menuTreeRef.value?.getCheckedKeys() || []),
      ...(menuTreeRef.value?.getHalfCheckedKeys() || []),
    ].filter((id) => id > 0)
    await assignRoleMenus(authTarget.value.id, menuIds)
    await updateRole(authTarget.value.id, {dataScope: scopeForm.dataScope})
    await assignRoleDepts(
        authTarget.value.id,
        scopeForm.dataScope === 'CUSTOM' ? scopeForm.deptIds : [],
    )
    // 当前账号使用该角色时，同步刷新身份并让菜单/路由立即按新授权重建。
    const affected = Boolean(authTarget.value)
        && (auth.user?.roles.includes(authTarget.value!.roleCode)
            || auth.user?.role === authTarget.value!.roleCode)
    if (affected) {
      // 仅当前账号持有该角色时才刷新身份，无关角色的授权保存不再多打一次 /api/auth/me。
      await auth.refreshMe()
      auth.invalidateMenus()
      invalidateConsoleRoutes(router)
      await syncConsoleRoutes(router, auth.user)
    }
    ElMessage.success(t("授权已保存"))
    authVisible.value = false
    await onLoad(page, search)
  } catch (error) {
    ElMessage.error((error as Error).message)
  } finally {
    saving.value = false
  }
}
</script>

<style scoped>
/* ⚖️ Element Plus 组件深度覆盖：归属树取消默认样式、跟随主题——
   全部颜色走主题 CSS 变量（--el-* / --nf-*），深浅色主题自动适配。 */
.scope-tree :deep(.el-tree-node) {
  background: transparent;
}

.scope-tree :deep(.el-tree-node__content) {
  height: 34px;
  margin-bottom: 2px;
  border-radius: 8px;
  background-color: transparent;
  transition: background-color 0.2s ease;
}

.scope-tree :deep(.el-tree-node__content:hover) {
  background-color: var(--el-fill-color-light);
}

/* highlight-current 的选中背景：主色浅底跟随主题；文字主色由模板类控制。 */
.scope-tree :deep(.el-tree-node.is-current > .el-tree-node__content) {
  background-color: var(--el-color-primary-light-9);
}

/* 展开箭头弱化为占位色，融入卡片背景。 */
.scope-tree :deep(.el-tree-node__expand-icon) {
  font-size: 12px;
  color: var(--el-text-color-placeholder);
}

.scope-tree :deep(.el-tree-node__expand-icon:not(.is-leaf)) {
  transition: transform 0.2s ease, color 0.2s ease;
}

.scope-tree :deep(.el-tree-node__content:hover .el-tree-node__expand-icon:not(.is-leaf)) {
  color: var(--el-text-color-secondary);
}
</style>
