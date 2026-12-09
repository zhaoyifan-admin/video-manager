<template>
  <div class="console-page">
    <tvue-crud
          ref="crudRef"
          :permission="permission"
          :option="option"
          :data="data"
          :page="page"
          v-model:search="search"
          :before-open="onBeforeOpen"
          @on-load="onLoad"
          @row-save="onSave"
          @row-update="onUpdate"
          @row-del="onDelete"
          @search-change="onSearchChange"
          @search-reset="onSearchReset"
          @change="onFormChange"
      >
        <template #top-menu>
          <div class="flex items-center gap-2 px-3 py-2">
            <el-button v-permission="'system:user:import'" type="primary" plain @click="openImport">{{ t("导入用户") }}</el-button>
            <el-button v-permission="'system:user:export'" type="success" plain @click="doExport">{{ t("导出用户") }}</el-button>
            <a :href="templateUrl" class="text-xs underline">{{ t("下载模板") }}</a>
          </div>
        </template>
        <template #roleCodes="{ row }">
          <el-tag v-for="code in row.roleCodes" :key="code" size="small" class="mr-1">{{ roleName(code) }}</el-tag>
        </template>
        <template #menu="{ row }">
          <el-button v-permission="'system:user:reset-pwd'" link type="warning" @click="openReset(row as SystemUser)">{{ t("重置密码") }}</el-button>
        </template>
    </tvue-crud>

    <el-dialog v-model="resetVisible" :title="t('重置密码')" width="420px">
      <div class="text-xs mb-3">
        {{ resetTarget?.username }} · 密码至少 {{ policy.minLength }} 位，需字母与数字混合
      </div>
      <el-input v-model="resetPassword" type="password" show-password :placeholder="t('输入新密码')"/>
      <template #footer>
        <el-button @click="resetVisible = false">{{ t("取消") }}</el-button>
        <el-button type="primary" @click="submitReset">{{ t("确定重置") }}</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="importVisible" :title="t('导入用户')" width="460px">
      <el-upload
          drag
          accept=".xlsx"
          :auto-upload="false"
          :limit="1"
          :on-change="onFileChange"
      >
        <div class="text-sm">{{ t("选择 .xlsx 文件，或拖拽到此处") }}</div>
      </el-upload>
      <div v-if="importResult" class="mt-3 text-xs">
        <div>成功 {{ importResult.success }} 条，失败 {{ importResult.failed.length }} 条</div>
        <div v-for="(item, index) in importResult.failed" :key="index" class="mt-1">
          第 {{ item.row || '-' }} 行：{{ item.reason }}
        </div>
      </div>
      <template #footer>
        <el-button @click="importVisible = false">{{ t("关闭") }}</el-button>
        <el-button type="primary" :loading="importing" @click="submitImport">{{ t("开始导入") }}</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { t } from '@/locales'
import { crudPermission } from '../../utils/permission'
import { queryValue, useCrudSearch } from '@/utils/crud'
import { asCustomerChoices } from '@/utils/customer'
import {reactive, ref} from 'vue'
import {ElMessage, ElMessageBox} from 'element-plus'
import type {UploadFile} from 'element-plus'
import {
  createUser, deleteUser, exportUsersUrl, importUsers, listUsers,
  resetUserPassword, updateUser, userImportTemplateUrl,
  type CustomerItem, type DeptOption, type PasswordPolicy, type SystemUser, type UserPayload,
} from '@/api'
import { useRegistryStore } from '@/stores/registry'

// 前端权限码 → 后端操作映射由 store 提供；此处只装配 tvue-crud 的 option。
const data = ref<SystemUser[]>([])
const search = reactive<Record<string, unknown>>({})
const page = reactive({currentPage: 1, pageSize: 10, total: 0})
const permission = crudPermission({
  addBtn: 'system:user:create',
  editBtn: 'system:user:update',
  delBtn: 'system:user:delete',
})

const formOptions = reactive<{
  departments: DeptOption[];
  posts: Array<{ id: number; name: string }>;
  roles: Array<{ code: string; name: string }>;
  customers: CustomerItem[]
}>({
  departments: [], posts: [], roles: [], customers: [],
})
const policy = reactive<PasswordPolicy>({
  minLength: 8, requireComplex: true, historyLimit: 3,
  lockThreshold: 5, lockMinutes: 15, expireDays: 90,
})
const templateUrl = userImportTemplateUrl()

const roleName = (code: string): string =>
    formOptions.roles.find((item) => item.code === code)?.name || code

const option = reactive<Record<string, unknown>>({card: true, border: false, stripe: true, index: true, selection: false, searchMenuSpan: 24,
  column: [
    {label: t("用户名"), prop: 'username', search: true, editDisplay: false, width: 130, rules: [{ required: true, message: t('请输入用户名'), trigger: 'blur' }]},
    {label: t("密码"), prop: 'password', type: 'password', showPassword: true, hide: true, addDisplay: true, editDisplay: false, viewDisplay: false, rules: [
      { required: true, validator: (_rule: unknown, value: string, callback: (error?: Error) => void) => {
        const text = String(value || '')
        if (!text) return callback(new Error(t('请输入密码')))
        if (text.length < policy.minLength) return callback(new Error(t(`密码至少 ${policy.minLength} 位`)))
        if (policy.requireComplex && !(/[A-Za-z]/.test(text) && /\d/.test(text))) return callback(new Error(t('密码需同时包含字母和数字')))
        callback()
      }, trigger: 'blur' },
    ]},
    {label: t("归属客户"), prop: 'customerId', type: 'select', dicData: [], props: {label: 'name', value: 'id'}, order: 1, search: true, minWidth: 130, cascader: ['roleCodes'], rules: [{ required: true, message: t('请选择归属客户'), trigger: 'change' }]},
    {label: t("系统归属"), prop: 'subCode', addDisplay: false, editDisplay: false, width: 110},
    {label: t("管理账号"), prop: 'isSubsystemAdmin', type: 'switch', width: 90, value: false},
    {label: t("姓名"), prop: 'displayName', search: true},
    {label: t("部门"), prop: 'deptId', type: 'tree', dicData: [], props: {label: 'name', value: 'id'}, search: true, hide: true},
    // 候选由 syncRoleOptions 按归属客户从缓存注入；客户列的 cascader 已在 customerId 上声明，
    // 变更时由 onFormChange 重新注入（原 dicUrl 改缓存联动，避免每次打开表单重复请求）。
    {label: t("角色"), prop: 'roleCodes', type: 'select', multiple: true, dicData: [], props: {label: 'name', value: 'code'}, order: 2, minWidth: 160},
    {label: t("手机号"), prop: 'phone'},
    {label: t("邮箱"), prop: 'email'},
    {label: t("岗位"), prop: 'postIds', type: 'select', multiple: true, dicData: [], props: {label: 'name', value: 'id'}, hide: true},
    {label: t("状态"), prop: 'enabled', type: 'switch', value: true},
    {label: t("创建时间"), prop: 'createdAt', type: "date", addDisplay: false, editDisplay: false, width: 160},
  ],
})

const loadOptions = async (): Promise<void> => {
  // 表单选项与客户下拉走会话级缓存：部门/岗位/角色与客户数据写操作后由各管理页失效。
  const registryStore = useRegistryStore()
  const [options, result] = await Promise.all([registryStore.ensureFormOptions(), listUsers({page: 1, pageSize: 1})])
  formOptions.departments = options.departments
  formOptions.posts = options.posts
  formOptions.roles = options.roles
  if (result.pwdPolicy) Object.assign(policy, result.pwdPolicy)
  const columns = option.column as Array<Record<string, unknown>>
  const dept = columns.find((item) => item.prop === 'deptId')
  const roles = columns.find((item) => item.prop === 'roleCodes')
  const posts = columns.find((item) => item.prop === 'postIds')
  const customer = columns.find((item) => item.prop === 'customerId')
  if (dept) dept.dicData = options.departments
  if (roles) roles.dicData = options.roles
  if (posts) posts.dicData = options.posts
  if (customer) customer.dicData = asCustomerChoices(formOptions.customers, t)
  try {
    const customers = await registryStore.ensureCustomerOptions()
    formOptions.customers = customers.items
    if (customer) customer.dicData = asCustomerChoices(customers.items, t)
  } catch {
    // 无 system:customer:list 权限时降级：客户选项为空，由后端按操作者归属兜底
  }
}

/** 按归属客户注入角色下拉候选：走会话级键控缓存，同一客户只请求一次。 */
const syncRoleOptions = async (customerId: unknown): Promise<void> => {
  const id = Number(customerId || 0)
  const roles = id
    ? await useRegistryStore().ensureRoleOptions(id).catch(() => formOptions.roles)
    : formOptions.roles
  const column = (option.column as Array<Record<string, unknown>>).find((item) => item.prop === 'roleCodes')
  if (column) column.dicData = roles
}

const onFormChange = (form: Record<string, unknown>): void => {
  if ('customerId' in form) void syncRoleOptions(form.customerId)
}

const crudRef = ref<{ tableForm?: Record<string, unknown> }>()
const onBeforeOpen = (): void => {
  const form = crudRef.value?.tableForm
  if (form) void syncRoleOptions(form.customerId)
}

const fetchRows = async (paged: {
  currentPage: number;
  pageSize: number
}, params: Record<string, unknown>, done?: () => void): Promise<void> => {
  if (paged) {
    page.currentPage = paged.currentPage
    page.pageSize = paged.pageSize
  }
  try {
    const result = await listUsers({
      page: page.currentPage, pageSize: page.pageSize,
      keyword: queryValue(params, 'keyword', 'username', 'displayName'),
      customerId: params?.customerId,
      deptId: params?.deptId,
      enabled: params?.enabled,
    })
    data.value = result.items
    page.total = result.total
  } finally {
    done?.()
  }
}

const { onLoad, onSearchChange, onSearchReset } = useCrudSearch(fetchRows, page, search)

const onSave = async (form: UserPayload, done: () => void, loading?: () => void): Promise<void> => {
  try {
    await createUser(form)
    ElMessage.success(t("用户已创建"))
    done()
    await onLoad(page, search)
  } catch (error) {
    ElMessage.error((error as Error).message)
    loading?.()
  }
}

const onUpdate = async (
  form: UserPayload & { id: number },
  _index: number,
  done: () => void,
  loading?: () => void,
): Promise<void> => {
  try {
    const {id, ...payload} = form
    await updateUser(id, payload)
    ElMessage.success(t("用户已更新"))
    done?.()
    await onLoad(page, search)
  } catch (error) {
    ElMessage.error((error as Error).message)
    loading?.()
  }
}

const onDelete = async (row: SystemUser, index: number, done: () => void): Promise<void> => {
  try {
    await ElMessageBox.confirm(`${t('确认删除用户「')}${row.username}」？`, t("提示"), {type: 'warning'})
    await deleteUser(row.id)
    ElMessage.success(t("用户已删除"))
    done?.()
    await onLoad(page, search)
  } catch (error) {
    if ((error as Error).message !== 'cancel') ElMessage.error((error as Error).message)
  }
}

const resetVisible = ref(false)
const resetTarget = ref<SystemUser | null>(null)
const resetPassword = ref('')
const openReset = (row: SystemUser): void => {
  resetTarget.value = row
  resetPassword.value = ''
  resetVisible.value = true
}
const submitReset = async (): Promise<void> => {
  if (!resetTarget.value) return
  try {
    await resetUserPassword(resetTarget.value.id, resetPassword.value, true)
    ElMessage.success(t("密码已重置"))
    resetVisible.value = false
  } catch (error) {
    ElMessage.error((error as Error).message)
  }
}

const importVisible = ref(false)
const importing = ref(false)
const importFile = ref<File | null>(null)
const importResult = ref<{ success: number; failed: Array<{ row: number; reason: string }> } | null>(null)
const openImport = (): void => {
  importFile.value = null
  importResult.value = null
  importVisible.value = true
}
const onFileChange = (file: UploadFile): void => {
  importFile.value = file.raw || null
}
const submitImport = async (): Promise<void> => {
  if (!importFile.value) {
    ElMessage.warning(t("请先选择文件"))
    return
  }
  importing.value = true
  try {
    importResult.value = await importUsers(importFile.value)
    if (!importResult.value.failed.length) ElMessage.success(`${t('成功导入 ')}${importResult.value.success} 条`)
    await onLoad(page, search)
  } catch (error) {
    ElMessage.error((error as Error).message)
  } finally {
    importing.value = false
  }
}
const doExport = (): void => {
  window.location.assign(exportUsersUrl({
    keyword: search.keyword,
    customerId: search.customerId,
    deptId: search.deptId,
  }))
}

void loadOptions()
</script>
