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
        <el-button v-if="can(['system:subscription:list', 'system:subscription:assign'])" link type="primary" @click="openSubscriptions(row as CustomerItem)">
          {{ t('子系统订阅') }}
        </el-button>
        <el-button v-if="can('system:customer:auth:view')" link type="primary" @click="openAuth(row as CustomerItem)">
          {{ t('权限配置') }}
        </el-button>
      </template>
      <template #status="{ row }">
        <el-tag :type="(row as CustomerItem).status ? 'success' : 'info'" size="small">
          {{ (row as CustomerItem).status ? t('启用') : t('停用') }}
        </el-tag>
      </template>
    </tvue-crud>

    <el-dialog v-model="subVisible" :title="subscriptionTitle" width="680px">
      <!-- 常驻上下文条：明确当前配置属于哪个客户的哪个功能 -->
      <div class="mb-4 flex flex-wrap items-center gap-2 rounded-lg bg-[var(--el-fill-color-lighter)] px-4 py-3 text-sm">
        <span class="text-[var(--el-text-color-secondary)]">{{ t('当前位置') }}</span>
        <span class="text-[var(--el-text-color-placeholder)]">/</span>
        <span>{{ t('客户与授权') }}</span>
        <span class="text-[var(--el-text-color-placeholder)]">/</span>
        <span>{{ target?.name }}</span>
        <span class="text-[var(--el-text-color-placeholder)]">/</span>
        <span class="font-medium">{{ t('子系统订阅') }}</span>
      </div>

      <div v-loading="subLoading" class="space-y-2">
        <div
          v-for="item in subscriptions"
          :key="item.subCode"
          class="flex items-center gap-3 rounded-lg border border-[var(--el-border-color-lighter)] px-4 py-3"
        >
          <el-checkbox v-model="item.subscribed" :disabled="!item.globalEnabled" />
          <div class="min-w-0 flex-1">
            <div class="flex flex-wrap items-center gap-2">
              <span class="font-medium">{{ item.subName }}</span>
              <el-tag v-if="!item.globalEnabled" size="small" type="info">{{ t('系统已停用') }}</el-tag>
              <el-tag v-if="item.expired" size="small" type="warning">{{ t('已过期') }}</el-tag>
            </div>
            <div class="text-xs text-[var(--el-text-color-secondary)]">
              {{ item.subCode }} · {{ item.path || t('无跳转地址') }}
            </div>
          </div>
          <template v-if="item.subscribed">
            <el-switch v-model="item.enabled" :disabled="!item.globalEnabled" />
            <el-date-picker
              v-model="item.expiresAt"
              type="datetime"
              value-format="YYYY-MM-DD HH:mm:ss"
              :placeholder="t('长期有效')"
              clearable
              class="!w-[210px]"
            />
          </template>
        </div>
        <el-empty v-if="!subscriptions.length && !subLoading" :description="t('暂无子系统')" />
      </div>

      <template #footer>
        <el-button @click="subVisible = false">{{ t('取消') }}</el-button>
        <el-button v-if="can('system:subscription:assign')" type="primary" :loading="saving" :disabled="!subscriptions.length" @click="saveSubscriptions">
          {{ t('保存订阅') }}
        </el-button>
      </template>
    </el-dialog>

    <!-- 权限配置：客户 → 子系统 → 角色 → 菜单树，三级钻取 -->
    <el-dialog v-model="authVisible" :title="`${t('权限配置 · ')}${target?.name || ''}`" width="1000px" top="4vh">
      <!-- 常驻上下文条：明确当前配置属于哪个客户的哪个角色 -->
      <div class="mb-4 flex flex-wrap items-center gap-2 rounded-lg bg-[var(--el-fill-color-lighter)] px-4 py-3 text-sm">
        <span class="text-[var(--el-text-color-secondary)]">{{ t('当前位置') }}</span>
        <span class="text-[var(--el-text-color-placeholder)]">/</span>
        <span>{{ t('客户与授权') }}</span>
        <span class="text-[var(--el-text-color-placeholder)]">/</span>
        <span>{{ target?.name }}</span>
        <span class="text-[var(--el-text-color-placeholder)]">/</span>
        <span>{{ t('权限配置') }}</span>
        <template v-if="activeRole">
          <span class="text-[var(--el-text-color-placeholder)]">/</span>
          <span class="font-medium text-[var(--el-color-primary)]">{{ activeRole.name }}</span>
        </template>
      </div>

      <el-tabs v-model="authTab" @tab-change="onAuthTabChange">
        <el-tab-pane :label="t('菜单与按钮')" name="menus">
          <div v-loading="authLoading" class="flex min-h-[420px] gap-4">
        <!-- 第一级：已添加到本客户的角色（平台超级管理员 + 本客户自建） -->
        <div class="w-[168px] shrink-0">
          <div class="mb-2 flex items-center justify-between gap-1 px-1">
            <span class="text-xs font-medium text-[var(--el-text-color-secondary)]">
              {{ t('角色') }} · {{ authRoles.length }}
            </span>
            <el-button v-if="can('system:customer:auth:save')" link type="primary" size="small"
              class="!h-5 !p-0" :icon="Plus" :title="t('添加角色')" @click="openRoleDialog" />
          </div>
          <div class="space-y-1">
            <div v-for="role in authRoles" :key="role.id" role="button" tabindex="0"
              class="flex w-full cursor-pointer items-center justify-between gap-1 rounded-lg px-3 py-2 text-left text-sm transition-colors"
              :class="role.id === activeRoleId
                ? 'bg-[var(--el-color-primary-light-9)] text-[var(--el-color-primary)]'
                : 'hover:bg-[var(--el-fill-color-light)]'"
              @click="selectRole(role)" @keydown.enter="selectRole(role)">
              <span class="truncate">{{ role.name }}</span>
              <span class="flex shrink-0 items-center gap-1">
                <el-tag :type="role.roleKind === 'own' ? 'success' : 'info'" size="small">
                  {{ role.roleKind === 'own' ? t('自建') : t('模板') }}
                </el-tag>
                <el-button v-if="can('system:customer:auth:save')" link size="small"
                  class="!ml-0 !h-5 !p-0" :title="t('移除角色')" @click.stop="confirmRemoveRole(role)">
                  <el-icon><Delete /></el-icon>
                </el-button>
              </span>
            </div>
            <el-empty v-if="!authRoles.length && !authLoading" :description="t('暂无角色')" :image-size="56" />
          </div>
        </div>

        <!-- 第二级：菜单与按钮按「主系统 + 订阅系统」分组显示，与角色管理页分组授权树同口径 -->
        <div class="min-w-0 flex-1 border-l border-[var(--el-border-color-lighter)] pl-4">
          <div class="mb-2 flex items-center justify-between gap-2">
            <span class="text-xs font-medium text-[var(--el-text-color-secondary)]">{{ t('菜单与按钮') }}</span>
            <span class="flex items-center gap-2">
              <span v-if="activeRole" class="text-xs text-[var(--el-text-color-placeholder)]">
                {{ activeRole.code }}
              </span>
              <el-button v-if="permissionTree.length && can('system:customer:auth:save')" link
                :type="allChecked ? 'primary' : undefined" size="small" @click="selectAllMenus">
                {{ allChecked ? t('取消全部') : t('全部') }}
              </el-button>
            </span>
          </div>
          <el-tree v-if="permissionTree.length" ref="authTreeRef" :data="permissionTree" show-checkbox node-key="id" :props="{ label: 'label', children: 'children' }" class="max-h-[360px] overflow-auto" @check-change="refreshAuthCheckedState">
            <template #default="{ data }">
              <span class="flex min-w-0 items-center gap-2">
                <span class="truncate">{{ data.label }}</span>
                <el-tag v-if="data.type === 'BUTTON'" size="small" type="info">{{ t('按钮') }}</el-tag>
                <span v-if="data.permission" class="truncate text-xs text-[var(--el-text-color-placeholder)]">
                  {{ data.permission }}
                </span>
              </span>
            </template>
          </el-tree>
          <el-empty v-else :description="authTreeEmptyText" :image-size="70" />
        </div>
          </div>
        </el-tab-pane>

        <!-- 数据权限：属于角色本身，不随子系统切片切换；与菜单授权一次保存。 -->
        <el-tab-pane :label="t('数据权限')" name="scope">
          <div v-if="activeRole" v-loading="scopeLoading" class="min-h-[420px]">
            <div class="rounded-lg bg-[var(--el-fill-color-lighter)] px-4 py-3">
              <div class="mb-2 flex items-center gap-2 text-sm font-medium">
                <el-icon><User /></el-icon><span>{{ t('角色信息') }}</span>
              </div>
              <div class="flex flex-wrap items-center gap-x-6 gap-y-2 text-sm">
                <div class="flex items-center gap-2">
                  <span class="text-[var(--el-text-color-secondary)]">{{ t('角色标识') }}</span>
                  <el-tag size="small">{{ activeRole.code }}</el-tag>
                </div>
                <div class="flex items-center gap-2">
                  <span class="text-[var(--el-text-color-secondary)]">{{ t('角色名称') }}</span>
                  <el-tag size="small" type="success">{{ activeRole.name }}</el-tag>
                </div>
                <div class="flex items-center gap-2">
                  <span class="text-[var(--el-text-color-secondary)]">{{ t('客户') }}</span>
                  <el-tag size="small" type="warning">{{ target?.name }}</el-tag>
                </div>
              </div>
            </div>

            <div class="mt-4 rounded-lg bg-[var(--el-fill-color-lighter)] px-4 py-3">
              <div class="mb-3 flex items-center gap-2 text-sm font-medium">
                <el-icon><Lock /></el-icon><span>{{ t('数据权限配置') }}</span>
              </div>
              <div class="flex flex-wrap items-center gap-x-2 gap-y-2">
                <span class="w-20 shrink-0 text-sm text-[var(--el-text-color-secondary)]">
                  <span class="text-[var(--el-color-danger)]">*</span> {{ t('权限类型') }}
                </span>
                <el-radio-group v-model="scopeForm.dataScope" class="flex flex-wrap gap-2">
                  <el-radio-button v-for="item in scopeCards" :key="item.value" :value="item.value">
                    <el-icon class="mr-1"><component :is="item.icon" /></el-icon>{{ t(item.label) }}
                  </el-radio-button>
                </el-radio-group>
              </div>
              <div v-if="scopeForm.dataScope === 'CUSTOM'" class="mt-3 flex items-center gap-2">
                <span class="w-20 shrink-0 text-sm text-[var(--el-text-color-secondary)]">
                  <span class="text-[var(--el-color-danger)]">*</span> {{ t('指定部门') }}
                </span>
                <el-select v-model="scopeForm.deptIds" multiple collapse-tags collapse-tags-tooltip filterable clearable :placeholder="t('请选择部门')" class="flex-1">
                  <el-option v-for="dept in deptOptions" :key="dept.id" :label="dept.label" :value="dept.id" />
                </el-select>
              </div>
            </div>
          </div>
          <el-empty v-else :description="t('请先选择角色')" :image-size="70" />
        </el-tab-pane>
      </el-tabs>

      <!-- 保存预览：把「谁在哪个客户的哪个系统改了哪个功能」提前展示 -->
      <div v-if="preview" class="mt-4 rounded-lg border border-[var(--el-border-color-lighter)] bg-[var(--el-fill-color-lighter)] px-4 py-3 text-sm">
        <div class="mb-2 font-medium">{{ t('本次保存将记录') }}</div>
        <div class="flex flex-wrap gap-x-6 gap-y-1 text-xs text-[var(--el-text-color-secondary)]">
          <span>{{ t('模块') }}: <code>{{ preview.audit.module }}</code></span>
          <span>{{ t('客户') }}: <code>{{ preview.audit.customerId }}</code></span>
          <span>{{ t('子系统') }}: <code>{{ preview.audit.subCode }}</code></span>
          <span>{{ t('功能码') }}: <code>{{ preview.audit.permissionCode }}</code></span>
        </div>
        <div class="mt-2 text-xs text-[var(--el-text-color-secondary)]">
          {{ t('新增') }} {{ preview.added.length }} · {{ t('移除') }} {{ preview.removed.length }}
          · {{ t('未变') }} {{ preview.unchangedCount }}
          · {{ t('数据范围') }}: <code>{{ scopeForm.dataScope }}</code>
        </div>
        <div v-if="preview.added.length" class="mt-1 text-xs text-[var(--el-color-success)]">
          + {{ preview.added.map((item) => item.title).join('、') }}
        </div>
        <div v-if="preview.removed.length" class="mt-1 text-xs text-[var(--el-color-danger)]">
          - {{ preview.removed.map((item) => item.title).join('、') }}
        </div>
        <div v-if="preview.warnings.length" class="mt-1 text-xs text-[var(--el-color-warning)]">
          {{ preview.warnings.join('；') }}
        </div>
      </div>

      <template #footer>
        <el-button @click="authVisible = false">{{ t('取消') }}</el-button>
        <el-button :loading="previewing" :disabled="!canSave" @click="runPreview">
          {{ t('保存预览') }}
        </el-button>
        <el-button v-if="can('system:customer:auth:save')" type="primary" :loading="authSaving" :disabled="!canSave" @click="saveAuth">
          {{ t('保存权限') }}
        </el-button>
      </template>
    </el-dialog>

    <!-- 角色添加：从平台超级管理员 + 本客户自建角色中选取，不在此新建角色 -->
    <el-dialog v-model="roleDialogVisible" :title="t('添加角色')" width="460px" append-to-body destroy-on-close>
      <el-select v-model="roleForm.roleId" filterable class="w-full" :placeholder="t('请选择角色')">
        <el-option v-for="item in availableRoles" :key="item.id"
          :label="`${item.name}（${item.code} · ${item.roleKind === 'own' ? t('自建') : t('模板')}）`"
          :value="item.id" />
      </el-select>
      <div class="mt-2 text-xs text-[var(--el-text-color-secondary)]">
        {{ t('添加后该客户即可在各子系统内使用此角色，角色本身不会被修改') }}
      </div>
      <el-empty v-if="!availableRoles.length" :description="t('可选角色已全部添加')" :image-size="48" />
      <template #footer>
        <el-button @click="roleDialogVisible = false">{{ t('取消') }}</el-button>
        <el-button type="primary" :loading="roleSubmitting" @click="submitRole">{{ t('确定') }}</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  DataAnalysis, Delete, Lock, OfficeBuilding, Plus, User, UserFilled,
} from '@element-plus/icons-vue'
import { t } from '@/locales'
import {can, crudPermission} from '@/utils/permission'
import { queryValue, useCrudSearch } from '@/utils/crud'
import {
  addCustomerRole,
  assignCustomerSubscriptions,
  createCustomer,
  deleteCustomer,
  getCustomerPermissions,
  getCustomerRoleScope,
  listAvailableCustomerRoles,
  listCustomerRoles,
  listCustomers,
  listRoles,
  previewCustomerAuth,
  removeCustomerRole,
  saveCustomerPermissions,
  saveCustomerRoleScope,
  updateCustomer,
  type AvailableCustomerRole,
  type CustomerAuditPreview,
  type CustomerItem,
  type CustomerPermissionNode,
  type CustomerRole,
  type CustomerSubscription,
  type DeptItem,
} from '@/api'
import { useRegistryStore } from '@/stores/registry'

// 公共资源缓存实例：客户/订阅写操作后定向失效，供角色/用户管理等页面复用。
const registryStore = useRegistryStore()

const data = ref<CustomerItem[]>([])
const search = reactive<Record<string, unknown>>({})
const page = reactive({ currentPage: 1, pageSize: 10, total: 0 })
const permission = crudPermission({
  addBtn: 'system:customer:create',
  editBtn: 'system:customer:update',
  delBtn: 'system:customer:delete',
})

const statusOptions = [
  { label: t('启用'), value: 1 },
  { label: t('停用'), value: 0 },
]

// 新增客户时可选的"初始化角色"：仅平台超级管理员（登记引入唯一允许的内置角色，
// 其余角色须客户建成后归属本客户自建）。
const templateRoleOptions = ref<Array<{ id: number; name: string }>>([])
const loadTemplateRoles = async (): Promise<void> => {
  try {
    const result = await listRoles({ pageSize: 200 })
    templateRoleOptions.value = result.items
      .filter((item) => item.enabled && item.roleCode === 'admin')
      .map((item) => ({ id: item.id, name: `${item.roleName}（${item.roleCode}）` }))
    const column = (option.column as Array<Record<string, unknown>>)
      .find((item) => item.prop === 'roleIds')
    if (column) column.dicData = templateRoleOptions.value
  } catch {
    // 无角色列表权限时初始化角色选项为空，客户建成后仍可在授权台补充。
  }
}

const option = reactive<Record<string, unknown>>({
  card: true,
  border: false,
  stripe: true,
  menuWidth: 320,
  index: true,
  searchSpan: 6,
  column: [
    {
      label: t('客户编码'), prop: 'code', search: true, width: 140, editDisabled: true,
      rules: [{ required: true, message: t('请输入客户编码'), trigger: 'blur' }],
    },
    {
      label: t('客户名称'), prop: 'name', search: true, span: 12,
      rules: [{ required: true, message: t('请输入客户名称'), trigger: 'blur' }],
    },
    { label: t('简称'), prop: 'shortName', span: 12, width: 100 },
    { label: t('联系人'), prop: 'contactName', span: 12, width: 100 },
    { label: t('联系电话'), prop: 'contactPhone', span: 12, width: 140 },
    {
      label: t('初始化角色'), prop: 'roleIds', type: 'select', multiple: true, dicData: [],
      props: { label: 'name', value: 'id' }, span: 24, editDisplay: false, viewDisplay: false,
      tip: t('从平台内置模板勾选该客户可用的角色，建好后仍可在授权台补充'),
    },
    {
      label: t('状态'), prop: 'status', type: 'select', dicData: statusOptions,
      span: 12, width: 90, value: 1,
    },
    { label: t('已订阅系统'), prop: 'subsystemCount', width: 110, addDisplay: false, editDisplay: false },
    { label: t('账号数'), prop: 'userCount', width: 90, addDisplay: false, editDisplay: false },
    { label: t('备注'), prop: 'remark', type: 'textarea', span: 24, hide: true },
  ],
})
void loadTemplateRoles()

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
    const result = await listCustomers({
      pageNum: page.currentPage,
      pageSize: page.pageSize,
      keyword: queryValue(params, 'keyword', 'code', 'name'),
    })
    data.value = result.items
    page.total = result.total
  } finally {
    done?.()
  }
}

const { onLoad, onSearchChange, onSearchReset } = useCrudSearch(fetchRows, page, search)

const onSave = async (
  form: Record<string, unknown>,
  done: () => void,
  loading?: () => void,
): Promise<void> => {
  try {
    await createCustomer(form)
    registryStore.invalidate('customer-options')
    ElMessage.success(t('客户已创建'))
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
    await updateCustomer(id, payload)
    registryStore.invalidate('customer-options')
    ElMessage.success(t('客户已更新'))
    done?.()
    await onLoad(page, search)
  } catch (error) {
    ElMessage.error((error as Error).message)
    loading?.()
  }
}

const onDelete = async (row: CustomerItem, index: number, done: () => void): Promise<void> => {
  try {
    await deleteCustomer(row.id)
    registryStore.invalidate('customer-options')
    registryStore.invalidatePrefix('subscriptions:')
    ElMessage.success(t('客户已删除'))
    done?.()
    await onLoad(page, search)
  } catch (error) {
    ElMessage.error((error as Error).message)
  }
}

const subVisible = ref(false)
const subLoading = ref(false)
const saving = ref(false)
const target = ref<CustomerItem | null>(null)
const subscriptions = ref<CustomerSubscription[]>([])
const subscriptionTitle = computed(() => `${t('子系统订阅 · ')}${target.value?.name || ''}`)

const openSubscriptions = async (row: CustomerItem): Promise<void> => {
  target.value = row
  subVisible.value = true
  subLoading.value = true
  try {
    const result = await registryStore.ensureSubscriptions(row.id)
    // 副本而非直接绑定，避免用户取消时勾选状态污染列表数据源。
    subscriptions.value = (result.items || []).map((item) => ({ ...item }))
  } catch (error) {
    ElMessage.error((error as Error).message)
    subscriptions.value = []
  } finally {
    subLoading.value = false
  }
}

const saveSubscriptions = async (): Promise<void> => {
  if (!target.value) return
  saving.value = true
  try {
    // 只提交勾选行：后端按 items 全量替换，未勾选行不可出现否则会生成停用订阅。
    const items = subscriptions.value
      .filter((item) => item.subscribed)
      .map((item) => ({
        subCode: item.subCode,
        enabled: item.enabled,
        expiresAt: item.expiresAt || null,
        remark: item.remark || '',
      }))
    await assignCustomerSubscriptions(target.value.id, items)
    // 订阅变化影响该客户的订阅缓存与「已启用子系统」全局缓存。
    registryStore.invalidate(`subscriptions:c${target.value.id}`)
    registryStore.invalidate('subsystems-active')
    ElMessage.success(t('订阅已保存'))
    subVisible.value = false
    await onLoad(page, search)
  } catch (error) {
    ElMessage.error((error as Error).message)
  } finally {
    saving.value = false
  }
}

// ===== 权限配置：客户 → 子系统 → 角色 → 菜单树 =====
interface AuthTreeNode {
  id: number
  label: string
  type: 'DIR' | 'MENU' | 'BUTTON'
  permission: string
  children: AuthTreeNode[]
}

interface TreeHandle {
  getCheckedKeys: () => number[]
  getHalfCheckedKeys: () => number[]
  setCheckedKeys: (keys: number[], leafOnly?: boolean) => void
}

type ScopeValue = 'ALL' | 'DEPT' | 'DEPT_TREE' | 'SELF' | 'CUSTOM'

/** 数据权限的五种权限类型并列按钮（与角色管理页保持一致）。 */
const scopeCards: Array<{ label: string; value: ScopeValue; icon: unknown }> = [
  { label: t('全部数据权限'), value: 'ALL', icon: DataAnalysis },
  { label: t('指定部门权限'), value: 'CUSTOM', icon: OfficeBuilding },
  { label: t('本部门数据权限'), value: 'DEPT', icon: UserFilled },
  { label: t('本部门及以下'), value: 'DEPT_TREE', icon: OfficeBuilding },
  { label: t('仅本人数据权限'), value: 'SELF', icon: User },
]

const authVisible = ref(false)
const authTab = ref('menus')
const authLoading = ref(false)
const authSaving = ref(false)
const previewing = ref(false)
const scopeLoading = ref(false)
const scopeForm = reactive<{ dataScope: ScopeValue; deptIds: number[] }>({
  dataScope: 'ALL', deptIds: [],
})
const deptOptions = ref<Array<{ id: number; label: string }>>([])
const authRoles = ref<CustomerRole[]>([])
const authSubscriptions = ref<CustomerSubscription[]>([])
const activeRoleId = ref<number | null>(null)

/** 分组授权树：每组 = 主系统或一个订阅启用的子系统，nodes 为该系统扁平菜单（带 granted）。 */
interface MenuGroup {
  code: string
  name: string
  nodes: CustomerPermissionNode[]
}
const menuGroups = ref<MenuGroup[]>([])
const preview = ref<CustomerAuditPreview | null>(null)
const authTreeRef = ref<TreeHandle | null>(null)

// 角色手动管理：只从主系统角色中选择启用给该客户，不在此新建角色。
const roleDialogVisible = ref(false)
const roleSubmitting = ref(false)
const availableRoles = ref<AvailableCustomerRole[]>([])
const roleForm = reactive<{ roleId: number | null }>({ roleId: null })

// 只展示客户已订阅、启用且全局可用的子系统；已过期的订阅不参与配置。
const configurableSubsystems = computed(() => authSubscriptions.value.filter(
  (item) => item.subscribed && item.enabled && item.globalEnabled && !item.expired,
))
const activeRole = computed(() => authRoles.value.find((item) => item.id === activeRoleId.value) || null)
const canSave = computed(() => Boolean(target.value && activeRoleId.value))
const authTreeEmptyText = computed(() => {
  if (authLoading.value) return t('加载中')
  if (!configurableSubsystems.value.length) return t('请先配置子系统订阅')
  if (!authRoles.value.length) return t('暂无角色')
  if (!activeRole.value) return t('请选择角色')
  return t('暂无菜单')
})

/** 部门下拉选项：按层级缩进展示，下拉里可看出父子关系。 */
const flattenDepts = (items: DeptItem[], depth = 0): Array<{ id: number; label: string }> =>
  items.flatMap((item) => [
    { id: item.id, label: `${'　'.repeat(depth)}${item.name}` },
    ...flattenDepts(item.children || [], depth + 1),
  ])

/** 后端返回扁平菜单（带 parentId），前端按父子关系组装成树。 */
const buildAuthTree = (items: CustomerPermissionNode[]): AuthTreeNode[] => {
  const map = new Map<number, AuthTreeNode>()
  items.forEach((item) => map.set(item.id, {
    id: item.id,
    label: item.title,
    type: item.type,
    permission: item.permission,
    children: [],
  }))
  const roots: AuthTreeNode[] = []
  items.forEach((item) => {
    const node = map.get(item.id)!
    const parent = item.parentId ? map.get(item.parentId) : null
    if (parent) parent.children.push(node)
    else roots.push(node)
  })
  return roots
}

/** 顶层虚拟分组节点（负数 id，仅展示与级联，提交时过滤），组内挂该系统菜单树。 */
const permissionTree = computed(() => menuGroups.value.map((group, index) => ({
  id: -(index + 1),
  label: group.name,
  type: 'DIR' as const,
  permission: '',
  children: buildAuthTree(group.nodes),
})))

const descendantIds = (node: AuthTreeNode): number[] =>
  node.children.flatMap((child) => [child.id, ...descendantIds(child)])

/** 树内全部真实节点 id（排除虚拟分组节点）。 */
const allRealAuthIds = computed(() =>
  permissionTree.value.flatMap((group) => descendantIds(group)),
)

/** 叶子节点 id（无子级）：回写勾选只设叶子，父级由 el-tree 内置级联自动推导。 */
const leafAuthIds = computed(() => {
  const ids = new Set<number>()
  const walk = (nodes: AuthTreeNode[]): void =>
    nodes.forEach((node) => (node.children.length ? walk(node.children) : ids.add(node.id)))
  walk(permissionTree.value)
  return ids
})

/** 勾选快照：每次 check-change 后从树实例读取，按钮态与树天然一致。 */
const checkedAuthIds = ref<Set<number>>(new Set())
const refreshAuthCheckedState = (): void => {
  checkedAuthIds.value = new Set(authTreeRef.value?.getCheckedKeys() || [])
}
const allChecked = computed(() =>
  allRealAuthIds.value.length > 0
  && allRealAuthIds.value.every((id) => checkedAuthIds.value.has(id)),
)

/** 以指定集合回写树（只设叶子，父级由内置级联自动补齐），随后刷新快照。 */
const applyAuthChecked = (leafKeys: number[]): void => {
  authTreeRef.value?.setCheckedKeys(leafKeys, false)
  void nextTick().then(refreshAuthCheckedState)
}

/** 加载切片后按自维护快照回写勾选，避免复用上一次的残留状态。 */
const syncAuthChecks = async (keys: number[]): Promise<void> => {
  await nextTick()
  applyAuthChecked(keys.filter((id) => leafAuthIds.value.has(id)))
}

/** 全选 / 取消全选：全选设全部真实节点（父级级联后代），已全选时清空。 */
const selectAllMenus = (): void => {
  applyAuthChecked(allChecked.value ? [] : [...allRealAuthIds.value])
}

/** 加载分组授权树：主系统 + 订阅启用的子系统并行拉取（切片接口自带 granted 状态）。 */
const loadPermissionSlice = async (): Promise<void> => {
  if (!target.value || !activeRoleId.value) {
    menuGroups.value = []
    preview.value = null
    return
  }
  authLoading.value = true
  preview.value = null
  try {
    const customerId = target.value.id
    const roleId = activeRoleId.value
    // 分组双重收口：① 客户维度——主系统是平台运营方（customerId=1）专属范畴，
    // 其他客户（含其登记的超级管理员）只允许订阅系统菜单，不出现主系统组；
    // ② 角色维度——子系统归属角色（如校务管理员）仅显示其归属系统组。
    const roleSub = activeRole.value?.subCode || 'main'
    const isPlatformCustomer = customerId === 1
    const groups: MenuGroup[] = roleSub === 'main'
      ? [
        ...(isPlatformCustomer ? [{ code: 'main', name: t('主系统'), nodes: [] }] : []),
        ...configurableSubsystems.value.map((item) => ({
          code: item.subCode, name: item.subName, nodes: [],
        })),
      ]
      : configurableSubsystems.value
        .filter((item) => item.subCode === roleSub)
        .map((item) => ({ code: item.subCode, name: item.subName, nodes: [] }))
    await Promise.all(groups.map(async (group) => {
      const result = await getCustomerPermissions(customerId, group.code, roleId)
      group.nodes = result.items || []
    }))
    menuGroups.value = groups
    const granted = groups.flatMap((group) =>
      group.nodes.filter((item) => item.granted).map((item) => item.id))
    await syncAuthChecks(granted)
  } catch (error) {
    ElMessage.error((error as Error).message)
    menuGroups.value = []
  } finally {
    authLoading.value = false
  }
}

/** 数据范围按客户维度读取（模板角色不污染全局定义），切换角色时重新读取。 */
const loadRoleScope = async (roleId: number): Promise<void> => {
  if (!target.value) return
  scopeLoading.value = true
  try {
    const [depts, scopeResult] = await Promise.all([
      registryStore.ensureDepartments(), getCustomerRoleScope(target.value.id, roleId),
    ])
    deptOptions.value = flattenDepts(depts.items || [])
    scopeForm.dataScope = (scopeResult.dataScope || 'ALL') as ScopeValue
    scopeForm.deptIds = scopeResult.deptIds || []
  } catch (error) {
    ElMessage.error((error as Error).message)
  } finally {
    scopeLoading.value = false
  }
}

const selectRole = (role: CustomerRole): void => {
  if (role.id === activeRoleId.value) return
  activeRoleId.value = role.id
  void loadPermissionSlice()
  void loadRoleScope(role.id)
}

/** 切回菜单 tab 时按自维护集合重放勾选，避免 el-tree 重建后丢失选中态。 */
const onAuthTabChange = (name: string | number): void => {
  if (name !== 'menus') return
  void syncAuthChecks([...checkedAuthIds.value])
}

const openAuth = async (row: CustomerItem): Promise<void> => {
  target.value = row
  authVisible.value = true
  authTab.value = 'menus'
  authLoading.value = true
  preview.value = null
  menuGroups.value = []
  scopeForm.dataScope = 'ALL'
  scopeForm.deptIds = []
  deptOptions.value = []
  activeRoleId.value = null
  try {
    const [subs, roles] = await Promise.all([
      registryStore.ensureSubscriptions(row.id),
      listCustomerRoles(row.id),
    ])
    authSubscriptions.value = subs.items || []
    authRoles.value = roles.items || []
    // 默认落到第一个角色，减少一次手动点击；菜单树已按系统分组，无需再选子系统。
    const firstRole = authRoles.value[0]
    if (firstRole) {
      activeRoleId.value = firstRole.id
      await loadRoleScope(firstRole.id)
    }
    if (firstRole) await loadPermissionSlice()
  } catch (error) {
    ElMessage.error((error as Error).message)
  } finally {
    authLoading.value = false
  }
}

/** 增删角色后重建角色列表：优先保留当前选择，失效时落到指定角色或第一项。 */
const reloadRoles = async (preferredId?: number): Promise<void> => {
  if (!target.value) return
  try {
    const result = await listCustomerRoles(target.value.id)
    authRoles.value = result.items || []
    const stillExists = authRoles.value.some((item) => item.id === activeRoleId.value)
    const preferredExists = preferredId && authRoles.value.some((item) => item.id === preferredId)
    const nextId = preferredExists ? preferredId : (stillExists ? activeRoleId.value : (authRoles.value[0]?.id ?? null))
    if (nextId !== activeRoleId.value) {
      activeRoleId.value = nextId
      if (nextId) await loadRoleScope(nextId)
    }
    await loadPermissionSlice()
  } catch (error) {
    ElMessage.error((error as Error).message)
  }
}

const openRoleDialog = async (): Promise<void> => {
  if (!target.value) return
  roleForm.roleId = null
  roleDialogVisible.value = true
  try {
    const result = await listAvailableCustomerRoles(target.value.id)
    availableRoles.value = result.items || []
    if (availableRoles.value.length) roleForm.roleId = availableRoles.value[0].id
  } catch (error) {
    ElMessage.error((error as Error).message)
    availableRoles.value = []
  }
}

const submitRole = async (): Promise<void> => {
  if (!target.value) return
  if (!roleForm.roleId) {
    ElMessage.warning(t('请选择角色'))
    return
  }
  roleSubmitting.value = true
  try {
    const result = await addCustomerRole(target.value.id, roleForm.roleId)
    ElMessage.success(t('角色已添加'))
    roleDialogVisible.value = false
    await reloadRoles(result.id)
  } catch (error) {
    ElMessage.error((error as Error).message)
  } finally {
    roleSubmitting.value = false
  }
}

const confirmRemoveRole = async (role: CustomerRole): Promise<void> => {
  if (!target.value) return
  try {
    await ElMessageBox.confirm(
      t('确认从本客户移除角色「{name}」？仅取消本客户的使用，角色本身会保留。', { name: role.name }),
      t('移除角色'),
      { type: 'warning', confirmButtonText: t('确定'), cancelButtonText: t('取消') },
    )
  } catch {
    return
  }
  try {
    await removeCustomerRole(target.value.id, role.id)
    ElMessage.success(t('角色已移除'))
    if (activeRoleId.value === role.id) activeRoleId.value = null
    await reloadRoles()
  } catch (error) {
    ElMessage.error((error as Error).message)
  }
}

/** 当前选中的真实菜单 id（含半选父目录避免漏授权；负数虚拟分组节点不提交）。 */
const currentMenuIds = (): number[] => [
  ...new Set([
    ...(authTreeRef.value?.getCheckedKeys() || []),
    ...(authTreeRef.value?.getHalfCheckedKeys() || []),
  ]),
].filter((id) => id > 0)

/** 某分组下当前勾选的真实菜单 id（保存/预览按切片调用，需先按组切分）。 */
const checkedIdsInGroup = (group: MenuGroup): number[] => {
  const groupIds = new Set(group.nodes.map((item) => item.id))
  return currentMenuIds().filter((id) => groupIds.has(id))
}

const runPreview = async (): Promise<void> => {
  if (!target.value || !activeRoleId.value || !menuGroups.value.length) return
  previewing.value = true
  try {
    // 分组授权：逐切片预览后在前端合并展示（保存也按同样切片逐个替换）。
    const customerId = target.value.id
    const roleId = activeRoleId.value
    const results = await Promise.all(menuGroups.value.map((group) =>
      previewCustomerAuth(customerId, group.code, roleId, checkedIdsInGroup(group))))
    preview.value = {
      customerId,
      subCode: menuGroups.value.map((group) => group.code).join('、'),
      roleId,
      audit: results[0].audit,
      added: results.flatMap((result) => result.added),
      removed: results.flatMap((result) => result.removed),
      unchangedCount: results.reduce((sum, result) => sum + result.unchangedCount, 0),
      warnings: [...new Set(results.flatMap((result) => result.warnings))],
    }
  } catch (error) {
    ElMessage.error((error as Error).message)
  } finally {
    previewing.value = false
  }
}

const saveAuth = async (): Promise<void> => {
  if (!target.value || !activeRoleId.value) return
  if (scopeForm.dataScope === 'CUSTOM' && !scopeForm.deptIds.length) {
    authTab.value = 'scope'
    ElMessage.warning(t('请选择指定部门'))
    return
  }
  authSaving.value = true
  try {
    // 菜单授权按系统分组逐切片替换（与后端切片保存契约一致）；数据范围按客户维度保存。
    const customerId = target.value.id
    const roleId = activeRoleId.value
    for (const group of menuGroups.value) {
      await saveCustomerPermissions(customerId, group.code, roleId, checkedIdsInGroup(group))
    }
    await saveCustomerRoleScope(
      customerId, roleId, scopeForm.dataScope,
      scopeForm.dataScope === 'CUSTOM' ? scopeForm.deptIds : [],
    )
    ElMessage.success(t('授权已保存'))
    // 保存替换了全部分组切片，重新加载可让勾选状态与后端一致。
    await loadPermissionSlice()
    await loadRoleScope(roleId)
  } catch (error) {
    ElMessage.error((error as Error).message)
  } finally {
    authSaving.value = false
  }
}
</script>
