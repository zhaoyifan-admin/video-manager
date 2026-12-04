<script setup lang="ts">
import { ref, reactive, onMounted, nextTick } from 'vue'
import { useI18n } from 'vue-i18n'
import axios from 'axios'
import { ElMessage, ElMessageBox } from 'element-plus'
import { PROPERTY_API_BASE, type ApiResult } from '@video-manager/shared'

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
const keyword = ref('')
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
    const res = await http.get<ApiResult<{ items: UserItem[] }>>('/system-admin/users', { params: { keyword: keyword.value } })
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

onMounted(load)
</script>

<template>
  <section class="space-y-4">
    <div>
      <h2 class="text-lg font-medium">{{ t('用户管理') }}</h2>
      <p class="mt-1 text-xs text-[#757575]">
        {{ t('管理账号由主系统创建分配，此处只读；本系统自建用户可完整增删查改并分配角色。') }}
      </p>
    </div>
    <el-alert v-if="error" type="error" :closable="false" @close="error = ''">{{ error }}</el-alert>
    <div class="flex gap-2">
      <el-input v-model="keyword" :placeholder="t('账号')" clearable class="w-64" @keyup.enter="load" />
      <el-button @click="load">{{ t('查询') }}</el-button>
      <el-button type="primary" @click="openCreate">{{ t('新增用户') }}</el-button>
    </div>
    <el-table v-loading="loading" :data="users" border stripe>
      <el-table-column prop="id" label="ID" width="80" />
      <el-table-column prop="username" :label="t('账号')" min-width="140" />
      <el-table-column prop="displayName" :label="t('姓名')" min-width="120" />
      <el-table-column :label="t('账号类型')" width="140">
        <template #default="{ row }">
          <el-tag v-if="row.isSubsystemAdmin" type="warning" size="small" effect="plain">{{ t('管理账号(主系统)') }}</el-tag>
          <el-tag v-else type="success" size="small" effect="plain">{{ t('本系统用户') }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column :label="t('状态')" width="80">
        <template #default="{ row }">
          <el-tag :type="row.enabled ? 'success' : 'info'" size="small">{{ row.enabled ? t('启用') : t('停用') }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column :label="t('已分配角色')" min-width="200">
        <template #default="{ row }">
          <el-tag v-for="code in row.roleCodes" :key="code" size="small" class="mr-1" effect="plain">{{ code }}</el-tag>
          <span v-if="!row.roleCodes.length" class="text-xs text-[#9ca3af]">—</span>
        </template>
      </el-table-column>
      <el-table-column :label="t('操作')" width="240" fixed="right">
        <template #default="{ row }">
          <el-button link type="primary" @click="openAssign(row)">{{ t('分配角色') }}</el-button>
          <template v-if="!row.isSubsystemAdmin">
            <el-button link type="primary" @click="openEdit(row)">{{ t('编辑') }}</el-button>
            <el-button link type="warning" @click="resetPassword(row)">{{ t('重置密码') }}</el-button>
            <el-button link type="danger" @click="removeUser(row)">{{ t('删除') }}</el-button>
          </template>
        </template>
      </el-table-column>
    </el-table>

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
