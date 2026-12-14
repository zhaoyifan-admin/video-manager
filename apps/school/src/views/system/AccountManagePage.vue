<script setup lang="ts">
import { reactive, ref, onMounted, nextTick } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElMessage, ElMessageBox } from 'element-plus'
import { useAuthStore } from '@/stores/auth'
import {
  assignSchoolAccountRoles,
  createSchoolAccount,
  deleteSchoolAccount,
  fetchSchoolAccountRoles,
  fetchSchoolAccounts,
  fetchSchoolRoles,
  resetSchoolAccountPassword,
  updateSchoolAccount,
  type SchoolAccount,
  type SchoolRole,
  type SchoolRoleOption,
} from '@/api'
import { useCrudSearch } from '@/utils/crud'

const { t } = useI18n()
const authStore = useAuthStore()
// 当前登录者是否为主系统派驻的子系统管理员（校园最高权限）
const isSubsystemAdmin = authStore.isSubsystemAdmin

const accounts = ref<SchoolAccount[]>([])
const roles = ref<SchoolRole[]>([])
const search = reactive<Record<string, unknown>>({})
const loading = ref(false)
const error = ref('')

const assignOpen = ref(false)
const assignTarget = ref<SchoolAccount | null>(null)
const roleOptions = ref<SchoolRoleOption[]>([])
const checkedRoleIds = ref<number[]>([])

const formOpen = ref(false)
const editingId = ref<number | null>(null)
const form = reactive({
  username: '',
  password: '',
  displayName: '',
  phone: '',
  email: '',
  enabled: true,
  roleIds: [] as number[],
})

const roleTreeRef = ref<{
  setCheckedKeys: (keys: number[]) => void
  getCheckedKeys: () => Array<number | string>
} | null>(null)

/** 把角色平铺列表组装成树，便于按层级勾选。 */
function buildRoleTree(items: SchoolRoleOption[]): SchoolRoleOption[] {
  const map = new Map<number, SchoolRoleOption>()
  items.forEach((item) => map.set(item.id, { ...item, children: [] }))
  const roots: SchoolRoleOption[] = []
  map.forEach((node) => {
    const parent = map.get((node as unknown as { parentId?: number }).parentId || 0)
    if (parent && parent.id !== node.id) parent.children!.push(node)
    else roots.push(node)
  })
  return roots
}

async function load(): Promise<void> {
  loading.value = true
  error.value = ''
  try {
    const keyword = String(search.keyword || '').trim()
    accounts.value = await fetchSchoolAccounts(keyword ? { keyword } : {})
  } catch (e) {
    error.value = (e as Error).message || t('加载失败')
  } finally {
    loading.value = false
  }
}

async function loadRoles(): Promise<void> {
  try {
    roles.value = await fetchSchoolRoles()
  } catch (e) {
    error.value = (e as Error).message || t('加载失败')
  }
}

async function openAssign(row: SchoolAccount): Promise<void> {
  assignTarget.value = row
  assignOpen.value = true
  try {
    const items = await fetchSchoolAccountRoles(row.id)
    roleOptions.value = buildRoleTree(items)
    checkedRoleIds.value = items.filter((r) => r.granted).map((r) => r.id)
    await nextTick()
    roleTreeRef.value?.setCheckedKeys?.(checkedRoleIds.value)
  } catch (e) {
    error.value = (e as Error).message || t('加载失败')
  }
}

async function saveAssign(): Promise<void> {
  if (!assignTarget.value) return
  try {
    const keys = roleTreeRef.value?.getCheckedKeys() || checkedRoleIds.value
    await assignSchoolAccountRoles(assignTarget.value.id, keys.map(Number))
    ElMessage.success(t('角色已分配'))
    assignOpen.value = false
    await load()
  } catch (e) {
    error.value = (e as Error).message || t('保存失败')
  }
}

function openCreate(): void {
  editingId.value = null
  Object.assign(form, {
    username: '',
    password: '',
    displayName: '',
    phone: '',
    email: '',
    enabled: true,
    roleIds: [],
  })
  formOpen.value = true
}

function openEdit(row: SchoolAccount): void {
  editingId.value = row.id
  Object.assign(form, {
    username: row.username,
    password: '',
    displayName: row.displayName,
    phone: row.phone,
    email: row.email,
    enabled: row.enabled,
    roleIds: [],
  })
  formOpen.value = true
}

async function save(): Promise<void> {
  const payload: Record<string, unknown> = {
    username: form.username,
    displayName: form.displayName,
    phone: form.phone,
    email: form.email,
    enabled: form.enabled,
    roleIds: form.roleIds,
  }
  if (form.password) payload.password = form.password
  try {
    if (editingId.value == null) {
      await createSchoolAccount(payload)
      ElMessage.success(t('账号已创建'))
    } else {
      await updateSchoolAccount(editingId.value, payload)
      ElMessage.success(t('账号已更新'))
    }
    formOpen.value = false
    await load()
  } catch (e) {
    error.value = (e as Error).message || t('保存失败')
  }
}

async function remove(row: SchoolAccount): Promise<void> {
  try {
    await ElMessageBox.confirm(t('确认删除该账号？'), t('提示'), { type: 'warning' })
  } catch {
    return
  }
  try {
    await deleteSchoolAccount(row.id)
    ElMessage.success(t('账号已删除'))
    await load()
  } catch (e) {
    error.value = (e as Error).message || t('删除失败')
  }
}

async function resetPassword(row: SchoolAccount): Promise<void> {
  let password = ''
  try {
    const { value } = await ElMessageBox.prompt(
      t('输入新密码（至少 8 位，含字母和数字）'),
      t('重置密码'),
      {
        inputType: 'password',
        inputPattern: /^(?=.*[A-Za-z])(?=.*\d).{8,}$/,
        inputErrorMessage: t('密码至少 8 位且含字母和数字'),
      },
    )
    password = value
  } catch {
    return
  }
  try {
    await resetSchoolAccountPassword(row.id, password)
    ElMessage.success(t('密码已重置'))
  } catch (e) {
    error.value = (e as Error).message || t('重置失败')
  }
}

onMounted(loadRoles)

/** 账号列表：tvue-crud 只读 + 自定义操作列（类型/状态/角色标签列走 slot）。
 *  查询条件走 crud 内置搜索区：keyword 为后端跨列模糊匹配参数，用 hide:true 虚拟搜索列承接；
 *  首载由 @on-load 触发，搜索走 search-change/search-reset。 */
const accountOption = {
  addBtn: false,
  editBtn: false,
  delBtn: false,
  menu: true,
  menuWidth: 250,
  searchMenuSpan: 6,
  column: [
    { label: t('关键字'), prop: 'keyword', hide: true, search: true, searchPlaceholder: t('账号') },
    { label: t('账号'), prop: 'username', minWidth: 140 },
    { label: t('姓名'), prop: 'displayName', minWidth: 110 },
    { label: t('账号类型'), prop: 'accountType', width: 150 },
    { label: t('状态'), prop: 'enabled', width: 80 },
    { label: t('已分配角色'), prop: 'roleCodes', minWidth: 200 },
  ],
}

const { onLoad, onSearchChange, onSearchReset } = useCrudSearch(load, undefined, search)
</script>

<template>
  <section class="space-y-4">
    <div class="flex items-center justify-between">
      <div>
        <h2 class="text-lg font-medium">{{ t('账号管理') }}</h2>
        <p class="mt-1 text-xs text-[#757575]">
          {{ t('管理账号由主系统创建分配，此处只读；本系统自建账号可完整增删查改并分配角色。') }}
        </p>
      </div>
      <el-button type="primary" @click="openCreate">{{ t('新增账号') }}</el-button>
    </div>

    <el-alert
      v-if="isSubsystemAdmin"
      type="warning"
      :closable="false"
      show-icon
    >
      <template #title>
        {{ t('当前为子系统管理员（主系统派驻）') }}
      </template>
      <template #default>
        {{ t('您的账号拥有平台治理全域的元数据配置权限（编码规则、字典、参数、定时任务、导入模板、组织与校区结构）；账号本身在校园侧只读，角色与状态需在主系统调整。') }}
      </template>
    </el-alert>

    <el-alert v-if="error" type="error" :closable="false" @close="error = ''">{{ error }}</el-alert>

    <tvue-crud
      v-loading="loading"
      :option="accountOption"
      :data="accounts"
      v-model:search="search"
      @on-load="onLoad"
      @search-change="onSearchChange"
      @search-reset="onSearchReset"
    >
      <template #accountType="{ row }">
        <el-tag v-if="row.isSubsystemAdmin" type="warning" size="small" effect="plain">
          {{ t('管理账号(主系统)') }}
        </el-tag>
        <el-tag v-else type="success" size="small" effect="plain">{{ t('本系统账号') }}</el-tag>
      </template>
      <template #enabled="{ row }">
        <el-tag :type="row.enabled ? 'success' : 'info'" size="small">
          {{ row.enabled ? t('启用') : t('停用') }}
        </el-tag>
      </template>
      <template #roleCodes="{ row }">
        <el-tag v-for="code in row.roleCodes" :key="code" size="small" class="mr-1" effect="plain">
          {{ code }}
        </el-tag>
        <span v-if="!row.roleCodes.length" class="text-xs text-[#9ca3af]">—</span>
      </template>
      <template #menu="{ row }">
        <el-button link type="primary" @click="openAssign(row)">{{ t('分配角色') }}</el-button>
        <template v-if="!row.isSubsystemAdmin">
          <el-button link type="primary" @click="openEdit(row)">{{ t('编辑') }}</el-button>
          <el-button link type="warning" @click="resetPassword(row)">{{ t('重置密码') }}</el-button>
          <el-button link type="danger" @click="remove(row)">{{ t('删除') }}</el-button>
        </template>
      </template>
    </tvue-crud>

    <el-dialog
      v-model="assignOpen"
      :title="t('分配角色') + (assignTarget ? ' - ' + assignTarget.username : '')"
      width="440px"
    >
      <el-alert type="info" :closable="false" class="mb-3">
        {{ t('仅显示本系统角色；勾选后只改动本系统角色，主系统及其他子系统角色保持不变。') }}
      </el-alert>
      <el-tree
        ref="roleTreeRef"
        :data="roleOptions"
        show-checkbox
        node-key="id"
        :props="{ label: 'roleName', children: 'children' }"
        class="max-h-[360px] overflow-auto"
      />
      <template #footer>
        <el-button @click="assignOpen = false">{{ t('取消') }}</el-button>
        <el-button type="primary" @click="saveAssign">{{ t('保存') }}</el-button>
      </template>
    </el-dialog>

    <el-dialog
      v-model="formOpen"
      :title="editingId == null ? t('新增账号') : t('编辑账号')"
      width="520px"
    >
      <el-form :model="form" label-width="80px">
        <el-form-item :label="t('账号')" required>
          <el-input v-model="form.username" />
        </el-form-item>
        <el-form-item :label="t('密码')" :required="editingId == null">
          <el-input
            v-model="form.password"
            type="password"
            show-password
            :placeholder="editingId == null ? '' : t('留空则不修改')"
          />
        </el-form-item>
        <el-form-item :label="t('姓名')" required>
          <el-input v-model="form.displayName" />
        </el-form-item>
        <el-form-item :label="t('手机号')">
          <el-input v-model="form.phone" />
        </el-form-item>
        <el-form-item :label="t('邮箱')">
          <el-input v-model="form.email" />
        </el-form-item>
        <el-form-item :label="t('状态')">
          <el-switch v-model="form.enabled" />
        </el-form-item>
        <el-form-item :label="t('角色')">
          <el-select v-model="form.roleIds" multiple class="w-full" :placeholder="t('选择角色')">
            <el-option
              v-for="role in roles"
              :key="role.id"
              :label="role.roleName"
              :value="role.id"
            >
              <span>{{ role.roleName }}</span>
              <span class="ml-2 text-xs text-[#9ca3af]">{{ role.roleCode }}</span>
            </el-option>
          </el-select>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="formOpen = false">{{ t('取消') }}</el-button>
        <el-button type="primary" @click="save">{{ t('保存') }}</el-button>
      </template>
    </el-dialog>
  </section>
</template>
