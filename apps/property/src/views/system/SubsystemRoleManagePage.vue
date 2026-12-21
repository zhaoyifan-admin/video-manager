<script setup lang="ts">
import { computed, nextTick, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import axios from 'axios'
import { ElMessage } from 'element-plus'
import { Lock, User } from '@element-plus/icons-vue'
import { PROPERTY_API_BASE, type ApiResult } from '@video-manager/shared'
import { useCrudSearch } from '@/utils/crud'
import { useAuthStore } from '@/stores/auth'
import { invalidatePropertyRoutes, syncPropertyRoutes } from '@/router/dynamic'

const { t } = useI18n()
const router = useRouter()
const auth = useAuthStore()

interface RoleItem {
  id: number
  roleCode: string
  roleName: string
  dataScope: string
  sortNo: number
  enabled: boolean
  builtIn: boolean
  /** 主系统下派角色（created_scope='main'），不属于本系统内部。 */
  fromMain: boolean
  remark: string
  userCount: number
}
interface MenuNode {
  id: number
  title: string
  type: string
  permission: string
  children?: MenuNode[]
}
interface GrantedMenu {
  id: number
  title: string
  type: string
  parentId: number
  permission: string
  granted: boolean
}

const http = axios.create({ baseURL: PROPERTY_API_BASE, timeout: 15000, withCredentials: true })
const roles = ref<RoleItem[]>([])
const search = reactive<Record<string, unknown>>({})
const loading = ref(false)
const error = ref('')
const dialogOpen = ref(false)
const editing = ref<RoleItem | null>(null)
const form = ref({ roleCode: '', roleName: '', sortNo: 0, enabled: true, remark: '' })

/** 授权树节点：按钮并入所属菜单作为子节点，标签附权限码。 */
interface GrantTreeNode {
  id: number
  label: string
  type: string
  children: GrantTreeNode[]
}

const assignOpen = ref(false)
const assignRole = ref<RoleItem | null>(null)
const assignTab = ref('menus')
const saving = ref(false)
const menuLoading = ref(false)
const grantTree = ref<GrantTreeNode[]>([])
/** 已授权节点 id 快照（打开弹窗时来自后端，后续随勾选实时刷新）。 */
const checkedKeyIds = ref<Set<number>>(new Set())
/** 数据范围表单值与打开时的原值（用于判断是否需要提交）。 */
const scopeForm = reactive<{ dataScope: string }>({ dataScope: 'SELF' })
const scopeOrigin = ref('SELF')

const scopeText: Record<string, string> = {
  ALL: t('全部数据'), DEPT_TREE: t('本部门及下级'), DEPT: t('本部门'),
  CUSTOM: t('自定义'), SELF: t('仅本人'),
}
const scopeOptions = Object.entries(scopeText).map(([value, label]) => ({ value, label }))

/** 数据范围字典：交给 tvue-crud 内置 dicData 做值→文案映射。 */
const scopeDic = Object.entries(scopeText).map(([value, label]) => ({ value, label }))

/** 角色列表：tvue-crud 只读 + 自定义操作列（分配菜单/编辑/删除）。
 *  查询条件走 crud 内置搜索区：keyword 为后端跨列模糊匹配参数，用 hide:true 虚拟搜索列承接。 */
const roleOption = {
  addBtn: false,
  editBtn: false,
  delBtn: false,
  menu: true,
  menuWidth: 230,
  searchMenuSpan: 6,
  column: [
    { label: t('关键字'), prop: 'keyword', hide: true, search: true, searchPlaceholder: t('角色编码 / 名称') },
    { label: t('角色编码'), prop: 'roleCode', width: 160 },
    { label: t('角色名称'), prop: 'roleName', minWidth: 140 },
    { label: t('数据范围'), prop: 'dataScope', width: 130, dicData: scopeDic },
    { label: t('用户数'), prop: 'userCount', width: 90 },
    { label: t('内置'), prop: 'builtIn', width: 80 },
  ],
}

async function load(): Promise<void> {
  loading.value = true
  error.value = ''
  try {
    const keyword = String(search.keyword || '').trim()
    const res = await http.get<ApiResult<{ items: RoleItem[] }>>('/system-admin/roles', {
      params: keyword ? { keyword } : {},
    })
    if (res.data.code !== 0) throw new Error(res.data.msg || t('加载失败'))
    roles.value = res.data.data?.items || []
  } catch (e) {
    error.value = (e as Error).message || t('加载失败')
  } finally {
    loading.value = false
  }
}

// 首载/刷新统一走 crud 的 @on-load；搜索走内置搜索区（search-change/search-reset），done 由 useCrudSearch 内部必调。
const { onLoad, onSearchChange, onSearchReset } = useCrudSearch(load, undefined, search)

function openCreate(): void {
  editing.value = null
  form.value = { roleCode: '', roleName: '', sortNo: 0, enabled: true, remark: '' }
  dialogOpen.value = true
}

function openEdit(row: RoleItem): void {
  if (row.builtIn) return
  editing.value = row
  form.value = {
    roleCode: row.roleCode, roleName: row.roleName,
    sortNo: row.sortNo, enabled: row.enabled, remark: row.remark,
  }
  dialogOpen.value = true
}

async function save(): Promise<void> {
  try {
    const res = editing.value
      ? await http.put<ApiResult<unknown>>(`/system-admin/roles/${editing.value.id}`, form.value)
      : await http.post<ApiResult<unknown>>('/system-admin/roles', form.value)
    if (res.data.code !== 0) throw new Error(res.data.msg || t('保存失败'))
    dialogOpen.value = false
    await load()
  } catch (e) {
    error.value = (e as Error).message || t('保存失败')
  }
}

async function remove(row: RoleItem): Promise<void> {
  try {
    const res = await http.delete<ApiResult<unknown>>(`/system-admin/roles/${row.id}`)
    if (res.data.code !== 0) throw new Error(res.data.msg || t('删除失败'))
    await load()
  } catch (e) {
    error.value = (e as Error).message || t('删除失败')
  }
}

// ---------------- 分配权限（菜单与按钮 + 数据权限，与主系统同构） ----------------

const menuTreeRef = ref<{
  getCheckedKeys: () => Array<number | string>
  getHalfCheckedKeys: () => Array<number | string>
  setCheckedKeys: (keys: number[], leafOnly?: boolean) => void
  setChecked: (key: number, checked: boolean, deep?: boolean) => void
} | null>(null)

/** 把平铺授权列表重组为树；按钮行（parentId 指向菜单）自然并入所属菜单。 */
function buildGrantTree(items: GrantedMenu[]): GrantTreeNode[] {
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
    // 父节点不存在的行（孤儿菜单：父菜单已下线删除）不进入授权树，
    // 否则会作为无归属的根节点渲染成「按钮 · xxx」。
    else if (!item.parentId) roots.push(node)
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

async function openAssign(row: RoleItem): Promise<void> {
  assignRole.value = row
  assignTab.value = 'menus'
  scopeForm.dataScope = String(row.dataScope || 'SELF').toUpperCase()
  scopeOrigin.value = scopeForm.dataScope
  menuLoading.value = true
  assignOpen.value = true
  try {
    const res = await http.get<ApiResult<{ items: GrantedMenu[] }>>(`/system-admin/roles/${row.id}/menus`)
    if (res.data.code !== 0) throw new Error(res.data.msg || t('加载失败'))
    const items = res.data.data?.items || []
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
    error.value = (e as Error).message || t('加载失败')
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
    const res = await http.put<ApiResult<unknown>>(`/system-admin/roles/${role.id}/menus`, { menuIds })
    if (res.data.code !== 0) throw new Error(res.data.msg || t('保存失败'))

    // 数据范围：变更且非内置角色时才提交（内置角色由主系统维护）。
    if (scopeForm.dataScope !== scopeOrigin.value && !role.builtIn) {
      try {
        const scopeRes = await http.put<ApiResult<unknown>>(`/system-admin/roles/${role.id}`, {
          roleCode: role.roleCode,
          roleName: role.roleName,
          dataScope: scopeForm.dataScope,
          sortNo: role.sortNo,
          enabled: role.enabled,
          remark: role.remark,
        })
        if (scopeRes.data.code !== 0) throw new Error(scopeRes.data.msg || t('保存失败'))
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
      invalidatePropertyRoutes(router)
      await syncPropertyRoutes(router, auth.user)
    }
    ElMessage.success(t('授权已保存'))
    assignOpen.value = false
  } catch (e) {
    error.value = (e as Error).message || t('保存失败')
  } finally {
    saving.value = false
  }
}

// 首载由 crud @on-load 触发，无需 onMounted
</script>

<template>
  <section class="space-y-4">
    <div class="flex items-center justify-between">
      <div>
        <h2 class="text-lg font-medium">{{ t('角色管理') }}</h2>
        <p class="mt-1 text-xs text-[#757575]">{{ t('仅管理本系统角色；账号由主系统统一建立。') }}</p>
      </div>
      <el-button type="primary" @click="openCreate">{{ t('新增角色') }}</el-button>
    </div>
    <el-alert v-if="error" type="error" :closable="false" @close="error = ''">{{ error }}</el-alert>

    <tvue-crud
      v-loading="loading"
      :option="roleOption"
      :data="roles"
      v-model:search="search"
      @on-load="onLoad"
      @search-change="onSearchChange"
      @search-reset="onSearchReset"
      @refresh-change="onLoad"
    >
      <template #builtIn="{ row }">
        <!-- 内置 = 本系统内部角色（预置/自建）；主系统下派（fromMain）不属于本系统内部，显示否。 -->
        <el-tag size="small" :type="row.fromMain ? 'info' : 'success'" effect="plain">
          {{ !row.fromMain ? t('是') : t('否') }}
        </el-tag>
      </template>
      <template #menu="{ row }">
        <el-button link type="primary" @click="openAssign(row)">{{ t('分配权限') }}</el-button>
        <el-button v-if="!row.builtIn" link type="primary" @click="openEdit(row)">{{ t('编辑') }}</el-button>
        <el-button v-if="!row.builtIn" link type="danger" @click="remove(row)">{{ t('删除') }}</el-button>
      </template>
    </tvue-crud>

    <el-dialog v-model="dialogOpen" :title="editing ? t('编辑角色') : t('新增角色')" width="480px">
      <el-form :model="form" label-width="90px">
        <el-form-item :label="t('角色编码')">
          <el-input v-model="form.roleCode" :disabled="!!editing" :placeholder="t('如 teacher')" />
        </el-form-item>
        <el-form-item :label="t('角色名称')">
          <el-input v-model="form.roleName" />
        </el-form-item>
        <el-form-item :label="t('排序')">
          <el-input-number v-model="form.sortNo" :min="0" :max="9999" />
        </el-form-item>
        <el-form-item :label="t('备注')">
          <el-input v-model="form.remark" type="textarea" :rows="2" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogOpen = false">{{ t('取消') }}</el-button>
        <el-button type="primary" @click="save">{{ t('保存') }}</el-button>
      </template>
    </el-dialog>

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
              <el-radio-group v-model="scopeForm.dataScope" class="flex flex-wrap gap-2">
                <el-radio-button v-for="item in scopeOptions" :key="item.value" :value="item.value">
                  {{ item.label }}
                </el-radio-button>
              </el-radio-group>
            </div>
          </div>
        </el-tab-pane>
      </el-tabs>
      <template #footer>
        <el-button @click="assignOpen = false">{{ t('取消') }}</el-button>
        <el-button type="primary" :loading="saving" @click="saveAssign">{{ t('保存') }}</el-button>
      </template>
    </el-dialog>
  </section>
</template>
