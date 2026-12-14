<script setup lang="ts">
import { reactive, ref, nextTick } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  assignSchoolRoleMenus,
  createSchoolRole,
  deleteSchoolRole,
  fetchSchoolRoleMenus,
  fetchSchoolRoles,
  updateSchoolRole,
  type SchoolMenuNode,
  type SchoolRole,
} from '@/api'
import { useCrudSearch } from '@/utils/crud'

const { t } = useI18n()

const roles = ref<SchoolRole[]>([])
const search = reactive<Record<string, unknown>>({})
const loading = ref(false)
const error = ref('')

const formOpen = ref(false)
const editing = ref<SchoolRole | null>(null)
const form = ref({
  roleCode: '',
  roleName: '',
  dataScope: 'SELF',
  sortNo: 0,
  enabled: true,
  remark: '',
})

const assignOpen = ref(false)
const assignRole = ref<SchoolRole | null>(null)
const menuTree = ref<SchoolMenuNode[]>([])
const menuLoading = ref(false)

const menuTreeRef = ref<{
  getCheckedKeys: () => Array<number | string>
  getHalfCheckedKeys: () => Array<number | string>
  setCheckedKeys: (keys: number[]) => void
} | null>(null)

const scopeText: Record<string, string> = {
  ALL: t('全部'),
  DEPT_TREE: t('本部门及下级'),
  DEPT: t('本部门'),
  CUSTOM: t('自定义'),
  SELF: t('仅本人'),
}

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
    { label: t('角色编码'), prop: 'roleCode', width: 170 },
    { label: t('角色名称'), prop: 'roleName', minWidth: 130 },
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
    roles.value = await fetchSchoolRoles(keyword ? { keyword } : {})
  } catch (e) {
    error.value = (e as Error).message || t('加载失败')
  } finally {
    loading.value = false
  }
}

// 首载/刷新统一走 crud 的 @on-load；搜索走内置搜索区（search-change + search-reset），done 由 useCrudSearch 内部必调。
const { onLoad, onSearchChange, onSearchReset } = useCrudSearch(load, undefined, search)

function openCreate(): void {
  editing.value = null
  form.value = {
    roleCode: '',
    roleName: '',
    dataScope: 'SELF',
    sortNo: 0,
    enabled: true,
    remark: '',
  }
  formOpen.value = true
}

function openEdit(row: SchoolRole): void {
  if (row.builtIn) return
  editing.value = row
  form.value = {
    roleCode: row.roleCode,
    roleName: row.roleName,
    dataScope: row.dataScope,
    sortNo: row.sortNo,
    enabled: row.enabled,
    remark: row.remark,
  }
  formOpen.value = true
}

async function save(): Promise<void> {
  try {
    if (editing.value) {
      await updateSchoolRole(editing.value.id, form.value)
    } else {
      await createSchoolRole(form.value)
    }
    ElMessage.success(t('保存成功'))
    formOpen.value = false
    await load()
  } catch (e) {
    error.value = (e as Error).message || t('保存失败')
  }
}

async function remove(row: SchoolRole): Promise<void> {
  try {
    await ElMessageBox.confirm(t('确认删除该角色？'), t('提示'), { type: 'warning' })
  } catch {
    return
  }
  try {
    await deleteSchoolRole(row.id)
    ElMessage.success(t('角色已删除'))
    await load()
  } catch (e) {
    error.value = (e as Error).message || t('删除失败')
  }
}

/** 把授权平铺列表重组为树，供 el-tree 勾选。 */
function buildTree(items: SchoolMenuNode[]): SchoolMenuNode[] {
  const map = new Map<number, SchoolMenuNode>()
  items.forEach((item) =>
    map.set(item.id, { ...item, children: [] }),
  )
  const roots: SchoolMenuNode[] = []
  map.forEach((node) => {
    const parent = map.get(node.parentId || 0)
    if (parent && parent.id !== node.id) parent.children!.push(node)
    else roots.push(node)
  })
  return roots
}

async function openAssign(row: SchoolRole): Promise<void> {
  assignRole.value = row
  menuLoading.value = true
  assignOpen.value = true
  try {
    const items = await fetchSchoolRoleMenus(row.id)
    menuTree.value = buildTree(items)
    const granted = items.filter((i) => i.granted).map((i) => i.id)
    await nextTick()
    menuTreeRef.value?.setCheckedKeys?.(granted)
  } catch (e) {
    error.value = (e as Error).message || t('加载失败')
  } finally {
    menuLoading.value = false
  }
}

async function saveAssign(): Promise<void> {
  if (!assignRole.value) return
  try {
    // 含半选父节点，保证目录授权状态可回显
    const keys = menuTreeRef.value
      ? [...menuTreeRef.value.getCheckedKeys(), ...menuTreeRef.value.getHalfCheckedKeys()]
      : []
    await assignSchoolRoleMenus(assignRole.value.id, keys.map(Number))
    ElMessage.success(t('菜单已分配'))
    assignOpen.value = false
  } catch (e) {
    error.value = (e as Error).message || t('保存失败')
  }
}

// 首载由 crud @on-load 触发，无需 onMounted
</script>

<template>
  <section class="space-y-4">
    <div class="flex items-center justify-between">
      <div>
        <h2 class="text-lg font-medium">{{ t('角色管理') }}</h2>
        <p class="mt-1 text-xs text-[#757575]">
          {{ t('仅管理本系统角色；内置角色由主系统维护，此处只读。') }}
        </p>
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
    >
      <template #builtIn="{ row }">
        <el-tag size="small" :type="row.builtIn ? 'info' : 'success'" effect="plain">
          {{ row.builtIn ? t('是') : t('否') }}
        </el-tag>
      </template>
      <template #menu="{ row }">
        <el-button link type="primary" @click="openAssign(row)">{{ t('分配菜单') }}</el-button>
        <el-button v-if="!row.builtIn" link type="primary" @click="openEdit(row)">
          {{ t('编辑') }}
        </el-button>
        <el-button v-if="!row.builtIn" link type="danger" @click="remove(row)">
          {{ t('删除') }}
        </el-button>
      </template>
    </tvue-crud>

    <el-dialog
      v-model="formOpen"
      :title="editing ? t('编辑角色') : t('新增角色')"
      width="480px"
    >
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
        <el-form-item :label="t('启用')">
          <el-switch v-model="form.enabled" />
        </el-form-item>
        <el-form-item :label="t('备注')">
          <el-input v-model="form.remark" type="textarea" :rows="2" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="formOpen = false">{{ t('取消') }}</el-button>
        <el-button type="primary" @click="save">{{ t('保存') }}</el-button>
      </template>
    </el-dialog>

    <el-dialog
      v-model="assignOpen"
      :title="t('分配菜单') + (assignRole ? ' - ' + assignRole.roleName : '')"
      width="520px"
    >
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
