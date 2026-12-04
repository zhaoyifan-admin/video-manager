<script setup lang="ts">
import { ref, onMounted, nextTick } from 'vue'
import { useI18n } from 'vue-i18n'
import axios from 'axios'
import { PROPERTY_API_BASE, type ApiResult } from '@video-manager/shared'

const { t } = useI18n()

interface MenuNode {
  id: number
  code: string
  parentId: number
  type: 'DIR' | 'MENU' | 'BUTTON'
  title: string
  path: string
  permission: string
  sort: number
  granted?: boolean
  children?: MenuNode[]
}
interface RoleItem {
  id: number
  roleCode: string
  roleName: string
  userCount: number
}

const http = axios.create({ baseURL: PROPERTY_API_BASE, timeout: 15000, withCredentials: true })
const tree = ref<MenuNode[]>([])
const assignTree = ref<MenuNode[]>([])
const roles = ref<RoleItem[]>([])
const roleId = ref<number | null>(null)
const loading = ref(false)
const assigning = ref(false)
const saving = ref(false)
const error = ref('')
const menuTreeRef = ref<{ setCheckedKeys: (keys: number[]) => void; getCheckedKeys: () => Array<number | string> } | null>(null)

async function load(): Promise<void> {
  loading.value = true
  error.value = ''
  try {
    const [menuRes, roleRes] = await Promise.all([
      http.get<ApiResult<{ items: MenuNode[] }>>('/system-admin/menus'),
      http.get<ApiResult<{ items: RoleItem[] }>>('/system-admin/menus/roles'),
    ])
    if (menuRes.data.code !== 0) throw new Error(menuRes.data.msg || t('加载失败'))
    if (roleRes.data.code !== 0) throw new Error(roleRes.data.msg || t('加载失败'))
    tree.value = menuRes.data.data?.items || []
    roles.value = roleRes.data.data?.items || []
    if (roles.value.length && roleId.value == null) roleId.value = roles.value[0].id
    if (roleId.value != null) await loadAssign()
  } catch (e) {
    error.value = (e as Error).message || t('加载失败')
  } finally {
    loading.value = false
  }
}

function buildAssignTree(items: MenuNode[]): MenuNode[] {
  const map = new Map<number, MenuNode>()
  const roots: MenuNode[] = []
  for (const item of items) map.set(item.id, { ...item, children: [] })
  for (const item of map.values()) {
    const parent = item.parentId ? map.get(item.parentId) : null
    if (parent) parent.children!.push(item)
    else roots.push(item)
  }
  return roots
}

async function loadAssign(): Promise<void> {
  if (roleId.value == null) return
  assigning.value = true
  try {
    const res = await http.get<ApiResult<{ items: MenuNode[] }>>('/system-admin/menus/assign', {
      params: { roleId: roleId.value },
    })
    if (res.data.code !== 0) throw new Error(res.data.msg || t('加载失败'))
    const items = res.data.data?.items || []
    assignTree.value = buildAssignTree(items)
    await nextTick()
    menuTreeRef.value?.setCheckedKeys?.(items.filter((i) => i.granted).map((i) => i.id))
  } catch (e) {
    error.value = (e as Error).message || t('加载失败')
  } finally {
    assigning.value = false
  }
}

async function saveAssign(): Promise<void> {
  if (roleId.value == null) return
  saving.value = true
  try {
    const keys = menuTreeRef.value?.getCheckedKeys() || []
    const res = await http.put<ApiResult<unknown>>('/system-admin/menus/assign', {
      roleId: roleId.value,
      menuIds: keys.map(Number),
    })
    if (res.data.code !== 0) throw new Error(res.data.msg || t('保存失败'))
    error.value = ''
  } catch (e) {
    error.value = (e as Error).message || t('保存失败')
  } finally {
    saving.value = false
  }
}

onMounted(load)
</script>

<template>
  <section class="space-y-4">
    <div>
      <h2 class="text-lg font-medium">{{ t('菜单管理') }}</h2>
      <p class="mt-1 text-xs text-[#757575]">
        {{ t('菜单由主系统统一建立，此处仅供查看；管理员可在本页为角色分配本系统菜单权限。') }}
      </p>
    </div>
    <el-alert v-if="error" type="error" :closable="false" @close="error = ''">{{ error }}</el-alert>

    <el-card shadow="never" :header="t('权限分配')">
      <div class="flex items-center gap-2 mb-3">
        <span class="text-sm">{{ t('角色') }}</span>
        <el-select v-model="roleId" :placeholder="t('请选择角色')" class="w-64" @change="loadAssign">
          <el-option v-for="role in roles" :key="role.id" :label="role.roleName" :value="role.id" />
        </el-select>
        <el-button type="primary" :loading="saving" :disabled="roleId == null" @click="saveAssign">{{ t('保存权限') }}</el-button>
      </div>
      <el-tree
        ref="menuTreeRef"
        v-loading="assigning"
        :data="assignTree"
        show-checkbox
        node-key="id"
        default-expand-all
        :props="{ label: 'title', children: 'children' }"
        class="max-h-[420px] overflow-auto"
      >
        <template #default="{ data }">
          <div class="flex w-full items-center gap-2 pr-4 text-sm">
            <span>{{ data.title }}</span>
            <el-tag size="small" effect="plain" :type="data.type === 'BUTTON' ? 'warning' : data.type === 'DIR' ? 'info' : 'success'">
              {{ data.type }}
            </el-tag>
            <span v-if="data.permission" class="text-xs text-[#9ca3af]">{{ data.permission }}</span>
          </div>
        </template>
      </el-tree>
    </el-card>

    <el-card shadow="never" :header="t('菜单结构（只读）')">
      <el-tree
        v-loading="loading"
        :data="tree"
        node-key="id"
        default-expand-all
        :props="{ label: 'title', children: 'children' }"
      >
        <template #default="{ data }">
          <div class="flex w-full items-center gap-2 pr-4 text-sm">
            <span>{{ data.title }}</span>
            <el-tag size="small" effect="plain" :type="data.type === 'BUTTON' ? 'warning' : data.type === 'DIR' ? 'info' : 'success'">
              {{ data.type }}
            </el-tag>
            <span class="text-xs text-[#9ca3af]">{{ data.code }}</span>
            <span v-if="data.path" class="text-xs text-[#9ca3af]">{{ data.path }}</span>
            <span v-if="data.permission" class="text-xs text-[#9ca3af]">{{ data.permission }}</span>
          </div>
        </template>
      </el-tree>
    </el-card>
  </section>
</template>
