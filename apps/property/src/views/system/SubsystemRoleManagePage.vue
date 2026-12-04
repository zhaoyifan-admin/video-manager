<script setup lang="ts">
import { ref, computed, onMounted, nextTick } from 'vue'
import { useI18n } from 'vue-i18n'
import axios from 'axios'
import { PROPERTY_API_BASE, type ApiResult } from '@video-manager/shared'

const { t } = useI18n()

interface RoleItem {
  id: number
  roleCode: string
  roleName: string
  dataScope: string
  sortNo: number
  enabled: boolean
  builtIn: boolean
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
const keyword = ref('')
const loading = ref(false)
const error = ref('')
const dialogOpen = ref(false)
const editing = ref<RoleItem | null>(null)
const form = ref({ roleCode: '', roleName: '', dataScope: 'SELF', sortNo: 0, enabled: true, remark: '' })
const menuTree = ref<MenuNode[]>([])
const checkedMenuIds = ref<number[]>([])
const assignOpen = ref(false)
const assignRole = ref<RoleItem | null>(null)
const menuLoading = ref(false)

const scopeText: Record<string, string> = {
  ALL: t('全部'), DEPT_TREE: t('本部门及下级'), DEPT: t('本部门'),
  CUSTOM: t('自定义'), SELF: t('仅本人'),
}
const filteredRoles = computed(() => roles.value)

async function load(): Promise<void> {
  loading.value = true
  error.value = ''
  try {
    const res = await http.get<ApiResult<{ items: RoleItem[] }>>('/system-admin/roles', { params: { keyword: keyword.value } })
    if (res.data.code !== 0) throw new Error(res.data.msg || t('加载失败'))
    roles.value = res.data.data?.items || []
  } catch (e) {
    error.value = (e as Error).message || t('加载失败')
  } finally {
    loading.value = false
  }
}

function openCreate(): void {
  editing.value = null
  form.value = { roleCode: '', roleName: '', dataScope: 'SELF', sortNo: 0, enabled: true, remark: '' }
  dialogOpen.value = true
}

function openEdit(row: RoleItem): void {
  if (row.builtIn) return
  editing.value = row
  form.value = {
    roleCode: row.roleCode, roleName: row.roleName, dataScope: row.dataScope,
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

// 菜单树：把 granted 平铺列表重组为树，供 el-tree 勾选。
function buildTree(items: GrantedMenu[]): MenuNode[] {
  const map = new Map<number, MenuNode & { granted: boolean }>()
  items.forEach((item) => map.set(item.id, {
    id: item.id, title: item.title, type: item.type, permission: item.permission,
    granted: item.granted, children: [],
  }))
  const roots: Array<MenuNode & { granted: boolean }> = []
  map.forEach((node) => {
    const parent = map.get(items.find((i) => i.id === node.id)?.parentId || 0)
    if (parent && parent.id !== node.id) parent.children!.push(node)
    else roots.push(node)
  })
  return roots
}

async function openAssign(row: RoleItem): Promise<void> {
  assignRole.value = row
  menuLoading.value = true
  assignOpen.value = true
  checkedMenuIds.value = []
  try {
    const res = await http.get<ApiResult<{ items: GrantedMenu[] }>>(`/system-admin/roles/${row.id}/menus`)
    if (res.data.code !== 0) throw new Error(res.data.msg || t('加载失败'))
    const items = res.data.data?.items || []
    menuTree.value = buildTree(items)
    checkedMenuIds.value = items.filter((i) => i.granted).map((i) => i.id)
    await nextTick()
    menuTreeRef.value?.setCheckedKeys?.(checkedMenuIds.value as number[])
  } catch (e) {
    error.value = (e as Error).message || t('加载失败')
  } finally {
    menuLoading.value = false
  }
}

const menuTreeRef = ref<{
  getCheckedKeys: () => Array<number | string>
  getHalfCheckedKeys: () => Array<number | string>
  setCheckedKeys: (keys: number[]) => void
} | null>(null)

async function saveAssign(): Promise<void> {
  if (!assignRole.value) return
  try {
    // 用 el-tree 的实际勾选集合（含半选父节点），保证目录授权状态可回显。
    const keys = menuTreeRef.value
      ? [...menuTreeRef.value.getCheckedKeys(), ...menuTreeRef.value.getHalfCheckedKeys()]
      : checkedMenuIds.value
    const res = await http.put<ApiResult<unknown>>(`/system-admin/roles/${assignRole.value.id}/menus`, {
      menuIds: keys.map(Number),
    })
    if (res.data.code !== 0) throw new Error(res.data.msg || t('保存失败'))
    assignOpen.value = false
  } catch (e) {
    error.value = (e as Error).message || t('保存失败')
  }
}

onMounted(load)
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
    <div class="flex gap-2">
      <el-input v-model="keyword" :placeholder="t('角色编码 / 名称')" clearable class="w-64" @keyup.enter="load" />
      <el-button @click="load">{{ t('查询') }}</el-button>
    </div>
    <el-table v-loading="loading" :data="filteredRoles" border stripe>
      <el-table-column prop="roleCode" :label="t('角色编码')" width="160" />
      <el-table-column prop="roleName" :label="t('角色名称')" min-width="140" />
      <el-table-column :label="t('数据范围')" width="130">
        <template #default="{ row }">{{ scopeText[row.dataScope] || row.dataScope }}</template>
      </el-table-column>
      <el-table-column prop="userCount" :label="t('用户数')" width="90" />
      <el-table-column :label="t('内置')" width="80">
        <template #default="{ row }">
          <el-tag size="small" :type="row.builtIn ? 'info' : 'success'" effect="plain">
            {{ row.builtIn ? t('是') : t('否') }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column :label="t('操作')" width="220" fixed="right">
        <template #default="{ row }">
          <el-button link type="primary" @click="openAssign(row)">{{ t('分配菜单') }}</el-button>
          <el-button v-if="!row.builtIn" link type="primary" @click="openEdit(row)">{{ t('编辑') }}</el-button>
          <el-button v-if="!row.builtIn" link type="danger" @click="remove(row)">{{ t('删除') }}</el-button>
        </template>
      </el-table-column>
    </el-table>

    <el-dialog v-model="dialogOpen" :title="editing ? t('编辑角色') : t('新增角色')" width="480px">
      <el-form :model="form" label-width="90px">
        <el-form-item :label="t('角色编码')">
          <el-input v-model="form.roleCode" :disabled="!!editing" :placeholder="t('如 teacher')" />
        </el-form-item>
        <el-form-item :label="t('角色名称')">
          <el-input v-model="form.roleName" />
        </el-form-item>
        <el-form-item :label="t('数据范围')">
          <el-select v-model="form.dataScope" class="w-full">
            <el-option v-for="(label, code) in scopeText" :key="code" :label="label" :value="code" />
          </el-select>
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

    <el-dialog v-model="assignOpen" :title="t('分配菜单') + (assignRole ? ' - ' + assignRole.roleName : '')" width="520px">
      <el-alert type="info" :closable="false" class="mb-3">
        {{ t('仅可勾选本系统菜单；内置角色请在主系统授权。') }}
      </el-alert>
      <el-tree
        v-loading="menuLoading"
        :data="menuTree"
        show-checkbox
        node-key="id"
        default-expand-all
        :props="{ label: 'title', children: 'children' }"
        ref="menuTreeRef"
        class="max-h-[420px] overflow-auto"
      />
      <template #footer>
        <el-button @click="assignOpen = false">{{ t('取消') }}</el-button>
        <el-button type="primary" @click="saveAssign">{{ t('保存') }}</el-button>
      </template>
    </el-dialog>
  </section>
</template>
