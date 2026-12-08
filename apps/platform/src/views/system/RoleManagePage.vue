<template>
  <div class="console-page">
    <!-- 左树 + 右表：树按「客户 → 归属系统」两级组织，节点计数与列表口径一致 -->
    <div class="flex h-full min-h-0 gap-2">
      <aside class="flex w-56 shrink-0 flex-col overflow-hidden rounded-lg bg-[var(--nf-bg-card)]">
        <div class="flex items-center justify-between px-3 py-2">
          <span class="text-sm font-medium text-[var(--nf-text-primary)]">{{ t("归属范围") }}</span>
          <el-button
            v-if="scopeSelection.customerId"
            link
            type="primary"
            size="small"
            @click="clearScope"
          >{{ t("清除") }}</el-button>
        </div>
        <el-tree
          ref="scopeTreeRef"
          :data="scopeTree"
          node-key="key"
          :props="{ label: 'label', children: 'children' }"
          :expand-on-click-node="false"
          highlight-current
          default-expand-all
          class="min-h-0 flex-1 overflow-auto px-1 pb-2"
          @node-click="onScopeNodeClick"
        >
          <template #default="{ data }">
            <span class="flex w-full items-center justify-between gap-2 pr-1">
              <span class="truncate">{{ data.label }}</span>
              <span class="text-xs text-[var(--nf-text-muted)]">{{ data.roleCount }}</span>
            </span>
          </template>
        </el-tree>
      </aside>

      <section class="min-w-0 flex-1">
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
          <template #menu="{ row }">
            <el-button v-permission="'system:role:assign'" link type="primary" @click="openAuth(row as SystemRole)">{{ t("分配权限") }}</el-button>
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
            >{{ allChecked ? t('取消全部') : t('全部') }}</el-button>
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
              <el-icon><User /></el-icon><span>{{ t("角色信息") }}</span>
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
              <el-icon><Lock /></el-icon><span>{{ t("数据权限配置") }}</span>
            </div>
            <div class="flex flex-wrap items-center gap-x-2 gap-y-2">
              <span class="w-20 shrink-0 text-sm text-[var(--el-text-color-secondary)]">
                <span class="text-[var(--el-color-danger)]">*</span> {{ t("权限类型") }}
              </span>
              <el-radio-group v-model="scopeForm.dataScope" class="flex flex-wrap gap-2">
                <el-radio-button v-for="item in scopeCards" :key="item.value" :value="item.value">
                  <el-icon class="mr-1"><component :is="item.icon" /></el-icon>{{ t(item.label) }}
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
                <el-option v-for="dept in deptOptions" :key="dept.id" :label="dept.label" :value="dept.id" />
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
import { localizedMenu, t } from '@/locales'
import { queryValue, useCrudSearch } from '@/utils/crud'
import { asCustomerChoices, type CustomerChoice } from '@/utils/customer'
import { computed, nextTick, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  OfficeBuilding, User, Lock, DataAnalysis, UserFilled,
} from '@element-plus/icons-vue'
import { useLocaleStore } from '../../stores/locale'
import { crudPermission } from '../../utils/permission'
import { useAuthStore } from '../../stores/auth'
import { invalidateConsoleRoutes, syncConsoleRoutes } from '../../router/dynamic'
import {
  assignRoleDepts, assignRoleMenus, createRole, deleteRole, getRoleDepts, getRoleMenus,
  listCustomerSubscriptions, listCustomers, listDepartments, listMenus, listRoleScopeTree,
  listRoles, updateRole,
  type DeptItem, type MenuItem, type SystemRole,
} from '../../api'

const data = ref<SystemRole[]>([])
const search = reactive<Record<string, unknown>>({})
const page = reactive({ currentPage: 1, pageSize: 10, total: 0 })
const permission = crudPermission({
  addBtn: 'system:role:create',
  editBtn: 'system:role:update',
  delBtn: 'system:role:delete',
})

type ScopeValue = SystemRole['dataScope']

const scopeOptions = [
  { label: t("全部数据"), value: 'ALL' },
  { label: t("本部门"), value: 'DEPT' },
  { label: t("本部门及下级"), value: 'DEPT_TREE' },
  { label: t("仅本人"), value: 'SELF' },
  { label: t("自定义部门"), value: 'CUSTOM' },
]

/** 数据权限的五种权限类型并列按钮。 */
const scopeCards: Array<{ label: string; value: ScopeValue; icon: unknown }> = [
  { label: t("全部数据权限"), value: 'ALL', icon: DataAnalysis },
  { label: t("指定部门权限"), value: 'CUSTOM', icon: OfficeBuilding },
  { label: t("本部门数据权限"), value: 'DEPT', icon: UserFilled },
  { label: t("本部门及以下"), value: 'DEPT_TREE', icon: OfficeBuilding },
  { label: t("仅本人数据权限"), value: 'SELF', icon: User },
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
  card: true, border: false, stripe: true, index: true, searchSpan: 6, searchMenuSpan: 24,
  column: [
    {
      // 归属客户随归属系统联动（tvue form 内置 cascader 机制）：
      // 客户变化时按该客户订阅刷新归属系统字典，子字段值自动清空重选。
      // 搜索区不再重复这两列——筛选已由左侧归属树承担，避免两处真源冲突。
      label: t("归属客户"), prop: 'customerId', type: 'select', cascader: ['subCode'],
      dicData: [], searchDicData: [], props: { label: 'name', value: 'id' },
      span: 12, minWidth: 120,
      rules: [{ required: true, message: t('请选择归属客户'), trigger: 'change' }],
    },
    {
      // 字典走客户订阅接口：{{customerId}} 由 tvue cascader 从表单取值替换。
      label: t("归属系统"), prop: 'subCode', type: 'select',
      dicUrl: '/api/system/customers/{{customerId}}/subsystems',
      dicFormatter: (res: { data?: { items?: Array<{ subCode: string; subName: string; enabled: boolean }> } }) => {
        const items = res?.data?.items || []
        const list = [{ code: 'main', name: t('主系统') }]
        items.filter((item) => item.enabled)
          .forEach((item) => list.push({ code: item.subCode, name: item.subName }))
        return list
      },
      dicData: [], searchDicData: [], props: { label: 'name', value: 'code' },
      span: 12, minWidth: 120,
      placeholder: t('请先选择归属客户'),
      rules: [{ required: true, message: t('请选择归属系统'), trigger: 'change' }],
    },
    { label: t("角色编码"), prop: 'roleCode', search: true, editDisabled: true, width: 130 },
    { label: t("角色名称"), prop: 'roleName', search: true, span: 12 },
    {
      label: t("数据范围"), prop: 'dataScope', type: 'select', dicData: scopeOptions,
      props: { label: 'label', value: 'value' }, span: 12, display: false,
    },
    { label: t("排序"), prop: 'sortNo', type: 'number', span: 12, hide: true },
    { label: t("用户数"), prop: 'userCount', display: false, width: 90 },
    { label: t("状态"), prop: 'enabled', type: 'switch', span: 12, value: true },
    { label: t("内置"), prop: 'builtIn', width: 80 },
    { label: t("备注"), prop: 'remark', type:'textarea', span: 24 },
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
    const result = await listCustomers({ pageNum: 1, pageSize: 200, status: 1 })
    applyCustomerChoices(result.items)
  } catch {
    // 无 system:customer:list 权限时仅保留平台归属选项，后端按操作者归属兜底。
    applyCustomerChoices([])
  }
}
void loadCustomers()

// ===== 左侧归属树：客户 → 归属系统，两级结构 =====

/** 树节点：客户节点带 children（系统），系统节点为叶子。 */
interface ScopeTreeNode {
  key: string
  label: string
  customerId: number
  subCode?: string
  roleCount: number
  children?: ScopeTreeNode[]
}

const scopeTree = ref<ScopeTreeNode[]>([])
const scopeTreeRef = ref<{ setCurrentKey: (key: string | null) => void } | null>(null)

/**
 * 树的选中态：客户节点选中表示「该客户全部系统」，系统节点选中表示精确到系统。
 * 单独保存而非塞进 v-model:search，因为 useCrudSearch 的 onSearchChange 会用
 * 表单值整体替换 search 对象，树选中必须在加载时另行合并。
 */
const scopeSelection = reactive<{ customerId: number | null; subCode: string | null }>({
  customerId: null,
  subCode: null,
})

const loadScopeTree = async (): Promise<void> => {
  try {
    const result = await listRoleScopeTree()
    scopeTree.value = result.items.map((customer) => ({
      key: `c-${customer.customerId}`,
      label: customer.customerName,
      customerId: customer.customerId,
      roleCount: customer.roleCount,
      children: customer.children.map((system) => ({
        key: `c-${customer.customerId}-s-${system.subCode}`,
        label: system.subName,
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

/** 点击树节点：更新选中态并重新加载右侧列表。 */
const onScopeNodeClick = async (node: ScopeTreeNode): Promise<void> => {
  scopeSelection.customerId = node.customerId
  scopeSelection.subCode = node.subCode ?? null
  page.currentPage = 1
  await onLoad(page, search)
}

/** 清除归属筛选：回到全量列表。 */
const clearScope = async (): Promise<void> => {
  scopeSelection.customerId = null
  scopeSelection.subCode = null
  scopeTreeRef.value?.setCurrentKey(null)
  page.currentPage = 1
  await onLoad(page, search)
}

const fetchRows = async (paged: { currentPage: number; pageSize: number }, params: Record<string, unknown>, done?: () => void): Promise<void> => {
  if (paged) { page.currentPage = paged.currentPage; page.pageSize = paged.pageSize }
  try {
    // 归属筛选以左侧树选中态为准（与搜索表单不重复），keyword 仍来自搜索表单。
    const result = await listRoles({
      page: page.currentPage, pageSize: page.pageSize,
      keyword: queryValue(params, 'keyword', 'roleCode', 'roleName'),
      customerId: scopeSelection.customerId ?? undefined,
      subCode: scopeSelection.subCode ?? undefined,
    })
    data.value = result.items
    page.total = result.total
  } finally { done?.() }
}

const { onLoad, onSearchChange, onSearchReset } = useCrudSearch(fetchRows, page, search)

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
    const { id, ...payload } = form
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
    await ElMessageBox.confirm(`${t('确认删除角色「')}${row.roleName}」？`, t("提示"), { type: 'warning' })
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
} | null>(null)

/** 授权菜单按系统分组：主系统 + 该客户订阅启用的子系统。 */
interface MenuGroup { code: string; name: string; menus: MenuItem[] }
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
    { id: item.id, label: `${'　'.repeat(depth)}${item.name}` },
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
const refreshCheckedState = (): void => {
  checkedKeyIds.value = new Set(menuTreeRef.value?.getCheckedKeys() || [])
}
const allChecked = computed(() =>
  allRealMenuIds.value.length > 0
  && allRealMenuIds.value.every((id) => checkedKeyIds.value.has(id)),
)

/** 以指定集合回写树（只设叶子，父级由内置级联自动补齐），随后刷新快照。 */
const applyCheckedKeys = (leafKeys: number[]): void => {
  menuTreeRef.value?.setCheckedKeys(leafKeys, false)
  void nextTick().then(refreshCheckedState)
}

/** 全选 / 取消全选：全选设全部真实节点（父级级联后代），已全选时清空。 */
const selectAllMenus = (): void => {
  applyCheckedKeys(allChecked.value ? [] : [...allRealMenuIds.value])
}

/** 弹窗打开或切换 Tab 后按自维护集合回写树；不覆盖用户已产生的勾选。 */
const syncTreeChecks = async (): Promise<void> => {
  await nextTick()
  menuTreeRef.value?.setCheckedKeys(
    [...checkedKeyIds.value].filter((id) => leafMenuIds.value.has(id)), false,
  )
  void nextTick().then(refreshCheckedState)
}

const openAuth = async (row: SystemRole): Promise<void> => {
  authTarget.value = row
  authTab.value = 'menus'
  // 分组授权树：主系统 + 该客户订阅启用的子系统，按系统分组拉取菜单；
  // 订阅接口不可用时仅主系统，保存仍由后端按订阅白名单校验。
  const groups: MenuGroup[] = [{ code: 'main', name: t('主系统'), menus: [] }]
  try {
    const subsResult = await listCustomerSubscriptions(row.customerId)
    subsResult.items
      .filter((item) => item.enabled && item.globalEnabled)
      .forEach((item) => groups.push({ code: item.subCode, name: item.subName, menus: [] }))
  } catch { /* 仅保留主系统 */ }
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
  checkedKeyIds.value = new Set(checkedMenus.value)
  scopeForm.dataScope = row.dataScope
  scopeForm.deptIds = grantedDepts.items.filter((item) => item.granted).map((item) => item.id)
  authVisible.value = true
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
    await updateRole(authTarget.value.id, { dataScope: scopeForm.dataScope })
    await assignRoleDepts(
      authTarget.value.id,
      scopeForm.dataScope === 'CUSTOM' ? scopeForm.deptIds : [],
    )
    // 当前账号使用该角色时，同步刷新身份并让菜单/路由立即按新授权重建。
    const affected = Boolean(authTarget.value)
      && (auth.user?.roles.includes(authTarget.value!.roleCode)
        || auth.user?.role === authTarget.value!.roleCode)
    await auth.refreshMe()
    if (affected) {
      auth.invalidateMenus()
      invalidateConsoleRoutes(router)
      await syncConsoleRoutes(router, auth.user)
    }
    ElMessage.success(t("授权已保存"))
    authVisible.value = false
    await onLoad(page, search)
  } catch (error) { ElMessage.error((error as Error).message) }
  finally { saving.value = false }
}
</script>
