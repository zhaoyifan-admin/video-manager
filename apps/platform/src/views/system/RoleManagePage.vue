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
      <template #menu="{ row }">
        <el-button v-permission="'system:role:assign'" link type="primary" @click="openAuth(row as SystemRole)">{{ t("分配权限") }}</el-button>
      </template>
    </tvue-crud>

    <!-- 分配权限：菜单与按钮 + 数据权限，一个入口两个 Tab -->
    <el-dialog
      v-model="authVisible"
      :title="`${t('分配权限 · ')}${authTarget?.roleName || ''}`"
      width="720px"
      @opened="syncTreeChecks"
    >
      <el-tabs v-model="authTab" @tab-change="syncTreeChecks">
        <el-tab-pane :label="t('菜单与按钮')" name="menus">
          <div class="mb-2 text-xs text-[var(--el-text-color-secondary)]">
            {{ t('勾选菜单会同时勾选其下按钮，按钮也可单独调整') }}
          </div>
          <el-tree
            ref="menuTreeRef"
            :data="grantMenuTree"
            show-checkbox
            check-strictly
            node-key="id"
            :props="{ label: 'label', children: 'children' }"
            class="max-h-[340px] overflow-auto"
            @check-change="handleCheckChange"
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
  listCustomers, listDepartments, listMenus, listRoles, listSubsystems, updateRole,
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

/** 归属客户选项：平台模板(0)与客户表共用统一展示名，避免同义异名。 */
const customerOptions = ref<CustomerChoice[]>([])

const option = reactive<Record<string, unknown>>({
  card: true, border: false, stripe: true, index: true,searchSpan: 6,
  column: [
    { label: t("归属客户"), prop: 'customerId', type: 'select', dicData: [], props: { label: 'name', value: 'id' }, search: true, span: 12, minWidth: 120, editDisabled: true, rules: [{ required: true, message: t('请选择归属客户'), trigger: 'change' }] },
    { label: t("归属系统"), prop: 'subCode', type: 'select', dicData: [], props: { label: 'name', value: 'code' }, span: 12, minWidth: 120, editDisabled: true, rules: [{ required: true, message: t('请选择归属系统'), trigger: 'change' }] },
    { label: t("角色编码"), prop: 'roleCode', search: true, editDisabled: true, width: 130 },
    { label: t("角色名称"), prop: 'roleName', search: true, span: 12 },
    {
      label: t("数据范围"), prop: 'dataScope', type: 'select', dicData: scopeOptions,
      props: { label: 'label', value: 'value' }, span: 12, display: false,
    },
    { label: t("排序"), prop: 'sortNo', type: 'number', span: 12, hide: true },
    { label: t("用户数"), prop: 'userCount', display: false, width: 90 },
    { label: t("状态"), prop: 'enabled', type: 'switch', span: 12, value: true },
    { label: t("内置"), prop: 'builtIn', editDisabled: true, width: 80 },
    { label: t("备注"), prop: 'remark', type:'textarea', span: 24 },
  ],
})

/** 客户选项统一回填表格字典；客户列表接口不可用时仍保留平台归属选项。 */
const applyCustomerChoices = (customers: Array<{ id: number; name: string }>): void => {
  // 客户方管理员不能管理模板角色（后端 _resolve_customer_id 会拒绝 0），故不暴露该选项。
  customerOptions.value = asCustomerChoices(
    customers, t, auth.user?.customerId === 1,
  )
  const column = (option.column as Array<Record<string, unknown>>)
    .find((item) => item.prop === 'customerId')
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

/**
 * 归属系统选项：主系统 + 各已启用子系统。
 * 客户自建角色挂到子系统（如「天津大学管理员」归属智慧校园平台）后，
 * 由该子系统的超级管理员在子系统内维护，主系统列表不再展示。
 */
const loadSubsystemOptions = async (): Promise<void> => {
  const items = [{ code: 'main', name: t('主系统') }]
  try {
    const result = await listSubsystems({ pageNum: 1, pageSize: 50 })
    result.items
      .filter((item) => item.enabled)
      .forEach((item) => items.push({ code: item.code, name: item.name }))
  } catch {
    // 无 system:subsystem:list 权限时仅保留主系统，归属校验由后端兜底。
  }
  const column = (option.column as Array<Record<string, unknown>>)
    .find((item) => item.prop === 'subCode')
  if (column) column.dicData = items
}
void loadSubsystemOptions()

const fetchRows = async (paged: { currentPage: number; pageSize: number }, params: Record<string, unknown>, done?: () => void): Promise<void> => {
  if (paged) { page.currentPage = paged.currentPage; page.pageSize = paged.pageSize }
  try {
    const result = await listRoles({
      page: page.currentPage, pageSize: page.pageSize,
      keyword: queryValue(params, 'keyword', 'roleCode', 'roleName'),
      customerId: params?.customerId,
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

const menuTree = ref<MenuItem[]>([])
const checkedMenus = ref<number[]>([])
const menuTreeRef = ref<{
  getCheckedKeys: () => number[]
  getHalfCheckedKeys: () => number[]
  setCheckedKeys: (keys: number[], leafOnly?: boolean) => void
} | null>(null)
const grantMenuTree = computed(() => buildGrantTree(menuTree.value))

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

// setCheckedKeys 也会触发 check-change，手动级联期间需屏蔽，避免递归。
let suppressCascade = false

/**
 * check-strictly 下元素树不会自动联动，这里对非按钮节点显式级联：
 * 勾选菜单/目录时全选其后代，取消时同步取消；按钮仍可单独勾选或取消。
 */
const handleCheckChange = (node: GrantTreeNode, checked: boolean): void => {
  if (suppressCascade || node.type === 'BUTTON') return
  const ids = descendantIds(node)
  if (!ids.length) return
  suppressCascade = true
  const keys = new Set(menuTreeRef.value?.getCheckedKeys() || [])
  ids.forEach((id) => (checked ? keys.add(id) : keys.delete(id)))
  menuTreeRef.value?.setCheckedKeys([...keys], false)
  void nextTick().then(() => { suppressCascade = false })
}

/** 弹窗每次打开或切换 Tab 都回写当前勾选，避免复用上一次的残留状态。 */
const syncTreeChecks = async (): Promise<void> => {
  await nextTick()
  suppressCascade = true
  menuTreeRef.value?.setCheckedKeys(checkedMenus.value, false)
  await nextTick()
  suppressCascade = false
}

const openAuth = async (row: SystemRole): Promise<void> => {
  authTarget.value = row
  authTab.value = 'menus'
  // 菜单树按角色归属系统切片：子系统角色只能授权本系统菜单。
  const subCode = row.subCode || 'main'
  const [menus, depts, grantedMenus, grantedDepts] = await Promise.all([
    listMenus(subCode), listDepartments(), getRoleMenus(row.id), getRoleDepts(row.id),
  ])
  menuTree.value = menus.items
  deptOptions.value = flattenDepts(depts.items)
  checkedMenus.value = grantedMenus.items.filter((item) => item.granted).map((item) => item.id)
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
    const menuIds = [
      ...(menuTreeRef.value?.getCheckedKeys() || []),
      ...(menuTreeRef.value?.getHalfCheckedKeys() || []),
    ]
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
