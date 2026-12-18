<template>
  <div class="console-page">
    <el-alert
      v-if="isSubsystemAdmin"
      type="warning"
      :closable="false"
      show-icon
      class="mb-3"
    >
      <template #title>
        {{ t('当前为子系统管理员（主系统派驻）') }}
      </template>
      <template #default>
        {{ t('您的账号拥有平台治理全域的元数据配置权限（编码规则、字典、参数、定时任务、导入模板、组织与校区结构）；账号本身在校园侧只读，角色与状态需在主系统调整。') }}
      </template>
    </el-alert>

    <tvue-crud
      :permission="permission"
      :option="option"
      :data="data"
      v-model:search="search"
      @on-load="onLoad"
      @row-save="onSave"
      @row-update="onUpdate"
      @row-del="onDelete"
      @search-change="onSearchChange"
      @search-reset="onSearchReset"
      @refresh-change="onLoad"
    >
      <template #isSubsystemAdmin="{ row }">
        <el-tag :type="row.isSubsystemAdmin ? 'warning' : 'success'" size="small" effect="plain">
          {{ row.isSubsystemAdmin ? t('管理账号(主系统)') : t('本系统账号') }}
        </el-tag>
      </template>
      <template #enabled="{ row }">
        <el-tag :type="row.enabled ? 'success' : 'info'" size="small">
          {{ row.enabled ? t('启用') : t('停用') }}
        </el-tag>
      </template>
      <template #roleCodes="{ row }">
        <el-tag v-for="code in row.roleCodes" :key="code" size="small" class="mr-1" effect="plain">
          {{ roleName(code) }}
        </el-tag>
        <span v-if="!row.roleCodes.length" class="text-xs text-[#9ca3af]">—</span>
      </template>
      <template #menu="{ row }">
        <el-button
          v-if="!row.isSubsystemAdmin"
          v-permission="'school:system:account:assign'"
          link
          type="primary"
          @click="openAssign(row)"
        >
          {{ t('分配角色') }}
        </el-button>
        <el-button
          v-if="!row.isSubsystemAdmin"
          v-permission="'school:system:account:reset-pwd'"
          link
          type="warning"
          @click="openReset(row)"
        >
          {{ t('重置密码') }}
        </el-button>
      </template>
    </tvue-crud>

    <el-dialog v-model="assignOpen" :title="assignTitle" width="440px">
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

    <el-dialog v-model="resetVisible" :title="t('重置密码')" width="420px">
      <div class="text-xs mb-3">
        {{ resetTarget?.username }} · {{ t('密码至少') }} {{ policy.minLength }} {{ t('位，需字母与数字混合') }}
      </div>
      <el-input
        v-model="resetPassword"
        type="password"
        show-password
        :placeholder="t('输入新密码')"
      />
      <template #footer>
        <el-button @click="resetVisible = false">{{ t('取消') }}</el-button>
        <el-button type="primary" @click="submitReset">{{ t('确定重置') }}</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, reactive, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElMessage, ElMessageBox } from 'element-plus'
import { useAuthStore } from '@/stores/auth'
import {
  assignSchoolAccountRoles,
  createSchoolAccount,
  deleteSchoolAccount,
  fetchSchoolAccountRoles,
  fetchSchoolAccountsPage,
  fetchSchoolRoles,
  resetSchoolAccountPassword,
  updateSchoolAccount,
  type PasswordPolicy,
  type SchoolAccount,
  type SchoolRole,
  type SchoolRoleOption,
} from '@/api'
import { queryValue, useCrudSearch } from '@/utils/crud'
import { crudPermission } from '@/utils/permission'

const { t } = useI18n()
const authStore = useAuthStore()
// 当前登录者是否为主系统派驻的子系统管理员（校园最高权限）
const isSubsystemAdmin = authStore.isSubsystemAdmin

const data = ref<SchoolAccount[]>([])
const search = reactive<Record<string, unknown>>({})
const page = reactive({ currentPage: 1, pageSize: 10, total: 0 })

/** 密码策略：随账号列表下发，与主系统同源（sys_config.security）。 */
const policy = reactive<PasswordPolicy>({
  minLength: 8, requireComplex: true, historyLimit: 3,
  lockThreshold: 5, lockMinutes: 15, expireDays: 90,
})

/** 角色字典：账号表单的角色多选候选项；角色编码 → 角色名用于表格展示。 */
const roles = ref<SchoolRole[]>([])
const roleName = (code: string): string =>
  roles.value.find((item) => item.roleCode === code)?.roleName || code

/** 账号按钮权限码：与 schema_school_system_admin.sql 的 BUTTON 行一致。 */
const buttonPermission = crudPermission({
  addBtn: 'school:system:account:create',
  editBtn: 'school:system:account:update',
  delBtn: 'school:system:account:delete',
})

/** 按钮显隐：既看权限码，也看行状态——主系统派驻的管理账号只读。 */
const permission = (key: string, row?: SchoolAccount): boolean => {
  // if ((key === 'editBtn' || key === 'delBtn') && row?.isSubsystemAdmin) return false
  return buttonPermission(key)
}

const option = reactive<Record<string, unknown>>({
  card: true, border: false, stripe: true, index: true, selection: false,
  searchMenuSpan: 24, menuWidth: 320, dialogWidth: '520px',
  column: [
    {
      label: t('账号'), prop: 'username', search: true, width: 150, editDisplay: false,
      rules: [{ required: true, message: t('请输入账号'), trigger: 'blur' }],
    },
    {
      label: t('密码'), prop: 'password', type: 'password', showPassword: true,
      hide: true, addDisplay: true, editDisplay: false, viewDisplay: false,
      rules: [{
        required: true,
        validator: (_rule: unknown, value: string, callback: (error?: Error) => void) => {
          const text = String(value || '')
          if (!text) return callback(new Error(t('请输入密码')))
          if (text.length < policy.minLength) {
            return callback(new Error(t(`密码至少 ${policy.minLength} 位`)))
          }
          if (policy.requireComplex && !(/[A-Za-z]/.test(text) && /\d/.test(text))) {
            return callback(new Error(t('密码需同时包含字母和数字')))
          }
          callback()
        },
        trigger: 'blur',
      }],
    },
    {
      label: t('姓名'), prop: 'displayName', search: true, minWidth: 110,
      rules: [{ required: true, message: t('请输入姓名'), trigger: 'blur' }],
    },
    { label: t('手机号'), prop: 'phone', width: 140 },
    { label: t('邮箱'), prop: 'email', width: 180 },
    { label: t('状态'), prop: 'enabled', width: 90, type: 'switch', value: true },
    {
      label: t('角色'), prop: 'roleIds', type: 'select', multiple: true, hide: true,
      dicData: [] as Array<{ label: string; value: number }>,
      props: { label: 'label', value: 'value' },
    },
    {label: t('账号类型'), prop: 'isSubsystemAdmin', addDisplay: false, editDisplay: false,},
    { label: t('已分配角色'), prop: 'roleCodes'},
  ],
})

/** 角色候选项：写入角色列的 dicData（与主系统 loadOptions 同模式，替换列上的字典引用）。 */
const loadRoles = async (): Promise<void> => {
  try {
    roles.value = await fetchSchoolRoles()
    const column = (option.column as Array<Record<string, unknown>>)
      .find((item) => item.prop === 'roleIds')
    if (column) {
      column.dicData = roles.value.map((role) => ({ label: role.roleName, value: role.id }))
    }
  } catch (error) {
    roles.value = []
    ElMessage.warning((error as Error).message || t('角色列表加载失败'))
  }
}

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
    // 角色字典是 roleIds 回填与下拉数据源，先于账号列表就绪
    if (!roles.value.length) await loadRoles()
    const result = await fetchSchoolAccountsPage({
      page: page.currentPage,
      pageSize: page.pageSize,
      keyword: queryValue(params, 'keyword', 'username', 'displayName'),
    })
    // 账号接口只返回 roleCodes，crud 内置编辑弹窗的 roleIds 多选需由角色字典映射回填
    data.value = result.items.map((item) => ({
      ...item,
      roleIds: roles.value
        .filter((role) => item.roleCodes.includes(role.roleCode))
        .map((role) => role.id),
    }))
    page.total = result.total
    if (result.pwdPolicy) Object.assign(policy, result.pwdPolicy)
  } catch (error) {
    ElMessage.error((error as Error).message || t('加载失败'))
  } finally {
    done?.()
  }
}

const { onLoad, onSearchChange, onSearchReset } = useCrudSearch(fetchRows, page, search)

/** crud 内置增/改/删事件：表单数据由组件收集与校验，这里只负责持久化。 */
type CrudForm = SchoolAccount & { password?: string; roleIds?: number[] }

const onSave = async (
  form: CrudForm,
  done: () => void,
  loading?: () => void,
): Promise<void> => {
  try {
    await createSchoolAccount({
      username: form.username,
      password: String(form.password || ''),
      displayName: form.displayName,
      phone: form.phone,
      email: form.email,
      enabled: form.enabled,
      roleIds: form.roleIds || [],
    })
    ElMessage.success(t('账号已创建'))
    done()
    await onLoad(page, search)
  } catch (error) {
    ElMessage.error((error as Error).message || t('保存失败'))
    loading?.()
  }
}

const onUpdate = async (
  form: CrudForm & { id: number },
  _index: number,
  done: () => void,
  loading?: () => void,
): Promise<void> => {
  try {
    const payload: Record<string, unknown> = {
      username: form.username,
      displayName: form.displayName,
      phone: form.phone,
      email: form.email,
      enabled: form.enabled,
    }
    // 角色候选项未加载成功时不提交 roleIds，避免误清空既有角色授权
    if (roles.value.length) payload.roleIds = form.roleIds || []
    await updateSchoolAccount(form.id, payload)
    ElMessage.success(t('账号已更新'))
    done()
    await onLoad(page, search)
  } catch (error) {
    ElMessage.error((error as Error).message || t('保存失败'))
    loading?.()
  }
}

const onDelete = async (
  row: SchoolAccount,
  _index: number,
  done: () => void,
): Promise<void> => {
  try {
    await ElMessageBox.confirm(
      `${t('确认删除账号「')}${row.username}」？`,
      t('提示'),
      { type: 'warning' },
    )
  } catch {
    return
  }
  try {
    await deleteSchoolAccount(row.id)
    ElMessage.success(t('账号已删除'))
    done()
    await onLoad(page, search)
  } catch (error) {
    ElMessage.error((error as Error).message || t('删除失败'))
  }
}

// ---------------- 重置密码（与主系统同款弹窗） ----------------

const resetVisible = ref(false)
const resetTarget = ref<SchoolAccount | null>(null)
const resetPassword = ref('')

const openReset = (row: SchoolAccount): void => {
  resetTarget.value = row
  resetPassword.value = ''
  resetVisible.value = true
}

const submitReset = async (): Promise<void> => {
  const target = resetTarget.value
  if (!target) return
  const text = resetPassword.value
  if (!text) {
    ElMessage.warning(t('请输入密码'))
    return
  }
  if (text.length < policy.minLength) {
    ElMessage.warning(t(`密码至少 ${policy.minLength} 位`))
    return
  }
  if (policy.requireComplex && !(/[A-Za-z]/.test(text) && /\d/.test(text))) {
    ElMessage.warning(t('密码需同时包含字母和数字'))
    return
  }
  try {
    await resetSchoolAccountPassword(target.id, text)
    ElMessage.success(t('密码已重置'))
    resetVisible.value = false
  } catch (error) {
    ElMessage.error((error as Error).message || t('重置失败'))
  }
}

// ---------------- 分配角色（子系统特有动作，保留在操作列） ----------------

const assignOpen = ref(false)
const assignTarget = ref<SchoolAccount | null>(null)
const roleOptions = ref<SchoolRoleOption[]>([])
const checkedRoleIds = ref<number[]>([])
const roleTreeRef = ref<{
  setCheckedKeys: (keys: number[]) => void
  getCheckedKeys: () => Array<number | string>
} | null>(null)

const assignTitle = computed(() =>
  `${t('分配角色')}${assignTarget.value ? ' - ' + assignTarget.value.username : ''}`)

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

const openAssign = async (row: SchoolAccount): Promise<void> => {
  assignTarget.value = row
  assignOpen.value = true
  try {
    const items = await fetchSchoolAccountRoles(row.id)
    roleOptions.value = buildRoleTree(items)
    checkedRoleIds.value = items.filter((item) => item.granted).map((item) => item.id)
    await nextTick()
    roleTreeRef.value?.setCheckedKeys?.(checkedRoleIds.value)
  } catch (error) {
    ElMessage.error((error as Error).message || t('加载失败'))
  }
}

const saveAssign = async (): Promise<void> => {
  if (!assignTarget.value) return
  try {
    const keys = roleTreeRef.value?.getCheckedKeys() || checkedRoleIds.value
    await assignSchoolAccountRoles(assignTarget.value.id, keys.map(Number))
    ElMessage.success(t('角色已分配'))
    assignOpen.value = false
    await onLoad(page, search)
  } catch (error) {
    ElMessage.error((error as Error).message || t('保存失败'))
  }
}
</script>
