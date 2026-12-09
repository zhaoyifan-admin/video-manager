<template>
  <div class="console-page">
    <tvue-crud
      ref="crudRef"
      :permission="permission"
      :option="option"
      :data="data"
      v-model:search="search"
      :before-open="onBeforeOpen"
      :before-close="onBeforeClose"
      @on-load="onLoad"
      @search-change="onSearchChange"
      @search-reset="onSearchReset"
      @row-save="onSave"
      @row-update="onUpdate"
      @row-del="onDelete"
    >
      <!-- 行内新增子级：父级由当前行注入，避免手填 ID -->
      <template #menu-before="{ row, size }">
        <el-button v-if="can('system:dept:create')" type="text" plain :size="size" @click="openAddChild(row as DeptItem)">
          <el-icon><Plus /></el-icon> <span>{{ t("新增子级") }}</span>
        </el-button>
      </template>

      <template #level="{ row }">
        <el-tag size="small" type="info">L{{ deptLevel(row as DeptItem) }}</el-tag>
      </template>

      <!-- 列表展示父级名称路径，不再暴露裸 ID -->
      <template #parentId="{ row }">
        <span>{{ parentPath(Number((row as DeptItem).parentId)) }}</span>
      </template>

      <!-- 部门负责人：按姓名/账号选择，不再手填用户 ID -->
      <template #leaderUserId-form>
        <div class="flex w-full items-center gap-2">
          <el-select
            ref="leaderSelectRef"
            :model-value="Number(formValue('leaderUserId') || 0)"
            filterable
            clearable
            class="min-w-0 flex-1"
            :placeholder="t('请选择部门负责人')"
            @update:model-value="setFormValue('leaderUserId', Number($event || 0))"
          >
            <el-option
              v-for="user in userOptions"
              :key="user.id"
              :label="`${user.displayName || user.username}（${user.username}）`"
              :value="user.id"
            />
          </el-select>
          <el-button @click="focusLeaderSelect">{{ t("选择") }}</el-button>
        </div>
      </template>

      <template #enabled-form>
        <el-switch
          :model-value="Boolean(formValue('enabled'))"
          :active-text="t('正常')"
          :inactive-text="t('停用')"
          @update:model-value="setFormValue('enabled', Boolean($event))"
        />
      </template>

      <template #remark-form>
        <el-input
          :model-value="String(formValue('remark') || '')"
          type="textarea"
          :rows="3"
          maxlength="200"
          show-word-limit
          :placeholder="t('请输入备注')"
          @update:model-value="setFormValue('remark', String($event || ''))"
        />
      </template>
    </tvue-crud>
  </div>
</template>

<script setup lang="ts">
import { t } from '@/locales'
import {can, crudPermission} from '../../utils/permission'
import { queryValue, useCrudSearch } from '@/utils/crud'
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  createDepartment, deleteDepartment, getDictOptions, listDepartments, listUsers, updateDepartment,
  type DeptItem, type SystemUser,
} from '../../api'
import { iconList } from '../../utils/icons'
import { useLocaleStore } from '../../stores/locale'
import { useRegistryStore } from '../../stores/registry'

// 部门写操作后失效部门树与打包表单选项缓存（用户管理/授权弹窗复用）。
const registryStore = useRegistryStore()
const invalidateDeptCaches = (): void => {
  registryStore.invalidate('departments')
  registryStore.invalidate('form-options')
}

type OperateType = 'add' | 'addChild' | 'edit'
type ParentNode = { id: number; name: string; disabled: boolean; children: ParentNode[] }

const asText = (value: unknown): string => String(value ?? '').trim()

// 部门分类 / 性质 / 层级：选项来自系统字典（dept_category / dept_nature / dept_level），
// 由 loadDicts 异步写入 column.dicData，管理员可在字典管理中维护。
const DICT_CODES = {
  category: 'dept_category',
  nature: 'dept_nature',
  deptLevel: 'dept_level',
} as const
type DictLabel = { label: string; value: string }

const locale = useLocaleStore()
const data = ref<DeptItem[]>([])
const search = reactive<Record<string, unknown>>({})
const crudRef = ref<{ tableForm?: Record<string, unknown>; rowAdd?: () => void }>()
const pathMap = new Map<number, string>()
const deptTree = ref<DeptItem[]>([])
const userOptions = ref<SystemUser[]>([])
const leaderSelectRef = ref<{ focus: () => void } | null>(null)
const operateType = ref<OperateType>('add')
const editingId = ref(0)

/** ancestor_path 根部门为 "/"，每多一级多一段 ID，因此层级 = 段数 + 1。 */
const deptLevel = (row: DeptItem): number =>
  (row.ancestorPath || '').split('/').filter(Boolean).length + 1

const parentPath = (id: number): string =>
  id ? (pathMap.get(id) || t("未知父级")) : t("顶级部门")

/** 上级部门树：label 用完整路径便于辨识，编辑时禁用自身及后代节点，杜绝成环。 */
const parentTree = computed<ParentNode[]>(() => {
  const blocked = new Set<number>()
  if (editingId.value) {
    blocked.add(editingId.value)
    const markDescendants = (nodes: DeptItem[]): void => nodes.forEach(node => {
      if ((node.ancestorPath || '').includes(`/${editingId.value}/`)) blocked.add(node.id)
      markDescendants(node.children || [])
    })
    markDescendants(deptTree.value)
  }
  const follow = (nodes: DeptItem[], prefix: string): ParentNode[] =>
    nodes.map(node => {
      const full = prefix ? `${prefix} / ${node.name}` : node.name
      return {
        id: node.id,
        name: full,
        disabled: blocked.has(node.id),
        children: follow(node.children || [], full),
      }
    })
  return [{ id: 0, name: t('顶级部门'), disabled: false, children: follow(deptTree.value, '') }]
})

const formValue = (key: string): unknown => crudRef.value?.tableForm?.[key]
const setFormValue = (key: string, value: unknown): void => {
  const form = crudRef.value?.tableForm
  if (form) form[key] = value
}
const focusLeaderSelect = (): void => { leaderSelectRef.value?.focus?.() }

const permission = crudPermission({
  addBtn: 'system:dept:create',
  editBtn: 'system:dept:update',
  delBtn: 'system:dept:delete',
})

const option = reactive<Record<string, unknown>>({
  card: true, border: false, stripe: true, menuWidth: 230, index: true,
  // 树形展示：DEPT_TREE 数据范围依赖部门父子关系，列表直接呈现层级
  rowKey: 'id', tree: true, treeProps: { children: 'children' }, defaultExpandAll: true,
  page: false,
  dialogTop: '5vh', labelWidth: 120, span: 12, searchSpan: 6,
  addTitle: t("新增部门"), editTitle: t("编辑部门"),
  addBtnText: t("新增"), editBtnText: t("编辑"), delBtnText: t("删除"),
  saveBtnText: t("确定"), updateBtnText: t("确定"), cancelBtnText: t("取消"),
  column: [
    { label: t("上级部门"), prop: 'parentId', type: 'tree', dicData: [], width: 180, span: 24,
      props: { label: 'name', value: 'id', children: 'children' },
      checkStrictly: true, filterable: true, defaultExpandAll: true, clearable: true,
      editDisabled: true, placeholder: t('请选择上级部门') },
    { label: t("部门名称"), prop: 'name', search: true, minWidth: 160, span: 12,
      rules: [{ required: true, message: t("请输入部门名称"), trigger: 'blur' }] },
    { label: t("部门简称"), prop: 'shortName', hide: true, span: 12, placeholder: t("请输入部门简称") },
    { label: t("部门编码"), prop: 'code', search: true, width: 140, span: 12,
      rules: [{ required: true, message: t("请输入部门编码"), trigger: 'blur' }] },
    { label: t("显示顺序"), prop: 'sortNo', hide: true, span: 12, type: 'number', min: 0, controls: true },
    { label: t("部门分类"), prop: 'category', hide: true, span: 12, type: 'select', dicData: [],
      rules: [{ required: true, message: t("请选择部门分类"), trigger: 'change' }] },
    { label: t("部门性质"), prop: 'nature', hide: true, span: 12, type: 'select', dicData: [] },
    { label: t("部门层级"), prop: 'deptLevel', hide: true, span: 12, type: 'select', dicData: [] },
    { label: t("所属地区"), prop: 'region', hide: true, span: 12, placeholder: t("请输入所属地区") },
    { label: t("联系人"), prop: 'contact', hide: true, span: 12, placeholder: t("请输入联系人") },
    { label: t("联系电话"), prop: 'phone', hide: true, span: 12, placeholder: t("请输入联系电话") },
    { label: t("部门负责人"), prop: 'leaderUserId', hide: true, span: 12 },
    { label: t("部门邮箱"), prop: 'email', hide: true, span: 12, placeholder: t("请输入部门邮箱") },
    { label: t("传真号码"), prop: 'fax', hide: true, span: 12, placeholder: t("请输入传真号码") },
    { label: t("邮政编码"), prop: 'zipCode', hide: true, span: 12, placeholder: t("请输入邮政编码") },
    { label: t("部门图标"), prop: 'icon', hide: true, span: 12, type: 'icon', iconList,
      clearable: true, placeholder: t("请选择部门图标") },
    { label: t("状态"), prop: 'enabled', width: 90, span: 12, value: true },
    { label: t("详细地址"), prop: 'address', hide: true, span: 24, placeholder: t("请输入详细地址") },
    { label: t("备注"), prop: 'remark', hide: true, span: 24 },
    { label: t("层级"), prop: 'level', width: 80, addDisplay: false, editDisplay: false, viewDisplay: false },
    { label: t("用户数"), prop: 'userCount', addDisplay: false, editDisplay: false, width: 90 },
    { label: t("祖先路径"), prop: 'ancestorPath', addDisplay: false, editDisplay: false, hide: true },
  ],
})

// tvue 的列 dicData 需在运行时注入（初始 option 构造时树数据尚未加载）
watch(parentTree, (tree) => {
  const col = (option.column as Array<Record<string, unknown>>).find(c => c.prop === 'parentId')
  if (col) col.dicData = tree
}, { immediate: true })

const filterDepts = (nodes: DeptItem[], kw: string): DeptItem[] =>
  nodes.reduce<DeptItem[]>((result, node) => {
    const children = filterDepts(node.children || [], kw)
    if (node.code.includes(kw) || node.name.includes(kw)
      || asText(node.shortName).includes(kw) || children.length) {
      result.push({ ...node, children })
    }
    return result
  }, [])

const fetchRows = async (_paged: unknown, params: Record<string, unknown>, done?: () => void): Promise<void> => {
  try {
    const items = (await listDepartments()).items
    deptTree.value = items
    pathMap.clear()
    const walk = (nodes: DeptItem[], prefix: string): void => {
      nodes.forEach(node => {
        const full = prefix ? `${prefix} / ${node.name}` : node.name
        pathMap.set(node.id, full)
        walk(node.children || [], full)
      })
    }
    walk(items, '')
    const kw = queryValue(params, 'keyword', 'code', 'name')
    data.value = kw ? filterDepts(items, kw) : items
  } finally { done?.() }
}
const { onLoad, onSearchChange, onSearchReset } = useCrudSearch(fetchRows, undefined, search)

const loadUsers = async (): Promise<void> => {
  try {
    userOptions.value = (await listUsers({ page: 1, pageSize: 200 })).items
  } catch {
    userOptions.value = []
  }
}

/** 从系统字典加载分类/性质/层级下拉项；后端按当前语言返回译文（缺失降级中文）。 */
const loadDicts = async (): Promise<void> => {
  try {
    const { items } = await getDictOptions(undefined, locale.locale)
    const byCode = new Map((items || []).map(set => [set.code, set.items]))
    const optionsFor = (code: string): DictLabel[] =>
      (byCode.get(code) || []).map(item => ({ label: item.label, value: item.value }))
    const columns = option.column as Array<Record<string, unknown>>
    const bind = (prop: string, code: string): void => {
      const col = columns.find(c => c.prop === prop)
      if (col) col.dicData = optionsFor(code)
    }
    bind('category', DICT_CODES.category)
    bind('nature', DICT_CODES.nature)
    bind('deptLevel', DICT_CODES.deptLevel)
  } catch {
    // 字典加载失败时保留空选项，不阻断部门页面其它功能
  }
}

const detailDefaults = (): Record<string, unknown> => ({
  shortName: '', category: '', nature: '', deptLevel: '', region: '',
  contact: '', phone: '', email: '', fax: '', zipCode: '', icon: '',
  address: '', remark: '',
})

const resetFormDefaults = (): void => {
  Object.assign(crudRef.value?.tableForm || {}, {
    id: undefined, parentId: 0, code: '', name: '',
    leaderUserId: 0, sortNo: 0, enabled: true,
    level: undefined, ancestorPath: '', userCount: 0,
    ...detailDefaults(),
  })
}

/** 弹窗打开前设置父级上下文；父级通过名称下拉选择，杜绝手填错误 ID。 */
const onBeforeOpen = (callback: () => void, boxType: string): void => {
  const form = crudRef.value?.tableForm || {}
  if (boxType === 'edit') {
    operateType.value = 'edit'
    editingId.value = Number(form.id) || 0
    option.editTitle = t("编辑部门")
  } else {
    // 原生“新增”默认顶级；行内新增子级已在 openAddChild 注入 parentId
    if (operateType.value !== 'addChild') resetFormDefaults()
    editingId.value = 0
    option.addTitle = operateType.value === 'addChild' ? t("新增子部门") : t("新增部门")
  }
  callback()
}

const onBeforeClose = (callback: () => void): void => {
  option.addTitle = t("新增部门")
  option.editTitle = t("编辑部门")
  operateType.value = 'add'
  editingId.value = 0
  callback()
}

/** 行内“新增子级”：注入父级 ID 后复用 crud 原生新增弹窗。 */
const openAddChild = (row: DeptItem): void => {
  operateType.value = 'addChild'
  editingId.value = 0
  Object.assign(crudRef.value?.tableForm || {}, {
    id: undefined, parentId: row.id, code: '', name: '',
    leaderUserId: 0, sortNo: 0, enabled: true,
    level: undefined, ancestorPath: '', userCount: 0,
    ...detailDefaults(),
  })
  crudRef.value?.rowAdd?.()
}

const buildPayload = (row: Record<string, unknown>): Record<string, unknown> => ({
  code: asText(row.code),
  name: asText(row.name),
  parentId: Number(row.parentId) || 0,
  leaderUserId: Number(row.leaderUserId) || 0,
  sortNo: Number(row.sortNo) || 0,
  enabled: Boolean(row.enabled),
  shortName: asText(row.shortName),
  category: asText(row.category),
  nature: asText(row.nature),
  deptLevel: asText(row.deptLevel),
  region: asText(row.region),
  contact: asText(row.contact),
  phone: asText(row.phone),
  email: asText(row.email),
  fax: asText(row.fax),
  zipCode: asText(row.zipCode),
  icon: asText(row.icon),
  address: asText(row.address),
  remark: asText(row.remark).slice(0, 200),
})

const onSave = async (form: Record<string, unknown>, done: () => void, loading?: () => void): Promise<void> => {
  try {
    await createDepartment(buildPayload(form))
    invalidateDeptCaches()
    ElMessage.success(t("部门已创建"))
    done()
    await onLoad(null, {})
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
    const { id, ...rest } = form
    await updateDepartment(id, buildPayload(rest))
    invalidateDeptCaches()
    ElMessage.success(t("部门已更新"))
    done?.()
    await onLoad(null, {})
  } catch (error) {
    ElMessage.error((error as Error).message)
    loading?.()
  }
}
const onDelete = async (row: DeptItem, index: number, done: () => void): Promise<void> => {
  try {
    await ElMessageBox.confirm(`${t('确认删除部门「')}${row.name}」？`, t("提示"), { type: 'warning' })
    await deleteDepartment(row.id)
    invalidateDeptCaches()
    ElMessage.success(t("部门已删除"))
    done?.()
    await onLoad(null, {})
  } catch (error) {
    if ((error as Error).message !== 'cancel') ElMessage.error((error as Error).message)
  }
}

onMounted(() => {
  void loadUsers()
  void loadDicts()
})
</script>
