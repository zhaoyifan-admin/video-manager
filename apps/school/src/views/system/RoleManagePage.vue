<template>
  <!-- 页面形态对齐主系统角色管理：console-page 外壳 + tvue-crud 内置增删改、
       内置搜索区、内置分页、内置刷新；子系统特有动作（分配权限）留在操作列。 -->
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
      @refresh-change="onLoad"
      @row-save="onSave"
      @row-update="onUpdate"
      @row-del="onDelete"
    >
      <template #builtIn="{ row }">
        <!-- 内置 = 本系统内部角色（预置/自建）；主系统下派（fromMain）不属于本系统内部，显示否。 -->
        <el-tag size="small" :type="row.fromMain ? 'info' : 'success'" effect="plain">
          {{ !row.fromMain ? t('是') : t('否') }}
        </el-tag>
      </template>
      <template #enabled="{ row }">
        <el-tag size="small" :type="row.enabled ? 'success' : 'info'">
          {{ row.enabled ? t('启用') : t('停用') }}
        </el-tag>
      </template>
      <template #menu="{ row }">
        <el-button
          v-permission="'school:system:role:assign'"
          link
          type="primary"
          :disabled="row.fromMain"
          :title="row.fromMain ? t('该角色由主系统下发，请在主系统调整授权') : ''"
          @click="openAssign(row)"
        >
          {{ t('分配权限') }}
        </el-button>
      </template>
    </tvue-crud>

    <!-- 分配权限：菜单与按钮 + 数据权限，一个入口两个 Tab（与主系统同构） -->
    <el-dialog
      v-model="assignOpen"
      :title="`${t('分配权限 · ')}${assignRole?.roleName || ''}`"
      width="720px"
      @opened="syncTreeChecks"
    >
      <el-tabs v-model="assignTab" @tab-change="syncTreeChecks">
        <el-tab-pane :label="t('菜单与按钮')" name="menus">
          <div class="mb-2 flex items-center justify-between gap-2">
            <div class="text-xs text-[var(--el-text-color-secondary)]">
              {{ t('勾选菜单会同时勾选其下按钮，按钮也可单独调整') }}
            </div>
            <el-button
              v-permission="'school:system:role:assign'"
              size="small"
              class="!ml-0"
              :type="allChecked ? 'primary' : undefined"
              :plain="!allChecked"
              @click="toggleAllMenus"
            >{{ allChecked ? t('取消全部') : t('全部') }}</el-button>
          </div>
          <el-tree
            ref="menuTreeRef"
            v-loading="menuLoading"
            :data="grantTree"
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
              <span>{{ t('角色信息') }}</span>
            </div>
            <div class="flex items-center gap-6 text-sm">
              <div class="flex items-center gap-2">
                <span class="text-[var(--el-text-color-secondary)]">{{ t('角色标识') }}</span>
                <el-tag size="small">{{ assignRole?.roleCode }}</el-tag>
              </div>
              <div class="flex items-center gap-2">
                <span class="text-[var(--el-text-color-secondary)]">{{ t('角色名称') }}</span>
                <el-tag size="small" type="success">{{ assignRole?.roleName }}</el-tag>
              </div>
            </div>
          </div>

          <div class="mt-4 rounded-lg bg-[var(--el-fill-color-lighter)] px-4 py-3">
            <div class="mb-3 flex items-center gap-2 text-sm font-medium">
              <el-icon>
                <Lock/>
              </el-icon>
              <span>{{ t('数据权限配置') }}</span>
            </div>
            <div class="flex flex-wrap items-center gap-x-2 gap-y-2">
              <span class="w-20 shrink-0 text-sm text-[var(--el-text-color-secondary)]">
                <span class="text-[var(--el-color-danger)]">*</span> {{ t('权限类型') }}
              </span>
              <el-radio-group
                v-model="scopeForm.dataScope"
                class="flex flex-wrap gap-2"
                :disabled="scopeReadonly"
              >
                <el-radio-button v-for="item in scopeOptions" :key="item.value" :value="item.value">
                  {{ t(item.label) }}
                </el-radio-button>
              </el-radio-group>
            </div>
            <div v-if="scopeReadonly" class="mt-2 text-xs text-[var(--el-text-color-secondary)]">
              {{ t('内置角色的数据范围由主系统维护，此处仅可查看。') }}
            </div>
          </div>
        </el-tab-pane>
      </el-tabs>
      <template #footer>
        <el-button @click="assignOpen = false">{{ t('取消') }}</el-button>
        <el-button type="primary" :loading="saving" @click="saveAssign">{{ t('保存') }}</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Lock, User } from '@element-plus/icons-vue'
import {
  assignSchoolRoleMenus,
  createSchoolRole,
  deleteSchoolRole,
  fetchSchoolRoleMenus,
  fetchSchoolRolesPage,
  updateSchoolRole,
  type SchoolMenuNode,
  type SchoolRole,
} from '@/api'
import { queryValue, useCrudSearch } from '@/utils/crud'
import { crudPermission, hasPermission } from '@/utils/permission'
import { useAuthStore } from '@/stores/auth'
import { invalidateSchoolRoutes, syncSchoolRoutes } from '@/router/dynamic'

const { t } = useI18n()
const router = useRouter()
const auth = useAuthStore()

const data = ref<SchoolRole[]>([])
const search = reactive<Record<string, unknown>>({})
const page = reactive({ currentPage: 1, pageSize: 10, total: 0 })

/**
 * 校园数据范围口径：与 backend/school/auth.py 的 _SCOPE_MAP 对齐。
 * 平台侧的 DEPT / DEPT_TREE 是同义枚举，落库前统一归一到校园口径。
 */
const SCOPE_OPTIONS = [
  { value: 'ALL', label: '全部数据' },
  { value: 'CAMPUS', label: '本校区' },
  { value: 'ORG_CHILD', label: '本组织及下级' },
  { value: 'ORG', label: '本组织' },
  { value: 'CLASS', label: '本班级' },
  { value: 'TEACH_CLASS', label: '任课班级' },
  { value: 'SELF', label: '仅本人' },
]

/** 平台口径 → 校园口径的同义映射（DEPT_TREE=本组织及下级，DEPT=本组织）。 */
const SCOPE_ALIAS: Record<string, string> = { DEPT_TREE: 'ORG_CHILD', DEPT: 'ORG' }

const normalizeScope = (value: string): string => {
  const code = String(value || '').toUpperCase()
  return SCOPE_ALIAS[code] || code || 'SELF'
}

/** 数据范围字典：交给 tvue-crud 内置 dicData 做值→文案映射。 */
const scopeDic = [
  ...SCOPE_OPTIONS.map((item) => ({ value: item.value, label: t(item.label) })),
  // 平台口径的历史取值：展示时复用校园口径文案（与 SCOPE_ALIAS 同义）。
  { value: 'DEPT_TREE', label: t('本组织及下级') },
  { value: 'DEPT', label: t('本组织') },
  { value: 'CUSTOM', label: t('自定义') },
]

/** 按钮权限码：与 schema_school_system_admin.sql 的 BUTTON 行一致。 */
const buttonPermission = crudPermission({
  addBtn: 'school:system:role:create',
  editBtn: 'school:system:role:update',
  delBtn: 'school:system:role:delete',
})

/** 行级只读：内置角色由主系统维护，子系统侧不可编辑或删除。 */
const permission = (key: string, row?: SchoolRole): boolean => {
  // ⚖️ 主系统下发红线：主系统下发/建立的角色（fromMain）授权由主系统控制，
  // 子系统只读——与后端 _role_writable 口径一致。
  if ((key === 'editBtn' || key === 'delBtn') && (row?.builtIn || row?.fromMain)) return false
  return buttonPermission(key)
}

const option = reactive<Record<string, unknown>>({
  card: true, border: false, stripe: true, index: true, selection: false,
  searchMenuSpan: 6, menuWidth: 245, dialogWidth: '480px',
  column: [
    {
      label: t('角色编码'), prop: 'roleCode', search: true, width: 170, editDisabled: true,
      rules: [
        { required: true, message: t('请输入角色编码'), trigger: 'blur' },
        {
          validator: (_rule: unknown, value: string, callback: (error?: Error) => void) => {
            const text = String(value || '')
            if (!/^[a-zA-Z0-9_-]{2,64}$/.test(text)) {
              return callback(new Error(t('角色编码为 2-64 位字母、数字、下划线或短横线')))
            }
            callback()
          },
          trigger: 'blur',
        },
      ],
    },
    {
      label: t('角色名称'), prop: 'roleName', search: true, span: 12,
      rules: [{ required: true, message: t('请输入角色名称'), trigger: 'blur' }],
    },
    {
      // 数据范围不在角色表单内编辑，统一由「分配权限 → 数据权限」维护（与主系统一致）。
      label: t('数据范围'), prop: 'dataScope', type: 'select', dicData: scopeDic,
      props: { label: 'label', value: 'value' }, span: 12, display: false,
    },
    { label: t('排序'), prop: 'sortNo', type: 'number', span: 12, display: false },
    { label: t('状态'), prop: 'enabled', type: 'switch', span: 12, value: true },
    { label: t('用户数'), prop: 'userCount', width: 90 },
    { label: t('内置'), prop: 'builtIn', width: 80 },
    { label: t('备注'), prop: 'remark', type: 'textarea', span: 24 },
  ],
})

const fetchRows = async (
  paged: { currentPage: number; pageSize: number },
  params: Record<string, unknown>,
  done?: () => void,
): Promise<void> => {
  if (paged) {
    page.currentPage = paged.currentPage
    page.pageSize = paged.pageSize
  }
  try {
    const result = await fetchSchoolRolesPage({
      page: page.currentPage,
      pageSize: page.pageSize,
      keyword: queryValue(params, 'keyword', 'roleCode', 'roleName'),
    })
    data.value = result.items || []
    page.total = result.total || 0
  } catch (error) {
    ElMessage.error((error as Error).message || t('加载失败'))
  } finally {
    done?.()
  }
}

const { onLoad, onSearchChange, onSearchReset } = useCrudSearch(fetchRows, page, search)

/** 角色载荷：只提交后端白名单字段（角色编码 / 名称 / 数据范围 / 排序 / 状态 / 备注）。 */
type RoleForm = Partial<SchoolRole> & { id?: number }

const buildPayload = (form: RoleForm): Record<string, unknown> => ({
  roleCode: form.roleCode,
  roleName: form.roleName,
  dataScope: form.dataScope,
  sortNo: form.sortNo,
  enabled: form.enabled,
  remark: form.remark,
})

const onSave = async (
  form: RoleForm,
  done: () => void,
  loading?: () => void,
): Promise<void> => {
  try {
    await createSchoolRole(buildPayload(form))
    ElMessage.success(t('角色已创建'))
    done()
    await onLoad(page, search)
  } catch (error) {
    ElMessage.error((error as Error).message || t('保存失败'))
    loading?.()
  }
}

const onUpdate = async (
  form: RoleForm & { id: number },
  _index: number,
  done: () => void,
  loading?: () => void,
): Promise<void> => {
  try {
    await updateSchoolRole(form.id, buildPayload(form))
    ElMessage.success(t('角色已更新'))
    done?.()
    await onLoad(page, search)
  } catch (error) {
    ElMessage.error((error as Error).message || t('保存失败'))
    loading?.()
  }
}

const onDelete = async (
  row: SchoolRole,
  _index: number,
  done: () => void,
): Promise<void> => {
  try {
    await ElMessageBox.confirm(
      `${t('确认删除角色「')}${row.roleName}${t('」？')}`,
      t('提示'),
      { type: 'warning' },
    )
  } catch {
    return
  }
  try {
    await deleteSchoolRole(row.id)
    ElMessage.success(t('角色已删除'))
    done?.()
    await onLoad(page, search)
  } catch (error) {
    ElMessage.error((error as Error).message || t('删除失败'))
  }
}

// ---------------- 分配权限（菜单与按钮 + 数据权限） ----------------

/** 授权树节点：按钮并入所属菜单作为子节点，标签附权限码。 */
interface GrantTreeNode {
  id: number
  label: string
  type: string
  children: GrantTreeNode[]
}

const assignOpen = ref(false)
const assignRole = ref<SchoolRole | null>(null)
const assignTab = ref('menus')
const saving = ref(false)
const menuLoading = ref(false)

const grantTree = ref<GrantTreeNode[]>([])
/** 已授权节点 id 快照（打开弹窗时来自后端，后续随勾选实时刷新）。 */
const checkedKeyIds = ref<Set<number>>(new Set())
/** 数据范围表单值与打开时的原值（用于判断是否需要提交）。 */
const scopeForm = reactive<{ dataScope: string }>({ dataScope: 'SELF' })
const scopeOrigin = ref('SELF')

const scopeOptions = SCOPE_OPTIONS
/** 内置角色的数据范围由主系统维护，子系统侧只读。 */
const scopeReadonly = computed(() => Boolean(assignRole.value?.builtIn))

const menuTreeRef = ref<{
  getCheckedKeys: () => Array<number | string>
  getHalfCheckedKeys: () => Array<number | string>
  setCheckedKeys: (keys: number[], leafOnly?: boolean) => void
  setChecked: (key: number, checked: boolean, deep?: boolean) => void
} | null>(null)

/** 把平铺授权列表重组为树；按钮行（parentId 指向菜单）自然并入所属菜单。 */
function buildGrantTree(items: SchoolMenuNode[]): GrantTreeNode[] {
  const nodes = new Map<number, GrantTreeNode>()
  items.forEach((item) => {
    nodes.set(item.id, {
      id: item.id,
      label: item.type === 'BUTTON'
        ? `${t('按钮')} · ${item.title}${item.permission ? ` · ${item.permission}` : ''}`
        : item.title,
      type: item.type,
      children: [],
    })
  })
  const roots: GrantTreeNode[] = []
  items.forEach((item) => {
    const node = nodes.get(item.id)
    if (!node) return
    const parent = nodes.get(item.parentId || 0)
    if (parent && parent.id !== node.id) parent.children.push(node)
    else if (!item.parentId) roots.push(node)
    // 父节点不存在的行（孤儿菜单：父菜单已下线删除）不进入授权树，
    // 否则会作为无归属的根节点渲染成「按钮 · xxx」。
  })
  return roots
}

/** 树内全部真实节点 id。 */
const allRealIds = computed(() => {
  const ids: number[] = []
  const walk = (nodes: GrantTreeNode[]): void =>
    nodes.forEach((node) => {
      ids.push(node.id)
      walk(node.children)
    })
  walk(grantTree.value)
  return ids
})

/** 叶子节点 id：授权回写的最小粒度（按钮），父级由 el-tree 内置级联推导。 */
const leafIds = computed(() => {
  const ids = new Set<number>()
  const walk = (nodes: GrantTreeNode[]): void =>
    nodes.forEach((node) => (node.children.length ? walk(node.children) : ids.add(node.id)))
  walk(grantTree.value)
  return ids
})

/** 节点层级深度：授权回写时按由深到浅置位，避免父级被子级重新派生掉。 */
const nodeDepthMap = computed(() => {
  const depths = new Map<number, number>()
  const walk = (nodes: GrantTreeNode[], depth: number): void =>
    nodes.forEach((node) => {
      depths.set(node.id, depth)
      walk(node.children, depth + 1)
    })
  walk(grantTree.value, 0)
  return depths
})

/** 全选态：所有真实节点均已勾选。 */
const allChecked = computed(() =>
  allRealIds.value.length > 0 && allRealIds.value.every((id) => checkedKeyIds.value.has(id)),
)

/** 半选节点：父级已授权但子级未全授权，保存时必须一并提交。 */
const halfCheckedKeyIds = ref<Set<number>>(new Set())

/** 当前角色的后端授权集合（回显真源，与 sys_role_menu 一致）。 */
const grantedKeyIds = ref<Set<number>>(new Set())

/** 程序化回写进行中：期间忽略 check-change，避免快照被中间态污染。 */
let applying = false

/** 勾选快照：每次 check-change 后从树实例读取，与树状态天然一致。 */
const refreshCheckedState = (): void => {
  if (applying) return
  const tree = menuTreeRef.value
  if (!tree) return
  checkedKeyIds.value = new Set(tree.getCheckedKeys().map(Number))
  halfCheckedKeyIds.value = new Set(tree.getHalfCheckedKeys().map(Number))
}

/**
 * 回写授权集合到树，结果与后端授权集合严格对应。
 *
 * ⚖️ el-tree 的父级勾选态由子级派生（reInitChecked）：
 *   1) 先只回写叶子授权 —— 父级随之派生为全选/半选，符合「勾选菜单会同时勾选其下按钮」；
 *   2) 「已授权但子树全部未授权」的父级（如目录已授权、子菜单未授权）派生态为未勾选，
 *      需显式置位，否则回显会丢掉这条授权；
 *   3) 显式置位按层级由深到浅，避免后续子级变化把父级重新派生掉。
 */
const applyGrantedKeys = (ids: number[]): void => {
  const tree = menuTreeRef.value
  if (!tree) return
  const granted = new Set(ids)
  applying = true
  try {
    tree.setCheckedKeys([...granted].filter((id) => leafIds.value.has(id)), false)
    const derived = new Set(
      [...tree.getCheckedKeys(), ...tree.getHalfCheckedKeys()].map(Number),
    )
    const explicit = [...granted]
      .filter((id) => !leafIds.value.has(id) && !derived.has(id))
      .sort((a, b) => (nodeDepthMap.value.get(b) ?? 0) - (nodeDepthMap.value.get(a) ?? 0))
    explicit.forEach((id) => tree.setChecked(id, true, false))
  } finally {
    applying = false
  }
  void nextTick().then(refreshCheckedState)
}

/** 全选 / 取消全选。 */
const toggleAllMenus = (): void => {
  const tree = menuTreeRef.value
  if (!tree) return
  applying = true
  try {
    tree.setCheckedKeys(allChecked.value ? [] : [...allRealIds.value], false)
  } finally {
    applying = false
  }
  void nextTick().then(refreshCheckedState)
}

/** 弹窗打开或切换 Tab 后按自维护集合回写树；不覆盖用户已产生的勾选。 */
const syncTreeChecks = async (): Promise<void> => {
  await nextTick()
  applyGrantedKeys([...checkedKeyIds.value, ...halfCheckedKeyIds.value])
}

async function openAssign(row: SchoolRole): Promise<void> {
  assignRole.value = row
  assignTab.value = 'menus'
  scopeForm.dataScope = normalizeScope(row.dataScope)
  scopeOrigin.value = scopeForm.dataScope
  menuLoading.value = true
  assignOpen.value = true
  try {
    const items = await fetchSchoolRoleMenus(row.id)
    grantTree.value = buildGrantTree(items)
    // 后端授权集合即回显真源：先落快照再回写树。弹窗首次打开时树实例尚未就绪，
    // 由 @opened → syncTreeChecks 用同一份快照补写，保证回显与实际授权一致。
    const granted = items.filter((i) => i.granted).map((i) => i.id)
    grantedKeyIds.value = new Set(granted)
    checkedKeyIds.value = new Set(granted)
    halfCheckedKeyIds.value = new Set()
    await nextTick()
    applyGrantedKeys([...grantedKeyIds.value])
  } catch (e) {
    ElMessage.error((e as Error).message || t('加载失败'))
  } finally {
    menuLoading.value = false
  }
}

async function saveAssign(): Promise<void> {
  const role = assignRole.value
  if (!role) return
  saving.value = true
  try {
    // el-tree 内置级联：勾选含全选节点，半选父目录需一并提交避免漏授权。
    const tree = menuTreeRef.value
    const menuIds = tree
      ? [...tree.getCheckedKeys(), ...tree.getHalfCheckedKeys()].map(Number).filter((id) => id > 0)
      : []
    await assignSchoolRoleMenus(role.id, menuIds)

    // 数据范围：变更且可编辑时才提交（内置角色与主系统登记角色不可在子系统改）。
    const scopeChanged = scopeForm.dataScope !== scopeOrigin.value
    if (scopeChanged && !role.builtIn && hasPermission('school:system:role:update')) {
      try {
        await updateSchoolRole(role.id, {
          roleCode: role.roleCode,
          roleName: role.roleName,
          dataScope: scopeForm.dataScope,
          sortNo: role.sortNo,
          enabled: role.enabled,
          remark: role.remark,
        })
      } catch (e) {
        ElMessage.warning((e as Error).message || t('数据范围保存失败'))
      }
    }

    // 当前账号使用该角色时，同步刷新身份并让菜单/路由立即按新授权重建。
    const affected =
      auth.user?.roles?.includes(role.roleCode) || auth.user?.role === role.roleCode
    if (affected) {
      await auth.refreshMe()
      auth.invalidateMenus()
      invalidateSchoolRoutes(router)
      await syncSchoolRoutes(router, auth.user)
    }
    ElMessage.success(t('授权已保存'))
    assignOpen.value = false
    await onLoad(page, search)
  } catch (e) {
    ElMessage.error((e as Error).message || t('保存失败'))
  } finally {
    saving.value = false
  }
}
</script>
