<script setup lang="ts">
import { reactive, ref, nextTick } from 'vue'
import { useI18n } from 'vue-i18n'
import axios from 'axios'
import { ElMessage, ElMessageBox } from 'element-plus'
import { PROPERTY_API_BASE, type ApiResult } from '@video-manager/shared'
import { useCrudSearch } from '@/utils/crud'

const { t } = useI18n()

interface UserItem {
  id: number
  username: string
  primaryRole: string
  displayName: string
  phone: string
  email: string
  enabled: boolean
  isSubsystemAdmin: boolean
  subCode: string
  roleCodes: string[]
}
interface RoleOption {
  id: number
  roleCode: string
  roleName: string
  granted: boolean
}
interface UserForm {
  username: string
  password: string
  displayName: string
  phone: string
  email: string
  enabled: boolean
  roleIds: number[]
}

const http = axios.create({ baseURL: PROPERTY_API_BASE, timeout: 15000, withCredentials: true })
const users = ref<UserItem[]>([])
const search = reactive<Record<string, unknown>>({})
const loading = ref(false)
const error = ref('')
const assignOpen = ref(false)
const editOpen = ref(false)
const editingId = ref<number | null>(null)
const currentUser = ref<UserItem | null>(null)
const roleOptions = ref<RoleOption[]>([])
const checkedRoleIds = ref<number[]>([])
const allRoles = ref<RoleOption[]>([])
const form = reactive<UserForm>({ username: '', password: '', displayName: '', phone: '', email: '', enabled: true, roleIds: [] })
const roleTreeRef = ref<{ setCheckedKeys: (keys: number[]) => void; getCheckedKeys: () => Array<number | string> } | null>(null)
const formRoleTreeRef = ref<{ setCheckedKeys: (keys: number[]) => void; getCheckedKeys: () => Array<number | string> } | null>(null)

async function load(): Promise<void> {
  loading.value = true
  error.value = ''
  try {
    const keyword = String(search.keyword || '').trim()
    const res = await http.get<ApiResult<{ items: UserItem[] }>>('/system-admin/users', {
      params: keyword ? { keyword } : {},
    })
    if (res.data.code !== 0) throw new Error(res.data.msg || t('加载失败'))
    users.value = res.data.data?.items || []
  } catch (e) {
    error.value = (e as Error).message || t('加载失败')
  } finally {
    loading.value = false
  }
}

async function loadAllRoles(): Promise<void> {
  const res = await http.get<ApiResult<{ items: RoleOption[] }>>('/system-admin/menus/roles')
  if (res.data.code !== 0) throw new Error(res.data.msg || t('加载失败'))
  allRoles.value = (res.data.data?.items || []).map((r) => ({ ...r, granted: false }))
}

async function openAssign(row: UserItem): Promise<void> {
  currentUser.value = row
  assignOpen.value = true
  try {
    const res = await http.get<ApiResult<{ items: RoleOption[] }>>(`/system-admin/users/${row.id}/roles`)
    if (res.data.code !== 0) throw new Error(res.data.msg || t('加载失败'))
    roleOptions.value = res.data.data?.items || []
    checkedRoleIds.value = roleOptions.value.filter((r) => r.granted).map((r) => r.id)
    await nextTick()
    roleTreeRef.value?.setCheckedKeys?.(checkedRoleIds.value)
  } catch (e) {
    error.value = (e as Error).message || t('加载失败')
  }
}

async function saveAssign(): Promise<void> {
  if (!currentUser.value) return
  try {
    const keys = roleTreeRef.value?.getCheckedKeys() || checkedRoleIds.value
    const res = await http.put<ApiResult<unknown>>(`/system-admin/users/${currentUser.value.id}/roles`, {
      roleIds: keys.map(Number),
    })
    if (res.data.code !== 0) throw new Error(res.data.msg || t('保存失败'))
    assignOpen.value = false
    await load()
  } catch (e) {
    error.value = (e as Error).message || t('保存失败')
  }
}

async function openCreate(): Promise<void> {
  editingId.value = null
  Object.assign(form, { username: '', password: '', displayName: '', phone: '', email: '', enabled: true, roleIds: [] })
  editOpen.value = true
  await loadAllRoles()
  await nextTick()
  formRoleTreeRef.value?.setCheckedKeys?.([])
}

async function openEdit(row: UserItem): Promise<void> {
  editingId.value = row.id
  Object.assign(form, {
    username: row.username, password: '', displayName: row.displayName,
    phone: row.phone, email: row.email, enabled: row.enabled, roleIds: [],
  })
  editOpen.value = true
  try {
    const res = await http.get<ApiResult<{ items: RoleOption[] }>>(`/system-admin/users/${row.id}/roles`)
    if (res.data.code !== 0) throw new Error(res.data.msg || t('加载失败'))
    allRoles.value = (res.data.data?.items || []).map((r) => ({ ...r }))
    form.roleIds = allRoles.value.filter((r) => r.granted).map((r) => r.id)
    await nextTick()
    formRoleTreeRef.value?.setCheckedKeys?.(form.roleIds)
  } catch (e) {
    error.value = (e as Error).message || t('加载失败')
  }
}

async function saveEdit(): Promise<void> {
  const payload = {
    username: form.username,
    displayName: form.displayName,
    phone: form.phone,
    email: form.email,
    enabled: form.enabled,
    roleIds: formRoleTreeRef.value?.getCheckedKeys?.().map(Number) || form.roleIds,
  }
  if (form.password) (payload as Record<string, unknown>).password = form.password
  try {
    const res = editingId.value == null
      ? await http.post<ApiResult<unknown>>('/system-admin/users', payload)
      : await http.put<ApiResult<unknown>>(`/system-admin/users/${editingId.value}`, payload)
    if (res.data.code !== 0) throw new Error(res.data.msg || t('保存失败'))
    editOpen.value = false
    await load()
  } catch (e) {
    error.value = (e as Error).message || t('保存失败')
  }
}

async function removeUser(row: UserItem): Promise<void> {
  try {
    await ElMessageBox.confirm(t('确认删除该用户？'), t('提示'), { type: 'warning' })
  } catch { return }
  try {
    const res = await http.delete<ApiResult<unknown>>(`/system-admin/users/${row.id}`)
    if (res.data.code !== 0) throw new Error(res.data.msg || t('删除失败'))
    await load()
  } catch (e) {
    error.value = (e as Error).message || t('删除失败')
  }
}

async function resetPassword(row: UserItem): Promise<void> {
  let password = ''
  try {
    const { value } = await ElMessageBox.prompt(t('输入新密码（至少 8 位，含字母和数字）'), t('重置密码'), {
      inputType: 'password', inputPattern: /^(?=.*[A-Za-z])(?=.*\d).{8,}$/,
      inputErrorMessage: t('密码至少 8 位且含字母和数字'),
    })
    password = value
  } catch { return }
  try {
    const res = await http.post<ApiResult<unknown>>(`/system-admin/users/${row.id}/reset-password`, { password })
    if (res.data.code !== 0) throw new Error(res.data.msg || t('重置失败'))
    ElMessage.success(t('密码已重置'))
  } catch (e) {
    error.value = (e as Error).message || t('重置失败')
  }
}

/** 用户列表：tvue-crud 只读 + 自定义操作列（类型/状态/角色标签列走 slot）。
 *  查询条件走 crud 内置搜索区：keyword 为后端跨列模糊匹配参数，用 hide:true 虚拟搜索列承接；
 *  首载由 @on-load 触发，搜索走 search-change/search-reset，刷新走内置 refreshBtn。 */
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
    { label: t('姓名'), prop: 'displayName', minWidth: 120 },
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
        <h2 class="text-lg font-medium">{{ t('用户管理') }}</h2>
        <p class="mt-1 text-xs text-[#757575]">
          {{ t('管理账号由主系统创建分配，此处只读；本系统自建用户可完整增删查改并分配角色。') }}
        </p>
      </div>
      <el-button type="primary" @click="openCreate">{{ t('新增用户') }}</el-button>
    </div>
    <el-alert v-if="error" type="error" :closable="false" @close="error = ''">{{ error }}</el-alert>

    <tvue-crud
      v-loading="loading"
      :option="accountOption"
      :data="users"
      v-model:search="search"
      @on-load="onLoad"
      @search-change="onSearchChange"
      @search-reset="onSearchReset"
      @refresh-change="onLoad"
    >
      <template #accountType="{ row }">
        <el-tag v-if="row.isSubsystemAdmin" type="warning" size="small" effect="plain">{{ t('管理账号(主系统)') }}</el-tag>
        <el-tag v-else type="success" size="small" effect="plain">{{ t('本系统用户') }}</el-tag>
      </template>
      <template #enabled="{ row }">
        <el-tag :type="row.enabled ? 'success' : 'info'" size="small">{{ row.enabled ? t('启用') : t('停用') }}</el-tag>
      </template>
      <template #roleCodes="{ row }">
        <el-tag v-for="code in row.roleCodes" :key="code" size="small" class="mr-1" effect="plain">{{ code }}</el-tag>
        <span v-if="!row.roleCodes.length" class="text-xs text-[#9ca3af]">—</span>
      </template>
      <template #menu="{ row }">
        <el-button link type="primary" @click="openAssign(row)">{{ t('分配角色') }}</el-button>
        <template v-if="!row.isSubsystemAdmin">
          <el-button link type="primary" @click="openEdit(row)">{{ t('编辑') }}</el-button>
          <el-button link type="warning" @click="resetPassword(row)">{{ t('重置密码') }}</el-button>
          <el-button link type="danger" @click="removeUser(row)">{{ t('删除') }}</el-button>
        </template>
      </template>
    </tvue-crud>

    <el-dialog v-model="assignOpen" :title="t('分配角色') + (currentUser ? ' - ' + currentUser.username : '')" width="440px">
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

    <el-dialog v-model="editOpen" :title="editingId == null ? t('新增用户') : t('编辑用户')" width="520px">
      <el-form :model="form" label-width="80px">
        <el-form-item :label="t('账号')" required><el-input v-model="form.username" /></el-form-item>
        <el-form-item :label="t('密码')" :required="editingId == null">
          <el-input v-model="form.password" type="password" show-password :placeholder="editingId == null ? '' : t('留空则不修改')" />
        </el-form-item>
        <el-form-item :label="t('姓名')" required><el-input v-model="form.displayName" /></el-form-item>
        <el-form-item :label="t('手机号')"><el-input v-model="form.phone" /></el-form-item>
        <el-form-item :label="t('邮箱')"><el-input v-model="form.email" /></el-form-item>
        <el-form-item :label="t('状态')"><el-switch v-model="form.enabled" /></el-form-item>
        <el-form-item :label="t('角色')">
          <el-tree
            ref="formRoleTreeRef"
            :data="allRoles"
            show-checkbox
            node-key="id"
            :props="{ label: 'roleName', children: 'children' }"
            class="max-h-[240px] overflow-auto w-full"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="editOpen = false">{{ t('取消') }}</el-button>
        <el-button type="primary" @click="saveEdit">{{ t('保存') }}</el-button>
      </template>
    </el-dialog>
  </section>
</template>
