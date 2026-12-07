<script setup lang="ts">
import { ref, onMounted, nextTick } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElMessage } from 'element-plus'
import {
  assignSchoolRoleMenus,
  fetchSchoolGrantableRoles,
  fetchSchoolMenuTree,
  fetchSchoolRoleMenus,
  type SchoolMenuNode,
  type SchoolRole,
} from '@/api'

const { t } = useI18n()

const menuTree = ref<SchoolMenuNode[]>([])
const roles = ref<SchoolRole[]>([])
const currentRoleId = ref<number | null>(null)
const loading = ref(false)
const saving = ref(false)
const error = ref('')

const treeRef = ref<{
  getCheckedKeys: () => Array<number | string>
  getHalfCheckedKeys: () => Array<number | string>
  setCheckedKeys: (keys: number[]) => void
} | null>(null)

async function loadTree(): Promise<void> {
  loading.value = true
  error.value = ''
  try {
    menuTree.value = await fetchSchoolMenuTree()
  } catch (e) {
    error.value = (e as Error).message || t('加载失败')
  } finally {
    loading.value = false
  }
}

async function loadRoles(): Promise<void> {
  try {
    roles.value = await fetchSchoolGrantableRoles()
    if (roles.value.length && currentRoleId.value == null) {
      await selectRole(roles.value[0].id)
    }
  } catch (e) {
    error.value = (e as Error).message || t('加载失败')
  }
}

async function selectRole(roleId: number): Promise<void> {
  currentRoleId.value = roleId
  try {
    const items = await fetchSchoolRoleMenus(roleId)
    const granted = items.filter((i) => i.granted).map((i) => i.id)
    await nextTick()
    treeRef.value?.setCheckedKeys?.(granted)
  } catch (e) {
    error.value = (e as Error).message || t('加载失败')
  }
}

async function save(): Promise<void> {
  if (currentRoleId.value == null) return
  saving.value = true
  try {
    const keys = treeRef.value
      ? [...treeRef.value.getCheckedKeys(), ...treeRef.value.getHalfCheckedKeys()]
      : []
    await assignSchoolRoleMenus(currentRoleId.value, keys.map(Number))
    ElMessage.success(t('菜单已分配'))
  } catch (e) {
    error.value = (e as Error).message || t('保存失败')
  } finally {
    saving.value = false
  }
}

onMounted(() => {
  loadTree()
  loadRoles()
})
</script>

<template>
  <section class="space-y-4">
    <div>
      <h2 class="text-lg font-medium">{{ t('菜单授权') }}</h2>
      <p class="mt-1 text-xs text-[#757575]">
        {{ t('按角色勾选本系统可见菜单；菜单结构由主系统建立，此处仅做授权。') }}
      </p>
    </div>

    <el-alert v-if="error" type="error" :closable="false" @close="error = ''">{{ error }}</el-alert>

    <div class="flex items-center gap-2">
      <span class="text-sm text-[#757575]">{{ t('选择角色') }}</span>
      <el-select
        :model-value="currentRoleId"
        class="w-64"
        :placeholder="t('选择角色')"
        @change="selectRole"
      >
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
      <el-button type="primary" :loading="saving" @click="save">{{ t('保存') }}</el-button>
    </div>

    <el-tree
      v-loading="loading"
      :data="menuTree"
      show-checkbox
      node-key="id"
      default-expand-all
      :props="{ label: 'title', children: 'children' }"
      ref="treeRef"
      class="max-h-[560px] overflow-auto"
    />
  </section>
</template>
