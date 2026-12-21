import axios, { type AxiosRequestConfig, type AxiosResponse } from 'axios'
import {
  SCHOOL_API_BASE,
  type ApiResult,
  type CurrentUser,
  type MenuNode,
} from '@video-manager/shared'

export { SCHOOL_API_BASE }

/** 智慧校园业务接口（挂载在 /school/api 下）。 */
const http = axios.create({
  baseURL: SCHOOL_API_BASE,
  timeout: 20000,
  withCredentials: true,
})

/** 平台统一认证与字典接口（挂载在 /api 下，与校园子系统共享会话）。 */
const platformHttp = axios.create({
  baseURL: '/api',
  timeout: 20000,
  withCredentials: true,
})

let unauthorizedHandler: ((kicked?: boolean) => void) | null = null

export const setUnauthorizedHandler = (handler: ((kicked?: boolean) => void) | null): void => {
  unauthorizedHandler = handler
}

const attachUnauthorized = (client: typeof http): void => {
  client.interceptors.response.use(
    (response: AxiosResponse) => response,
    (error) => {
      if (error?.response?.status === 401) {
        // kicked=true 表示同账号新登录互踢，前端弹「已在其他设备登录」提示
        unauthorizedHandler?.(Boolean(error?.response?.data?.kicked))
      }
      return Promise.reject(error)
    },
  )
}
attachUnauthorized(http)
attachUnauthorized(platformHttp)

/** 统一响应契约（铁律 B1）：code === 0 成功，code === 1 业务失败。 */
const unwrap = <T>(response: AxiosResponse<ApiResult<T>>): T => {
  const { code, msg, data } = response.data
  if (code !== 0) throw new Error(msg || '请求失败')
  return data
}

const call = async <T>(client: typeof http, config: AxiosRequestConfig): Promise<T> =>
  unwrap<T>(await client.request<ApiResult<T>>(config))

const get = <T>(url: string, params?: Record<string, unknown>): Promise<T> =>
  call<T>(http, { url, method: 'GET', params })

const send = <T>(
  method: 'POST' | 'PUT' | 'DELETE',
  url: string,
  data?: Record<string, unknown>,
): Promise<T> => call<T>(http, { url, method, data })

/** 统一请求入口（与主系统 api.ts 同口径）：{ url, method, params, data }。 */
export const request = <T>(config: AxiosRequestConfig): Promise<T> => call<T>(http, config)

// ---------------------------------------------------------------------------
// 类型
// ---------------------------------------------------------------------------

/** 字段元数据：后端 schema 接口下发的表单/表格列描述。 */
export interface ResourceField {
  name: string
  label: string
  type: 'input' | 'textarea' | 'number' | 'switch' | 'date' | 'datetime' | 'time' | 'json' | 'select'
  required: boolean
  default: string
  advanced: boolean
  dictCode: string
  /** 外键指向的资源表名；为 null 表示不提供下拉候选。 */
  ref: string | null
  /** 枚举列的候选取值（取值 → 中文含义）；空数组表示不是枚举列。 */
  options: Array<{ value: string; label: string }>
}

/**
 * 资源的写按钮权限码映射，后端按 governance 登记状态下发（与 guard_write 判定同源）。
 * - 整体为 null：资源未登记功能权限码，按钮不做显隐限制；
 * - 各动作为页面级 `:list` 码：代理写能力，持页面权限即显示按钮；
 * - 各动作为显式写码（`school:<mod>:<res>:<action>`）：按当前用户持有码判定。
 */
export interface ResourceWritePermissions {
  create: string | null
  update: string | null
  delete: string | null
}

/** 资源目录项：一张表对应的可访问资源。 */
export interface ResourceMeta {
  name: string
  label: string
  domain: string
  url: string
  defaultSort: string
  fields: ResourceField[]
  permissions: ResourceWritePermissions | null
}

export interface DictItem {
  value: string
  label: string
  sortNo: number
}

export interface DictGroup {
  code: string
  name: string
  items: DictItem[]
}

/** 分页结果：后端统一返回 records / total / pageNum / pageSize。 */
export interface PageResult<T> {
  records: T[]
  total: number
  pageNum: number
  pageSize: number
}

export interface OptionItem {
  id: number
  label: string
}

// ---------------------------------------------------------------------------
// 会话与菜单
// ---------------------------------------------------------------------------

export const fetchCurrentUser = (): Promise<CurrentUser> => get<CurrentUser>('/auth/me')

/** 侧栏菜单：来自平台 sys_menu 的 school 子树，已按角色授权过滤。 */
export const fetchSchoolMenus = (): Promise<{ items: MenuNode[]; homeCode: string }> =>
  get<{ items: MenuNode[]; homeCode: string }>('/auth/menus')
    .then((data) => ({ items: data.items || [], homeCode: data.homeCode || '' }))

export const logoutCurrentUser = async (): Promise<void> => {
  await platformHttp.post('/auth/logout')
}

// ---------------- 通知中心（平台接口，共享会话） ----------------

export const getUnreadNoticeCount = (): Promise<{ count: number }> =>
  call<{ count: number }>(platformHttp, { url: '/system/notices/unread-count', method: 'GET' })

export const markNoticeRead = (id: number): Promise<{ id: number; read: boolean }> =>
  call<{ id: number; read: boolean }>(platformHttp, { url: `/system/notices/${id}/read`, method: 'POST' })

// ---------------------------------------------------------------------------
// 元数据
// ---------------------------------------------------------------------------

export const fetchResources = (): Promise<ResourceMeta[]> => get<ResourceMeta[]>('/meta/resources')

export const fetchDicts = (): Promise<DictGroup[]> => get<DictGroup[]>('/meta/dicts')

export const fetchNextCode = (ruleCode: string): Promise<{ code: string }> =>
  get<{ code: string }>('/sys/next-code', { ruleCode })

// ---------------------------------------------------------------------------
// 子系统自有管理（账号 / 角色 / 菜单授权）
// 主系统分配 school-admin 账号后，该账号在校务系统内完成用户与权限管理。
// 权限码：school:system:account:* / school:system:role:* / school:system:menu:*
// ---------------------------------------------------------------------------

/** 账号项：主系统分配的管理账号只读，本系统自建用户可增删查改。 */
export interface SchoolAccount {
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

/** 角色项：builtIn 为真表示平台模板角色，子系统侧只读。 */
export interface SchoolRole {
  id: number
  roleCode: string
  roleName: string
  dataScope: string
  sortNo: number
  enabled: boolean
  builtIn: boolean
  /** 主系统下发角色：授权由主系统控制，子系统只读。 */
  fromMain: boolean
  remark: string
  userCount: number
}

/** 菜单节点：菜单树与授权视图共用。 */
export interface SchoolMenuNode {
  id: number
  code: string
  title: string
  type: string
  path: string
  permission: string
  sort: number
  parentId?: number
  granted?: boolean
  children?: SchoolMenuNode[]
}

/** 账号可分配的角色选项（带勾选状态）。 */
export interface SchoolRoleOption {
  id: number
  roleCode: string
  roleName: string
  granted: boolean
  children?: SchoolRoleOption[]
}

/** 密码策略：后端 sys_config.security 下发，改配置即时生效。 */
export interface PasswordPolicy {
  minLength: number
  requireComplex: boolean
  historyLimit: number
  lockThreshold: number
  lockMinutes: number
  expireDays: number
}

/** 账号列表分页结果（与主系统 /api/system/users 契约一致）。 */
export interface SchoolAccountPage {
  items: SchoolAccount[]
  total: number
  page: number
  pageSize: number
  pwdPolicy: PasswordPolicy
}

/** 账号列表（分页）：页面主用，keyword 跨账号与姓名模糊匹配。 */
export const fetchSchoolAccountsPage = (
  params?: Record<string, unknown>,
): Promise<SchoolAccountPage> =>
  request<SchoolAccountPage>({ url: '/system-admin/users', method: 'GET', params })

/** 账号全量列表（兼容旧调用：内部自动翻页）。 */
export const fetchSchoolAccounts = async (
  params?: Record<string, unknown>,
): Promise<SchoolAccount[]> => {
  const items: SchoolAccount[] = []
  let page = 1
  let total = 0
  do {
    const result = await fetchSchoolAccountsPage({ ...(params || {}), page, pageSize: 200 })
    items.push(...(result.items || []))
    total = result.total || 0
    page += 1
  } while (items.length < total && page <= 20)
  return items
}

export const createSchoolAccount = (data: Record<string, unknown>): Promise<{ id: number }> =>
  request<{ id: number }>({ url: '/system-admin/users', method: 'POST', data })

export const updateSchoolAccount = (
  id: number,
  data: Record<string, unknown>,
): Promise<{ id: number }> =>
  request<{ id: number }>({ url: `/system-admin/users/${id}`, method: 'PUT', data })

export const deleteSchoolAccount = (id: number): Promise<{ id: number }> =>
  request<{ id: number }>({ url: `/system-admin/users/${id}`, method: 'DELETE' })

export const resetSchoolAccountPassword = (
  id: number,
  password: string,
): Promise<{ id: number }> =>
  request<{ id: number }>({
    url: `/system-admin/users/${id}/reset-password`, method: 'POST', data: { password },
  })

export const fetchSchoolAccountRoles = (id: number): Promise<SchoolRoleOption[]> =>
  request<{ items: SchoolRoleOption[] }>({ url: `/system-admin/users/${id}/roles`, method: 'GET' })
    .then((d) => d?.items || [])

export const assignSchoolAccountRoles = (
  id: number,
  roleIds: number[],
): Promise<{ userId: number }> =>
  request<{ userId: number }>({
    url: `/system-admin/users/${id}/roles`, method: 'PUT', data: { roleIds },
  })

/** 角色列表分页结果（与主系统 /api/system/roles 契约一致）。 */
export interface SchoolRolePage {
  items: SchoolRole[]
  total: number
  page: number
  pageSize: number
}

/** 角色列表（分页）：页面主用，keyword 跨角色编码与名称模糊匹配。 */
export const fetchSchoolRolesPage = (
  params?: Record<string, unknown>,
): Promise<SchoolRolePage> =>
  request<SchoolRolePage>({ url: '/system-admin/roles', method: 'GET', params })

/** 角色全量列表（兼容旧调用：内部按最大页长拉取）。 */
export const fetchSchoolRoles = async (
  params?: Record<string, unknown>,
): Promise<SchoolRole[]> => {
  const result = await fetchSchoolRolesPage({ ...(params || {}), page: 1, pageSize: 200 })
  return result.items || []
}

export const createSchoolRole = (data: Record<string, unknown>): Promise<{ id: number }> =>
  send<{ id: number }>('POST', '/system-admin/roles', data)

export const updateSchoolRole = (
  id: number,
  data: Record<string, unknown>,
): Promise<{ id: number }> => send<{ id: number }>('PUT', `/system-admin/roles/${id}`, data)

export const deleteSchoolRole = (id: number): Promise<{ id: number }> =>
  send<{ id: number }>('DELETE', `/system-admin/roles/${id}`)

export const fetchSchoolMenuTree = (): Promise<SchoolMenuNode[]> =>
  get<{ items: SchoolMenuNode[] }>('/system-admin/menus').then((d) => d?.items || [])

export const fetchSchoolRoleMenus = (roleId: number): Promise<SchoolMenuNode[]> =>
  get<{ items: SchoolMenuNode[] }>(`/system-admin/roles/${roleId}/menus`).then((d) => d?.items || [])

export const assignSchoolRoleMenus = (
  roleId: number,
  menuIds: number[],
): Promise<{ roleId: number }> =>
  send<{ roleId: number }>('PUT', `/system-admin/roles/${roleId}/menus`, { menuIds })

// ---------------------------------------------------------------------------
// 通用 CRUD（资源 URL 来自资源目录）
// ---------------------------------------------------------------------------

export const listResource = <T>(
  url: string,
  params?: Record<string, unknown>,
): Promise<PageResult<T>> => request<PageResult<T>>({ url, method: 'GET', params })

export const fetchResourceDetail = <T>(url: string, id: number): Promise<T> =>
  request<T>({ url: `${url}/${id}`, method: 'GET' })

export const createResource = (url: string, data: Record<string, unknown>): Promise<{ id: number }> =>
  request<{ id: number }>({ url, method: 'POST', data })

export const updateResource = (
  url: string,
  id: number,
  data: Record<string, unknown>,
): Promise<{ id: number }> => request<{ id: number }>({ url: `${url}/${id}`, method: 'PUT', data })

export const deleteResource = (url: string, id: number): Promise<{ id: number }> =>
  request<{ id: number }>({ url: `${url}/${id}`, method: 'DELETE' })

export const fetchResourceOptions = (
  url: string,
  params?: Record<string, unknown>,
): Promise<OptionItem[]> => request<OptionItem[]>({ url: `${url}/options`, method: 'GET', params })

// ---------------------------------------------------------------------------
// 业务接口
// ---------------------------------------------------------------------------

export interface DashboardStats {
  students: number
  teachers: number
  classes: number
  spaces: number
  schedules: number
  assets: number
  pendingRepairs: number
  pendingWarnings: number
  todoTasks: number
  myNotices: number
}

export interface DashboardData {
  stats: DashboardStats
  todos: Array<Record<string, unknown>>
  notices: Array<Record<string, unknown>>
  todaySchedule: Array<Record<string, unknown>>
  hotTopics: Array<Record<string, unknown>>
  term: Record<string, unknown> | null
}

export const fetchDashboard = (): Promise<DashboardData> => get<DashboardData>('/portal/dashboard')

export const fetchCalendar = (month: string): Promise<Record<string, unknown>> =>
  get<Record<string, unknown>>('/portal/calendar', { month })

export const fetchMessages = (): Promise<Record<string, unknown>> =>
  get<Record<string, unknown>>('/portal/messages')

export const fetchScheduleGrid = (params: Record<string, unknown>): Promise<Record<string, unknown>> =>
  get<Record<string, unknown>>('/edu/schedule/grid', params)

export const fetchScheduleConflicts = (params: Record<string, unknown>): Promise<Record<string, unknown>> =>
  get<Record<string, unknown>>('/edu/schedule/conflicts', params)

export const createSchedule = (data: Record<string, unknown>): Promise<Record<string, unknown>> =>
  send<Record<string, unknown>>('POST', '/edu/schedule', data)

export const adjustSchedule = (id: number, data: Record<string, unknown>): Promise<Record<string, unknown>> =>
  send<Record<string, unknown>>('POST', `/edu/schedule/${id}/adjust`, data)

export const swapSchedule = (data: Record<string, unknown>): Promise<Record<string, unknown>> =>
  send<Record<string, unknown>>('POST', '/edu/schedule/swap', data)

export const fetchCurrentTerm = (): Promise<Record<string, unknown>> =>
  get<Record<string, unknown>>('/edu/term/current')

export const fetchScoreStatistics = (params: Record<string, unknown>): Promise<Record<string, unknown>> =>
  get<Record<string, unknown>>('/edu/score/statistics', params)

export const fetchSpaceTree = (params?: Record<string, unknown>): Promise<Record<string, unknown>> =>
  get<Record<string, unknown>>('/spc/tree', params)

export const fetchSpaceDistribution = (params: Record<string, unknown>): Promise<Record<string, unknown>> =>
  get<Record<string, unknown>>('/spc/distribution', params)

export const fetchFlatRooms = (params?: Record<string, unknown>): Promise<Record<string, unknown>> =>
  get<Record<string, unknown>>('/spc/flatrooms', params)

export const fetchFloorPlan = (params: Record<string, unknown>): Promise<Record<string, unknown>> =>
  get<Record<string, unknown>>('/spc/floorplan', params)

export const fetchSpaceUsage = (params?: Record<string, unknown>): Promise<Record<string, unknown>> =>
  get<Record<string, unknown>>('/spc/usage', params)

export const fetchTodo = (params?: Record<string, unknown>): Promise<Record<string, unknown>> =>
  get<Record<string, unknown>>('/wf/todo', params)

export const handleTask = (
  id: number,
  data: Record<string, unknown>,
): Promise<Record<string, unknown>> =>
  send<Record<string, unknown>>('POST', `/wf/tasks/${id}/handle`, data)

export const fetchMyInstances = (params?: Record<string, unknown>): Promise<Record<string, unknown>> =>
  get<Record<string, unknown>>('/wf/instances/mine', params)

export const fetchInstanceDetail = (id: number): Promise<Record<string, unknown>> =>
  get<Record<string, unknown>>(`/wf/instances/${id}/detail`)

export const startInstance = (data: Record<string, unknown>): Promise<Record<string, unknown>> =>
  send<Record<string, unknown>>('POST', '/wf/instances/start', data)

export const fetchWorkflowStatistics = (): Promise<Record<string, unknown>> =>
  get<Record<string, unknown>>('/wf/statistics')

export const fetchCmsOverview = (): Promise<Record<string, unknown>> =>
  get<Record<string, unknown>>('/cms/overview')

export const fetchMyNotices = (): Promise<Record<string, unknown>> =>
  get<Record<string, unknown>>('/cms/notices/mine')

export const publishNotice = (data: Record<string, unknown>): Promise<Record<string, unknown>> =>
  send<Record<string, unknown>>('POST', '/cms/notices/publish', data)

export const readNotice = (id: number): Promise<Record<string, unknown>> =>
  send<Record<string, unknown>>('POST', `/cms/notices/${id}/read`)

export const fetchTopicDetail = (id: number): Promise<Record<string, unknown>> =>
  get<Record<string, unknown>>(`/cms/topics/${id}/detail`)

export const addComment = (id: number, data: Record<string, unknown>): Promise<Record<string, unknown>> =>
  send<Record<string, unknown>>('POST', `/cms/topics/${id}/comment`, data)

export const likeTopic = (id: number): Promise<Record<string, unknown>> =>
  send<Record<string, unknown>>('POST', `/cms/topics/${id}/like`)

export const fetchStudentOverview = (): Promise<Record<string, unknown>> =>
  get<Record<string, unknown>>('/stu/overview')

export const fetchMyChildren = (): Promise<Record<string, unknown>> =>
  get<Record<string, unknown>>('/stu/children')

export const fetchChildScores = (id: number): Promise<Record<string, unknown>> =>
  get<Record<string, unknown>>(`/stu/children/${id}/scores`)

export const fetchTodayAttendance = (params?: Record<string, unknown>): Promise<Record<string, unknown>> =>
  get<Record<string, unknown>>('/stu/attendance/today', params)

export const recordAttendance = (data: Record<string, unknown>): Promise<Record<string, unknown>> =>
  send<Record<string, unknown>>('POST', '/stu/attendance', data)

export const fetchAttendanceStatistics = (params?: Record<string, unknown>): Promise<Record<string, unknown>> =>
  get<Record<string, unknown>>('/stu/attendance/statistics', params)

export const fetchAssetOverview = (): Promise<Record<string, unknown>> =>
  get<Record<string, unknown>>('/ast/overview')

export const fetchRepairOverview = (): Promise<Record<string, unknown>> =>
  get<Record<string, unknown>>('/proc/repair/overview')

/** 待缴费账单（供收费登记选择，避免人工输入账单 ID）。 */
export interface PendingBill {
  id: number
  bill_no: string
  student_name: string
  student_no: string
  amount: number
  discount: number
  actual_amount: number
  outstanding: number
  status: string
}

export const fetchPendingBills = (): Promise<PendingBill[]> =>
  get<PendingBill[]>('/fin/bill-pending')

export const fetchMyRepairOrders = (): Promise<Array<Record<string, unknown>>> =>
  get<Array<Record<string, unknown>>>('/proc/repair/my-orders')

/** 可派单的维修工候选（工号 / 显示名 / 角色）。 */
export interface RepairWorker {
  id: number
  displayName: string
  username: string
  roleName: string
}

export const fetchRepairWorkers = (): Promise<RepairWorker[]> =>
  get<RepairWorker[]>('/proc/repair/workers')

export const dispatchRepair = (id: number, data: Record<string, unknown>): Promise<Record<string, unknown>> =>
  send<Record<string, unknown>>('POST', `/proc/repair/${id}/dispatch`, data)

export const finishRepair = (id: number, data: Record<string, unknown>): Promise<Record<string, unknown>> =>
  send<Record<string, unknown>>('POST', `/proc/repair/${id}/finish`, data)

export const confirmRepair = (id: number, data: Record<string, unknown>): Promise<Record<string, unknown>> =>
  send<Record<string, unknown>>('POST', `/proc/repair/${id}/confirm`, data)

export const fetchSecurityOverview = (): Promise<Record<string, unknown>> =>
  get<Record<string, unknown>>('/sec/overview')

export const registerVisitor = (data: Record<string, unknown>): Promise<Record<string, unknown>> =>
  send<Record<string, unknown>>('POST', '/sec/visitors/register', data)

export const visitorLeave = (id: number): Promise<Record<string, unknown>> =>
  send<Record<string, unknown>>('POST', `/sec/visitors/${id}/leave`)

export const reportIncident = (data: Record<string, unknown>): Promise<Record<string, unknown>> =>
  send<Record<string, unknown>>('POST', '/sec/incidents/report', data)

export const rectifyHazard = (id: number, data: Record<string, unknown>): Promise<Record<string, unknown>> =>
  send<Record<string, unknown>>('POST', `/sec/hazards/${id}/rectify`, data)

export const fetchAccessStatistics = (params?: Record<string, unknown>): Promise<Record<string, unknown>> =>
  get<Record<string, unknown>>('/sec/access/statistics', params)

export const fetchEcardOverview = (): Promise<Record<string, unknown>> =>
  get<Record<string, unknown>>('/ecard/overview')

/** 我的一卡通账户（后端返回数组，通常只有一张卡）。 */
export const fetchMyEcardAccount = (): Promise<Array<Record<string, unknown>>> =>
  get<Array<Record<string, unknown>>>('/ecard/account/mine')

export const fetchMyTransactions = (params?: Record<string, unknown>): Promise<Array<Record<string, unknown>>> =>
  get<Array<Record<string, unknown>>>('/ecard/txn/my', params)

export const fetchMySubsidies = (): Promise<Array<Record<string, unknown>>> =>
  get<Array<Record<string, unknown>>>('/ecard/subsidy/my')

export const topupEcard = (data: Record<string, unknown>): Promise<Record<string, unknown>> =>
  send<Record<string, unknown>>('POST', '/ecard/topup', data)

export const fetchMerchantStatistics = (): Promise<Record<string, unknown>> =>
  get<Record<string, unknown>>('/ecard/merchant/statistics')

export const fetchReconcileDiff = (params?: Record<string, unknown>): Promise<Record<string, unknown>> =>
  get<Record<string, unknown>>('/ecard/reconcile/diff', params)

export const fetchFinanceOverview = (): Promise<Record<string, unknown>> =>
  get<Record<string, unknown>>('/fin/overview')

export const generateBills = (data: Record<string, unknown>): Promise<Record<string, unknown>> =>
  send<Record<string, unknown>>('POST', '/fin/bills/generate', data)

export const collectPayment = (data: Record<string, unknown>): Promise<Record<string, unknown>> =>
  send<Record<string, unknown>>('POST', '/fin/payments/collect', data)

export const fetchArrears = (params?: Record<string, unknown>): Promise<Array<Record<string, unknown>>> =>
  get<Array<Record<string, unknown>>>('/fin/arrear-list', params)

export const notifyArrears = (id: number): Promise<Record<string, unknown>> =>
  send<Record<string, unknown>>('POST', `/fin/arrears/${id}/notify`)

export const fetchDashboardBoard = (): Promise<Record<string, unknown>> =>
  get<Record<string, unknown>>('/dwt/dashboard/overview')

export const fetchWarnings = (params?: Record<string, unknown>): Promise<Array<Record<string, unknown>>> =>
  get<Array<Record<string, unknown>>>('/dwt/warnings', params)

export const handleWarning = (id: number, data: Record<string, unknown>): Promise<Record<string, unknown>> =>
  send<Record<string, unknown>>('POST', `/dwt/warnings/${id}/handle`, data)

export const fetchIndicators = (): Promise<Record<string, unknown>> =>
  get<Record<string, unknown>>('/dwt/indicator-list')

export const fetchReports = (params?: Record<string, unknown>): Promise<Record<string, unknown>> =>
  get<Record<string, unknown>>('/dwt/report-list', params)

export const fetchPlatformOverview = (): Promise<Record<string, unknown>> =>
  get<Record<string, unknown>>('/sys/overview')

export const fetchOrgTree = (): Promise<Array<Record<string, unknown>>> =>
  get<Array<Record<string, unknown>>>('/sys/orgs/tree')

export const fetchDictOptions = (dictCode = ''): Promise<DictGroup[]> =>
  get<DictGroup[]>('/sys/dict/options', { dictCode })

export const updateSchoolProfile = (data: Record<string, unknown>): Promise<Record<string, unknown>> =>
  send<Record<string, unknown>>('POST', '/sys/profile/update', data)

// ---------------------------------------------------------------------------
// 平台统一认证（共享会话）
// ---------------------------------------------------------------------------

export interface AuthConfig {
  captchaEnabled: boolean
  captchaType: string
  registrationEnabled: boolean
}

/** aj-captcha 协议：成功 repCode = 0000，不是平台的 {code} 结构。 */
export interface CaptchaResponse {
  repCode: string
  repMsg: string
  repData?: {
    originalImageBase64: string
    jigsawImageBase64?: string
    wordList?: string[]
    token: string
    secretKey: string
    captchaVerification?: string
  }
}

const rawCall = async <T>(client: typeof platformHttp, config: AxiosRequestConfig): Promise<T> =>
  (await client.request<T>(config)).data

export const getAuthConfig = (subsystem = 'school'): Promise<AuthConfig> =>
  call<AuthConfig>(platformHttp, { url: '/auth/config', method: 'GET', params: { subsystem } })

export const platformLogin = (
  username: string,
  password: string,
  captchaVerification?: string,
): Promise<CurrentUser> =>
  call<CurrentUser>(platformHttp, {
    url: '/auth/login',
    method: 'POST',
    // 复用平台统一认证，显式带子系统标识，便于登录审计归到 school。
    data: { username, password, captchaVerification, subsystem: 'school' },
  })

export const captchaGet = (subsystem = 'school'): Promise<CaptchaResponse> =>
  rawCall<CaptchaResponse>(platformHttp, {
    url: '/captcha/get', method: 'POST', data: { subsystem },
  })

export const captchaCheck = (
  token: string,
  pointJson: string,
  subsystem = 'school',
): Promise<CaptchaResponse> =>
  rawCall<CaptchaResponse>(platformHttp, {
    url: '/captcha/check', method: 'POST', data: { token, pointJson, subsystem },
  })
