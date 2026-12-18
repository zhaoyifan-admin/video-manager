<template>
  <!-- 页面形态对齐主系统角色管理：console-page 外壳 + tvue-crud 内置增删改、
       内置搜索区、内置分页、内置刷新；子系统特有动作（分配菜单）留在操作列。 -->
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
        <el-tag size="small" :type="row.builtIn ? 'info' : 'success'" effect="plain">
          {{ row.builtIn ? t('是') : t('否') }}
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
          @click="openAssign(row)"
        >
          {{ t('分配菜单') }}
        </el-button>
      </template>
    </tvue-crud>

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
  </div>
</template>

<script setup lang="ts">
import { nextTick, reactive, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElMessage, ElMessageBox } from 'element-plus'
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
import { crudPermission } from '@/utils/permission'

const { t } = useI18n()

const data = ref<SchoolRole[]>([])
const search = reactive<Record<string, unknown>>({})
const page = reactive({ currentPage: 1, pageSize: 10, total: 0 })

/** 数据范围字典：交给 tvue-crud 内置 dicData 做值→文案映射。 */
const scopeDic = [
  { value: 'ALL', label: t('全部') },
  { value: 'DEPT_TREE', label: t('本部门及下级') },
  { value: 'DEPT', label: t('本部门') },
  { value: 'CUSTOM', label: t('自定义') },
  { value: 'SELF', label: t('仅本人') },
]

/** 按钮权限码：与 schema_school_system_admin.sql 的 BUTTON 行一致。 */
const buttonPermission = crudPermission({
  addBtn: 'school:system:role:create',
  editBtn: 'school:system:role:update',
  delBtn: 'school:system:role:delete',
})

/** 行级只读：内置角色由主系统维护，子系统侧不可编辑或删除。 */
const permission = (key: string, row?: SchoolRole): boolean => {
  if ((key === 'editBtn' || key === 'delBtn') && row?.builtIn) return false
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

// ---------------- 分配菜单（子系统特有动作，保留在操作列） ----------------

const assignOpen = ref(false)
const assignRole = ref<SchoolRole | null>(null)
const menuTree = ref<SchoolMenuNode[]>([])
const menuLoading = ref(false)

const menuTreeRef = ref<{
  getCheckedKeys: () => Array<number | string>
  getHalfCheckedKeys: () => Array<number | string>
  setCheckedKeys: (keys: number[]) => void
} | null>(null)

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
    ElMessage.error((e as Error).message || t('加载失败'))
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
    ElMessage.error((e as Error).message || t('保存失败'))
  }
}
</script>
