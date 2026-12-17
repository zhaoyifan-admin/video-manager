import { t } from '@/locales'
import axios, { type AxiosError, type AxiosRequestConfig } from 'axios'
import type { ApiResult, CurrentUser, MenuNode } from '@video-manager/shared'

// 平台接口统一挂在根 /api；视频子系统接口在 /video/api，不属于本前端。
const http = axios.create({
  baseURL: '/api',
  timeout: 10000,
})

let onUnauthorized: ((kicked?: boolean) => void) | null = null
export const setUnauthorizedHandler = (fn: ((kicked?: boolean) => void) | null): void => {
  onUnauthorized = fn
}

// 契约：{ code, msg, data }，code === 0 表示成功。
// 标记 _raw 的请求（如滑块验证码 aj-captcha 协议 {repCode,repData}）直接返回原始 body。
http.interceptors.response.use(
  (resp) => {
    const body = resp.data as ApiResult<unknown>
    if ((resp.config as RequestConfig)?._raw) return resp.data as never
    if (body && body.code === 0) return body.data as never
    return Promise.reject(new Error(body?.msg || t('请求失败')))
  },
  (err: AxiosError<ApiResult<unknown>>) => {
    const config = err.config as RequestConfig | undefined
    if (err.response?.status === 401 && !config?._skipAuthRedirect) {
      // kicked=true 表示同账号新登录互踢，前端弹「已在其他设备登录」提示
      onUnauthorized?.(Boolean(err.response.data?.kicked))
    }
    return Promise.reject(new Error(err.response?.data?.msg || t('网络错误，请确认后端服务已启动')))
  },
)

type RequestConfig = AxiosRequestConfig & { _raw?: boolean; _skipAuthRedirect?: boolean }

const request = <T>(config: RequestConfig): Promise<T> =>
  http.request<T>(config as AxiosRequestConfig) as unknown as Promise<T>

export interface AuthConfig {
  registrationEnabled: boolean
  maxVideosPerUser: number
  captchaEnabled: boolean
  captchaType: string
}

/** 行为验证码接口响应（aj-captcha 协议：滑块与文字点选共用） */
export interface CaptchaResponse {
  repCode: string
  repMsg: string
  repData?: {
    originalImageBase64: string
    jigsawImageBase64?: string
    wordList?: string[]
    token: string
    secretKey: string
    result?: boolean
    captchaVerification?: string
  }
}

export interface MenuResponse {
  items: MenuNode[]
  /** 后端配置的主页菜单编码；未配置时前端回退到内置编码 */
  homeCode?: string
}

export interface PermissionResponse {
  roles: string[]
  items: string[]
}

/** 公开配置按子系统读取：题型在子系统管理页的新增/编辑表单里配置。 */
export const getAuthConfig = (subsystem = 'main'): Promise<AuthConfig> =>
  request<AuthConfig>({
    url: '/auth/config', method: 'GET', params: { subsystem }, _skipAuthRedirect: true,
  })

export const login = (username: string, password: string, captchaVerification?: string): Promise<CurrentUser> =>
  request<CurrentUser>({
    url: '/auth/login',
    method: 'POST',
    data: { username, password, captchaVerification },
    _skipAuthRedirect: true,
  })

// ---------------- 行为验证码（滑块 / 文字点选） ----------------
export const captchaGet = (subsystem = 'main'): Promise<CaptchaResponse> =>
  request<CaptchaResponse>({ url: '/captcha/get', method: 'POST', _raw: true, data: { subsystem } })

export const captchaCheck = (token: string, pointJson: string, subsystem = 'main'): Promise<CaptchaResponse> =>
  request<CaptchaResponse>({
    url: '/captcha/check', method: 'POST', _raw: true,
    data: { token, pointJson, subsystem },
  })

export const captchaVerify = (captchaVerification: string): Promise<CaptchaResponse> =>
  request<CaptchaResponse>({
    url: '/captcha/verify', method: 'POST', _raw: true,
    data: { captchaVerification },
  })

export const logout = (): Promise<void> =>
  request<void>({ url: '/auth/logout', method: 'POST', _skipAuthRedirect: true })

export const getMe = (): Promise<CurrentUser> =>
  request<CurrentUser>({ url: '/auth/me', method: 'GET', _skipAuthRedirect: true })

// ---------------- 用户级偏好（工作台组件布局等，按账号持久化） ----------------
export interface WorkbenchWidgetState {
  /** 组件键：与前端 WIDGET_DEFS 注册表对齐；未知键由前端丢弃 */
  key: string
  enabled: boolean
  /** 占位跨度：1 = 半宽，2 = 整行；缺省回落注册表默认值 */
  span?: 1 | 2
  /** 顶部色条颜色（'' = 默认无色条）；Gitee 式组件个性化 */
  color?: string
}

export interface UserPreferences {
  workbench?: { widgets?: WorkbenchWidgetState[] }
}

export const getMyPreferences = (): Promise<{ preferences: UserPreferences }> =>
  request<{ preferences: UserPreferences }>({ url: '/system/users/me/preferences', method: 'GET' })

export const saveMyPreferences = (preferences: UserPreferences): Promise<{ preferences: UserPreferences }> =>
  request<{ preferences: UserPreferences }>({ url: '/system/users/me/preferences', method: 'PUT', data: { preferences } })

export const getSystemMenus = (): Promise<MenuResponse> =>
  request<MenuResponse>({ url: '/system/menus', method: 'GET' })

export const getSystemPermissions = (): Promise<PermissionResponse> =>
  request<PermissionResponse>({ url: '/system/permissions', method: 'GET' })

// ---------------- P1 组织与权限 ----------------
export interface PageResult<T> {
  items: T[]
  total: number
  page: number
  pageSize: number
  pwdPolicy?: PasswordPolicy
}

export interface PasswordPolicy {
  minLength: number
  requireComplex: boolean
  historyLimit: number
  lockThreshold: number
  lockMinutes: number
  expireDays: number
}

export interface SystemUser {
  id: number
  customerId: number
  subCode: string
  isSubsystemAdmin: boolean
  username: string
  displayName: string
  phone: string
  email: string
  deptId: number
  deptName: string
  primaryRole: string
  roleCodes: string[]
  postNames: string
  enabled: boolean
  createdAt: string | null
  pwdUpdatedAt: string | null
  forcePwd: boolean
  locked: boolean
}

export interface UserPayload {
  username?: string
  password?: string
  customerId?: number
  subCode?: string
  isSubsystemAdmin?: boolean
  displayName: string
  phone?: string
  email?: string
  deptId?: number
  enabled?: boolean
  forcePwd?: boolean
  roleCodes?: string[]
  postIds?: number[]
}

export interface SystemRole {
  id: number
  customerId: number
  subCode: string
  roleCode: string
  roleName: string
  dataScope: 'ALL' | 'DEPT' | 'DEPT_TREE' | 'SELF' | 'CUSTOM'
  sortNo: number
  enabled: boolean
  builtIn: boolean
  remark: string
  userCount: number
}

export interface MenuButton {
  id: number
  code: string
  desc: string
  i18n?: Record<string, string>
}

export interface MenuItem {
  id: number
  code: string
  parentId: number
  type: 'DIR' | 'MENU' | 'BUTTON'
  title: string
  i18n?: Record<string, string>
  path: string
  componentKey: string
  componentPath?: string
  redirectPath: string
  icon: string
  permission: string
  linkUrl: string
  visible: boolean
  cache: boolean
  sortNo: number
  enabled: boolean
  subCode: string
  isHome?: boolean
  buttons: MenuButton[]
  children: MenuItem[]
}

/** 组件标识注册表项：菜单「组件标识」下拉的数据源，按系统隔离。 */
export interface ComponentItem {
  id: number
  subCode: string
  componentKey: string
  componentPath: string
  pathType: 'DIR' | 'MENU'
  label: string
  sortNo: number
  enabled: boolean
}

export interface ComponentOption {
  value: string
  label: string
  path?: string
  pathType?: 'DIR' | 'MENU'
}

export interface SubsystemChoice {
  code: string
  name: string
}

export interface DeptItem {
  id: number
  code: string
  parentId: number
  ancestorPath: string
  name: string
  shortName: string
  category: string
  nature: string
  deptLevel: string
  region: string
  contact: string
  phone: string
  email: string
  fax: string
  zipCode: string
  icon: string
  address: string
  remark: string
  leaderUserId: number
  sortNo: number
  enabled: boolean
  userCount: number
  children: DeptItem[]
}

export interface PostItem {
  id: number
  code: string
  name: string
  sortNo: number
  enabled: boolean
  remark: string
  userCount: number
}

/** 子系统登记项：系统切换器卡片的数据契约，字段与后端 _subsystem 对应。 */
export interface SubsystemItem {
  id: number
  code: string
  name: string
  shortName: string
  /** 名称/简称译文：语言代码 → 译文，中文源仍在 name/shortName 字段。 */
  i18n?: { name?: Record<string, string>; shortName?: Record<string, string> }
  description: string
  path: string
  icon: string
  accent: string
  accent2: string
  enabled: boolean
  group: '接入系统' | '规划中'
  badge: string
  sortNo: number
  captchaType: string
  /** 当前登录客户是否已订阅该子系统（平台方恒 true），与后端 _subsystem 对应。 */
  subscribed: boolean
}

/** 部门树节点：/system/options 的 departments 按 parentId/children 组织为树。 */
export interface DeptOption {
  id: number
  code: string
  name: string
  parentId: number
  children: DeptOption[]
}

export interface FormOptions {
  departments: DeptOption[]
  posts: Array<{ id: number; code: string; name: string }>
  roles: Array<{ code: string; name: string; builtIn: boolean }>
}

/** 国际化语言注册表项：builtIn 的中英文不可删除；enabled 决定是否进入切换列表。 */
export interface LanguageItem {
  id: number
  code: string
  name: string
  short: string
  sortNo: number
  builtIn: boolean
  enabled: boolean
  translationCount: number
}

export interface LanguagePayload {
  code?: string
  name: string
  short?: string
  sortNo?: number
  enabled?: boolean
}

export interface ImportResult {
  success: number
  failed: Array<{ row: number; reason: string }>
}

const query = (params: Record<string, unknown>): string => {
  const search = new URLSearchParams()
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== '') search.append(key, String(value))
  })
  const text = search.toString()
  return text ? `?${text}` : ''
}

export const listUsers = (params: Record<string, unknown>): Promise<PageResult<SystemUser>> =>
  request<PageResult<SystemUser>>({ url: `/system/users${query(params)}`, method: 'GET' })

export const createUser = (data: UserPayload): Promise<{ id: number }> =>
  request<{ id: number }>({ url: '/system/users', method: 'POST', data })

export const updateUser = (id: number, data: UserPayload): Promise<{ id: number }> =>
  request<{ id: number }>({ url: `/system/users/${id}`, method: 'PUT', data })

export const deleteUser = (id: number): Promise<void> =>
  request<void>({ url: `/system/users/${id}`, method: 'DELETE' })

export const resetUserPassword = (id: number, password: string, forcePwd = false): Promise<void> =>
  request<void>({ url: `/system/users/${id}/reset-password`, method: 'POST', data: { password, forcePwd } })

export const importUsers = (file: File): Promise<ImportResult> => {
  const form = new FormData()
  form.append('file', file)
  return request<ImportResult>({
    url: '/system/users/import', method: 'POST', data: form,
    headers: { 'Content-Type': 'multipart/form-data' },
  })
}

export const exportUsersUrl = (params: Record<string, unknown>): string =>
  `/api/system/users/export${query(params)}`

export const userImportTemplateUrl = (): string => '/api/system/users/template'

export const listRoles = (params: Record<string, unknown>): Promise<PageResult<SystemRole>> =>
  request<PageResult<SystemRole>>({ url: `/system/roles${query(params)}`, method: 'GET' })

/** 角色归属树：客户 → 该客户有权限的归属系统。 */
export interface RoleScopeSystemNode {
  subCode: string
  subName: string
  roleCount: number
}

/** 角色归属树的客户节点。 */
export interface RoleScopeCustomerNode {
  customerId: number
  customerName: string
  isPlatform: boolean
  roleCount: number
  children: RoleScopeSystemNode[]
}

export const listRoleScopeTree = (): Promise<{ items: RoleScopeCustomerNode[] }> =>
  request<{ items: RoleScopeCustomerNode[] }>({ url: '/system/roles/scope-tree', method: 'GET' })

export const createRole = (data: Record<string, unknown>): Promise<{ id: number; subCode: string }> =>
  request<{ id: number; subCode: string }>({ url: '/system/roles', method: 'POST', data })

export const updateRole = (id: number, data: Record<string, unknown>): Promise<{ id: number; subCode: string }> =>
  request<{ id: number; subCode: string }>({ url: `/system/roles/${id}`, method: 'PUT', data })

export const deleteRole = (id: number): Promise<void> =>
  request<void>({ url: `/system/roles/${id}`, method: 'DELETE' })

export interface GrantedMenu {
  id: number
  code: string
  type: string
  title: string
  parentId: number
  permission: string
  granted: boolean
}

export const getRoleMenus = (id: number): Promise<{ items: GrantedMenu[] }> =>
  request<{ items: GrantedMenu[] }>({ url: `/system/roles/${id}/menus`, method: 'GET' })

export const assignRoleMenus = (id: number, menuIds: number[]): Promise<void> =>
  request<void>({ url: `/system/roles/${id}/menus`, method: 'PUT', data: { menuIds } })

export interface GrantedDept {
  id: number
  code: string
  name: string
  parentId: number
  granted: boolean
}

export const getRoleDepts = (id: number): Promise<{ items: GrantedDept[] }> =>
  request<{ items: GrantedDept[] }>({ url: `/system/roles/${id}/depts`, method: 'GET' })

export const assignRoleDepts = (id: number, deptIds: number[]): Promise<void> =>
  request<void>({ url: `/system/roles/${id}/depts`, method: 'PUT', data: { deptIds } })

export const listMenus = (subCode?: string): Promise<{
  items: MenuItem[]
  componentWhitelist: string[]
  componentOptions: Record<string, ComponentOption[]>
  subsystems: SubsystemChoice[]
  menuTypes: string[]
  homeCode?: string
}> => request({
  url: `/system/menus/tree${subCode ? `?subCode=${encodeURIComponent(subCode)}` : ''}`, method: 'GET',
})

export const listComponents = (params: Record<string, unknown>): Promise<{
  items: ComponentItem[]
  total: number
  page: number
  pageSize: number
  subsystems: SubsystemChoice[]
}> => request({ url: `/system/components${query(params)}`, method: 'GET' })

export const getComponentOptions = (
  subCode: string,
  pathType?: 'DIR' | 'MENU',
): Promise<{
  items: ComponentOption[]
  subCode: string
  pathType: string
}> => request({ url: `/system/components/options${query({ subCode, pathType })}`, method: 'GET' })

export const getComponentViewPaths = (
  subCode: string,
  pathType: 'DIR' | 'MENU',
): Promise<{
  items: Array<{ value: string; label: string }>
  subCode: string
  pathType: string
}> => request({ url: `/system/components/view-paths${query({ subCode, pathType })}`, method: 'GET' })

export const createComponent = (data: Record<string, unknown>): Promise<{ id: number }> =>
  request<{ id: number }>({ url: '/system/components', method: 'POST', data })

export const updateComponent = (id: number, data: Record<string, unknown>): Promise<{ id: number }> =>
  request<{ id: number }>({ url: `/system/components/${id}`, method: 'PUT', data })

export const deleteComponent = (id: number): Promise<void> =>
  request<void>({ url: `/system/components/${id}`, method: 'DELETE' })

export const createMenu = (data: Record<string, unknown>): Promise<{ id: number }> =>
  request<{ id: number }>({ url: '/system/menus', method: 'POST', data })

export const updateMenu = (id: number, data: Record<string, unknown>): Promise<{ id: number }> =>
  request<{ id: number }>({ url: `/system/menus/${id}`, method: 'PUT', data })

export const deleteMenu = (id: number): Promise<void> =>
  request<void>({ url: `/system/menus/${id}`, method: 'DELETE' })

// ---------------- 国际化管理 ----------------
export const listLanguages = (): Promise<{ items: LanguageItem[]; builtInCodes: string[] }> =>
  request<{ items: LanguageItem[]; builtInCodes: string[] }>({ url: '/system/languages', method: 'GET' })

export const createLanguage = (data: LanguagePayload): Promise<{ code: string }> =>
  request<{ code: string }>({ url: '/system/languages', method: 'POST', data })

export const updateLanguage = (id: number, data: LanguagePayload): Promise<{ code: string }> =>
  request<{ code: string }>({ url: `/system/languages/${id}`, method: 'PUT', data })

export const deleteLanguage = (id: number): Promise<void> =>
  request<void>({ url: `/system/languages/${id}`, method: 'DELETE' })

export const importLanguages = (file: File): Promise<ImportResult> => {
  const form = new FormData()
  form.append('file', file)
  return request<ImportResult>({
    url: '/system/languages/import', method: 'POST', data: form,
    headers: { 'Content-Type': 'multipart/form-data' },
    timeout: 0,
  })
}

/** 浏览器直接下载，保留后端下发的文件名。 */
export const languageTemplateUrl = (): string => '/api/system/languages/template'

export const listDepartments = (): Promise<{ items: DeptItem[] }> =>
  request<{ items: DeptItem[] }>({ url: '/system/departments', method: 'GET' })

export const createDepartment = (data: Record<string, unknown>): Promise<{ id: number }> =>
  request<{ id: number }>({ url: '/system/departments', method: 'POST', data })

export const updateDepartment = (id: number, data: Record<string, unknown>): Promise<{ id: number }> =>
  request<{ id: number }>({ url: `/system/departments/${id}`, method: 'PUT', data })

export const deleteDepartment = (id: number): Promise<void> =>
  request<void>({ url: `/system/departments/${id}`, method: 'DELETE' })

export const listPosts = (params: Record<string, unknown>): Promise<PageResult<PostItem>> =>
  request<PageResult<PostItem>>({ url: `/system/posts${query(params)}`, method: 'GET' })

export const createPost = (data: Record<string, unknown>): Promise<{ id: number }> =>
  request<{ id: number }>({ url: '/system/posts', method: 'POST', data })

export const updatePost = (id: number, data: Record<string, unknown>): Promise<{ id: number }> =>
  request<{ id: number }>({ url: `/system/posts/${id}`, method: 'PUT', data })

export const deletePost = (id: number): Promise<void> =>
  request<void>({ url: `/system/posts/${id}`, method: 'DELETE' })

/** 切换器读取：仅返回已登记且启用的子系统，无需额外权限码。 */
export const listActiveSubsystems = (): Promise<{ items: SubsystemItem[] }> =>
  request<{ items: SubsystemItem[] }>({ url: '/system/subsystems/active', method: 'GET' })

export const listSubsystems = (params: Record<string, unknown>): Promise<PageResult<SubsystemItem>> =>
  request<PageResult<SubsystemItem>>({ url: `/system/subsystems${query(params)}`, method: 'GET' })

export const createSubsystem = (data: Record<string, unknown>): Promise<{ id: number }> =>
  request<{ id: number }>({ url: '/system/subsystems', method: 'POST', data })

export const updateSubsystem = (id: number, data: Record<string, unknown>): Promise<{ id: number }> =>
  request<{ id: number }>({ url: `/system/subsystems/${id}`, method: 'PUT', data })

export const deleteSubsystem = (id: number): Promise<void> =>
  request<void>({ url: `/system/subsystems/${id}`, method: 'DELETE' })

export const getFormOptions = (): Promise<FormOptions> =>
  request<FormOptions>({ url: '/system/options', method: 'GET' })

/** 用户管理角色下拉候选：目标客户名下主系统建立 + 登记启用的角色（后端 role_options 口径）。 */
export const getRoleOptions = (
  customerId: number,
): Promise<Array<{ code: string; name: string; subCode: string }>> =>
  request({ url: `/system/roles/options${query({ customerId })}`, method: 'GET' })

export const getSecurityPolicy = (): Promise<PasswordPolicy> =>
  request<PasswordPolicy>({ url: '/system/security-policy', method: 'GET' })

// ---------------- P2 基础设施：字典 / 参数 / 通知公告 ----------------
export interface DictType {
  id: number
  code: string
  name: string
  enabled: boolean
  remark: string
  itemCount: number
  i18n?: Record<string, string>
}

export interface DictItem {
  id: number
  dictTypeId: number
  dictCode: string
  value: string
  label: string
  sortNo: number
  enabled: boolean
  i18n?: Record<string, string>
}

export interface DictOptionSet {
  code: string
  name: string
  items: Array<{ value: string; label: string }>
}

export interface ConfigItem {
  id: number
  key: string
  value: string
  group: string
  valueType: 'string' | 'number' | 'bool' | 'json'
  cache: boolean
  remark: string
  builtIn: boolean
}

export interface NoticeItem {
  id: number
  title: string
  contentMd: string
  noticeType: 'NOTICE' | 'ANNOUNCEMENT'
  publishAt: string | null
  withdrawAt: string | null
  status: 'DRAFT' | 'SCHEDULED' | 'PUBLISHED' | 'WITHDRAWN'
  publisherName: string
  readCount: number
  customerId?: number
  subCode?: string
}

export interface MyNoticeItem extends NoticeItem {
  read: boolean
}

export const listDictTypes = (params: Record<string, unknown>): Promise<PageResult<DictType>> =>
  request<PageResult<DictType>>({ url: `/system/dict-types${query(params)}`, method: 'GET' })

export const createDictType = (data: Record<string, unknown>): Promise<{ id: number }> =>
  request<{ id: number }>({ url: '/system/dict-types', method: 'POST', data })

export const updateDictType = (id: number, data: Record<string, unknown>): Promise<{ id: number }> =>
  request<{ id: number }>({ url: `/system/dict-types/${id}`, method: 'PUT', data })

export const deleteDictType = (id: number): Promise<void> =>
  request<void>({ url: `/system/dict-types/${id}`, method: 'DELETE' })

export const listDictItems = (params: Record<string, unknown>): Promise<PageResult<DictItem>> =>
  request<PageResult<DictItem>>({ url: `/system/dict-items${query(params)}`, method: 'GET' })

export const createDictItem = (data: Record<string, unknown>): Promise<{ id: number }> =>
  request<{ id: number }>({ url: '/system/dict-items', method: 'POST', data })

export const updateDictItem = (id: number, data: Record<string, unknown>): Promise<{ id: number }> =>
  request<{ id: number }>({ url: `/system/dict-items/${id}`, method: 'PUT', data })

export const deleteDictItem = (id: number): Promise<void> =>
  request<void>({ url: `/system/dict-items/${id}`, method: 'DELETE' })

export const getDictOptions = (dictCode?: string, lang?: string): Promise<{ items: DictOptionSet[] }> =>
  request<{ items: DictOptionSet[] }>({
    url: `/system/dict/options${query({ ...(dictCode ? { dictCode } : {}), ...(lang ? { lang } : {}) })}`,
    method: 'GET',
  })

export const refreshDictCache = (): Promise<{ refreshed: boolean }> =>
  request<{ refreshed: boolean }>({ url: '/system/dict/refresh', method: 'POST' })

/** 主系统（管理控制台）验证码题型：存 sys_config，不对应 sys_subsystem 记录。 */
export const getMainCaptchaType = (): Promise<{ captchaType: string }> =>
  request<{ captchaType: string }>({ url: '/system/configs/captcha-type', method: 'GET' })

export const updateMainCaptchaType = (captchaType: string): Promise<{ captchaType: string }> =>
  request<{ captchaType: string }>({
    url: '/system/configs/captcha-type', method: 'PUT', data: { captchaType },
  })

export const listConfigs = (params: Record<string, unknown>): Promise<PageResult<ConfigItem>> =>
  request<PageResult<ConfigItem>>({ url: `/system/configs${query(params)}`, method: 'GET' })

export const createConfig = (data: Record<string, unknown>): Promise<{ key: string }> =>
  request<{ key: string }>({ url: '/system/configs', method: 'POST', data })

export const updateConfig = (id: number, data: Record<string, unknown>): Promise<{ id: number }> =>
  request<{ id: number }>({ url: `/system/configs/${id}`, method: 'PUT', data })

export const deleteConfig = (id: number): Promise<void> =>
  request<void>({ url: `/system/configs/${id}`, method: 'DELETE' })

export const refreshConfigCache = (): Promise<{ refreshed: boolean }> =>
  request<{ refreshed: boolean }>({ url: '/system/configs/refresh', method: 'POST' })

export const listNotices = (params: Record<string, unknown>): Promise<PageResult<NoticeItem>> =>
  request<PageResult<NoticeItem>>({ url: `/system/notices${query(params)}`, method: 'GET' })

export const createNotice = (data: Record<string, unknown>): Promise<{ id: number }> =>
  request<{ id: number }>({ url: '/system/notices', method: 'POST', data })

export const updateNotice = (id: number, data: Record<string, unknown>): Promise<{ id: number }> =>
  request<{ id: number }>({ url: `/system/notices/${id}`, method: 'PUT', data })

export const deleteNotice = (id: number): Promise<void> =>
  request<void>({ url: `/system/notices/${id}`, method: 'DELETE' })

export const publishNotice = (id: number): Promise<{ id: number; status: string }> =>
  request<{ id: number; status: string }>({ url: `/system/notices/${id}/publish`, method: 'POST' })

export const withdrawNotice = (id: number): Promise<{ id: number; status: string }> =>
  request<{ id: number; status: string }>({ url: `/system/notices/${id}/withdraw`, method: 'POST' })

export const listMyNotices = (params: Record<string, unknown>): Promise<PageResult<MyNoticeItem>> =>
  request<PageResult<MyNoticeItem>>({ url: `/system/notices/mine${query(params)}`, method: 'GET' })

export const getUnreadNoticeCount = (): Promise<{ count: number }> =>
  request<{ count: number }>({ url: '/system/notices/unread-count', method: 'GET' })

export const markNoticeRead = (id: number): Promise<{ id: number; read: boolean }> =>
  request<{ id: number; read: boolean }>({ url: `/system/notices/${id}/read`, method: 'POST' })

// ---------------- P3 审计与数据范围 ----------------
export interface OperationLogItem {
  id: number
  operatorId: number
  /** 有迹可查铁律：归属未知（匿名事件）为 null，不再以 0 占位 */
  customerId: number | null
  subCode: string
  permissionCode: string
  operator: { id?: number; username?: string; role?: string } | string | null
  moduleCode: string
  actionCode: string
  target: Record<string, unknown> | string | null
  requestPath: string
  success: boolean
  costMs: number
  createdAt: string
}

export interface LoginLogItem {
  id: number
  userId: number
  /** 有迹可查铁律：归属未知（账号不存在）为 null，不再以 0 占位 */
  customerId: number | null
  subCode: string
  account: string
  loginIp: string
  success: boolean
  failReason: string
  createdAt: string
}

export interface ExceptionLogItem {
  id: number
  userId: number
  /** 有迹可查铁律：归属未知（未登录触发）为 null，不再以 0 占位 */
  customerId: number | null
  subCode: string
  requestPath: string
  exceptionType: string
  messageDigest: string
  createdAt: string
}

export const listOperationLogs = (params: Record<string, unknown>): Promise<PageResult<OperationLogItem>> =>
  request<PageResult<OperationLogItem>>({ url: `/logs/operations${query(params)}`, method: 'GET' })

export const listLoginLogs = (params: Record<string, unknown>): Promise<PageResult<LoginLogItem>> =>
  request<PageResult<LoginLogItem>>({ url: `/logs/logins${query(params)}`, method: 'GET' })

export const listExceptionLogs = (params: Record<string, unknown>): Promise<PageResult<ExceptionLogItem>> =>
  request<PageResult<ExceptionLogItem>>({ url: `/logs/exceptions${query(params)}`, method: 'GET' })

/** 清空日志：mode=all 清可见范围全部，mode=filtered 仅清当前筛选结果。返回删除条数。 */
export interface LogClearResult { deleted: number }
export const clearOperationLogs = (params: Record<string, unknown>): Promise<LogClearResult> =>
  request<LogClearResult>({ url: `/logs/operations${query(params)}`, method: 'DELETE' })
export const clearLoginLogs = (params: Record<string, unknown>): Promise<LogClearResult> =>
  request<LogClearResult>({ url: `/logs/logins${query(params)}`, method: 'DELETE' })
export const clearExceptionLogs = (params: Record<string, unknown>): Promise<LogClearResult> =>
  request<LogClearResult>({ url: `/logs/exceptions${query(params)}`, method: 'DELETE' })

/** 审计总开关：三类日志统一控制，默认关闭。读取无需额外权限，切换需 system:audit:toggle。 */
export const getAuditEnabled = (): Promise<{ enabled: boolean }> =>
  request<{ enabled: boolean }>({ url: '/logs/audit-enabled', method: 'GET' })
export const setAuditEnabled = (enabled: boolean): Promise<{ enabled: boolean }> =>
  request<{ enabled: boolean }>({ url: '/logs/audit-enabled', method: 'PUT', data: { enabled } })

// ---------------- 视频运营管理（从子系统搬移） ----------------
export interface AuditVideoItem {
  id: number
  title: string
  filePath: string
  ownerId: number
  ownerName: string
  typeName: string
  isPublic: boolean
  auditStatus: number
  auditReason: string
  lastAction: string
  viewCount: number
  createdAt: string
}

export interface AuditLogItem {
  id: number
  videoId: number
  videoTitle?: string
  ownerName?: string
  action: string
  actionText: string
  fromStatus: number | null
  toStatus: number
  fromStatusText: string | null
  toStatusText: string
  operatorName: string
  reason: string
  createdAt: string
}

export interface TaxonomyRow {
  id: number
  name: string
  description?: string
  videoCount?: number
  auditStatus: number
  isPublished: boolean
  isMine: boolean
  auditReason?: string
  createdBy?: number
  createdByName?: string
}

export interface SiteOverview {
  videos: Record<string, number>
  users: number
  favorites: number
  addedLast7Days: number
  avgAuditHours: number | null
  hot: Array<{ id: number; title: string; viewCount: number; favoriteCount: number }>
  viewTrend: Array<{ date: string; fullDate: string; views: number }>
  hotTags: Array<{ id: number; name: string; videoCount: number; totalViews: number }>
  storageGrowth: {
    points: Array<{ date: string; fullDate: string; addedVideos: number; addedBytes: number; cumulativeVideos: number; cumulativeBytes: number }>
    totalVideos: number
    totalBytes: number
    unmeasured: number
  }
}

export interface AdminLogItem {
  id: number
  createdAt: string
  actionText: string
  targetName: string
  targetTypeText: string
  detail: string
  operatorName: string
  operatorRole: string
}

export const listAuditVideos = (params: Record<string, unknown>): Promise<PageResult<AuditVideoItem>> =>
  request<PageResult<AuditVideoItem>>({ url: `/video-admin/audit/videos${query(params)}`, method: 'GET' })

export const reviewAuditVideo = (id: number, data: { status: number; reason?: string }): Promise<{ auditStatus: number }> =>
  request<{ auditStatus: number }>({ url: `/video-admin/audit/videos/${id}/review`, method: 'POST', data })

export const listVideoAuditLogs = (params: Record<string, unknown>): Promise<PageResult<AuditLogItem> & { actionOptions: Array<{ value: string; label: string }> }> =>
  request<PageResult<AuditLogItem> & { actionOptions: Array<{ value: string; label: string }> }>({ url: `/video-admin/audit/logs${query(params)}`, method: 'GET' })

export const listVideoTimeline = (id: number): Promise<{ items: AuditLogItem[] }> =>
  request<{ items: AuditLogItem[] }>({ url: `/video-admin/audit/videos/${id}/logs`, method: 'GET' })

export const listTaxonomy = (resource: string): Promise<{ items: TaxonomyRow[] }> =>
  request<{ items: TaxonomyRow[] }>({ url: `/video-admin/taxonomy/${resource}`, method: 'GET' })

export const createTaxonomy = (resource: string, data: Record<string, unknown>): Promise<{ id: number }> =>
  request<{ id: number }>({ url: `/video-admin/taxonomy/${resource}`, method: 'POST', data })

export const updateTaxonomy = (resource: string, id: number, data: Record<string, unknown>): Promise<{ id: number }> =>
  request<{ id: number }>({ url: `/video-admin/taxonomy/${resource}/${id}`, method: 'PUT', data })

export const deleteTaxonomy = (resource: string, id: number): Promise<void> =>
  request<void>({ url: `/video-admin/taxonomy/${resource}/${id}`, method: 'DELETE' })

export const reviewTaxonomy = (resource: string, id: number, data: { action: string; reason?: string }): Promise<{ msg: string }> =>
  request<{ msg: string }>({ url: `/video-admin/taxonomy/${resource}/${id}/review`, method: 'POST', data })

export const resubmitTaxonomy = (resource: string, id: number): Promise<TaxonomyRow> =>
  request<TaxonomyRow>({ url: `/video-admin/taxonomy/${resource}/${id}/resubmit`, method: 'POST' })

export const listTaxonomyLogs = (resource: string, id: number): Promise<{ items: AuditLogItem[] }> =>
  request<{ items: AuditLogItem[] }>({ url: `/video-admin/taxonomy/${resource}/${id}/logs`, method: 'GET' })

export const getSiteOverview = (): Promise<SiteOverview> =>
  request<SiteOverview>({ url: '/video-admin/admin/overview', method: 'GET' })

export const getStorageIntegrity = (): Promise<{ total: number; missing: Array<{ id: number; title: string; filePath: string }>; roots: string[] }> =>
  request<{ total: number; missing: Array<{ id: number; title: string; filePath: string }>; roots: string[] }>({ url: '/video-admin/admin/integrity', method: 'GET' })

export const relocateVideoPaths = (data: { oldPrefix: string; newPrefix: string; dryRun: boolean }): Promise<{ updated: number; invalid: Array<{ title: string; msg: string }> }> =>
  request<{ updated: number; invalid: Array<{ title: string; msg: string }> }>({ url: '/video-admin/admin/relocate', method: 'POST', data })

export const listAdminLogs = (params: Record<string, unknown>): Promise<PageResult<AdminLogItem> & { actionOptions: Array<{ value: string; label: string }>; targetOptions: Array<{ value: string; label: string }> }> =>
  request<PageResult<AdminLogItem> & { actionOptions: Array<{ value: string; label: string }>; targetOptions: Array<{ value: string; label: string }> }>({ url: `/video-admin/admin/logs${query(params)}`, method: 'GET' })

// ---------------- 多客户与子系统订阅 ----------------
export interface CustomerItem {
  id: number
  code: string
  name: string
  shortName: string
  contactName: string
  contactPhone: string
  status: number
  remark: string
  createdAt?: string
  subsystemCount: number
  userCount: number
}

export interface CustomerSubscription {
  subCode: string
  subName: string
  path: string
  globalEnabled: boolean
  subscribed: boolean
  enabled: boolean
  expiresAt: string | null
  expired: boolean
  remark: string
}

export interface CustomerSubscriptionPayload {
  subCode: string
  enabled: boolean
  expiresAt?: string | null
  remark?: string
}

export const listCustomers = (params: Record<string, unknown>): Promise<PageResult<CustomerItem>> =>
  request<PageResult<CustomerItem>>({ url: `/system/customers${query(params)}`, method: 'GET' })

export const createCustomer = (data: Record<string, unknown>): Promise<{ id: number }> =>
  request<{ id: number }>({ url: '/system/customers', method: 'POST', data })

export const updateCustomer = (id: number, data: Record<string, unknown>): Promise<{ id: number }> =>
  request<{ id: number }>({ url: `/system/customers/${id}`, method: 'PUT', data })

export const deleteCustomer = (id: number): Promise<void> =>
  request<void>({ url: `/system/customers/${id}`, method: 'DELETE' })

export const listCustomerSubscriptions = (customerId: number): Promise<{ customerId: number; items: CustomerSubscription[] }> =>
  request<{ customerId: number; items: CustomerSubscription[] }>({
    url: `/system/customers/${customerId}/subsystems`, method: 'GET',
  })

export const assignCustomerSubscriptions = (
  customerId: number,
  items: CustomerSubscriptionPayload[],
): Promise<{ customerId: number; count: number }> =>
  request<{ customerId: number; count: number }>({
    url: `/system/customers/${customerId}/subsystems`, method: 'PUT', data: { items },
  })

// ---------------- 跨系统权限配置（按子系统切片） ----------------
export interface CustomerRole {
  id: number
  code: string
  name: string
  /** 角色归属系统：main 主系统；子系统编码（如 school）表示子系统归属模板角色 */
  subCode: string
  dataScope: string
  builtIn: boolean
  /** 角色来源：template 平台模板（客户引用） / own 客户自建 */
  roleKind?: 'template' | 'own'
  enabled: boolean
}

export interface CustomerPermissionNode {
  id: number
  code: string
  type: 'DIR' | 'MENU' | 'BUTTON'
  title: string
  parentId: number
  permission: string
  granted: boolean
}

export interface CustomerPermissionSlice {
  customerId: number
  subCode: string
  roleId: number
  items: CustomerPermissionNode[]
}

export interface CustomerAuditPreview {
  customerId: number
  subCode: string
  roleId: number
  audit: {
    module: string
    action: string
    customerId: number
    subCode: string
    permissionCode: string
  }
  added: Array<{ id: number; code: string; title: string }>
  removed: Array<{ id: number; code: string; title: string }>
  unchangedCount: number
  warnings: string[]
}

export const listCustomerRoles = (customerId: number): Promise<{ customerId: number; items: CustomerRole[] }> =>
  request<{ customerId: number; items: CustomerRole[] }>({
    url: `/system/customers/${customerId}/roles`, method: 'GET',
  })

export interface AvailableCustomerRole {
  id: number
  code: string
  name: string
  /** 角色来源：template 主系统模板 / own 本客户自建 */
  roleKind?: 'template' | 'own'
}

/** 可添加的角色：主系统模板 + 本客户自建角色，排除已登记到本客户的。 */
export const listAvailableCustomerRoles = (
  customerId: number,
): Promise<{ customerId: number; items: AvailableCustomerRole[] }> =>
  request<{ customerId: number; items: AvailableCustomerRole[] }>({
    url: `/system/customers/${customerId}/roles/available`, method: 'GET',
  })

/** 登记一个已有角色供本客户使用（仅登记客户维度，不新建角色）。 */
export const addCustomerRole = (
  customerId: number, roleId: number,
): Promise<{ customerId: number; id: number }> =>
  request<{ customerId: number; id: number }>({
    url: `/system/customers/${customerId}/roles`, method: 'POST', data: { roleId },
  })

/** 停用该客户对主系统角色的使用（不删除主系统角色）；被账号占用时后端拒绝。 */
export const removeCustomerRole = (
  customerId: number, roleId: number,
): Promise<{ customerId: number; id: number }> =>
  request<{ customerId: number; id: number }>({
    url: `/system/customers/${customerId}/roles/${roleId}`, method: 'DELETE',
  })

export const getCustomerPermissions = (
  customerId: number,
  subCode: string,
  roleId: number,
): Promise<CustomerPermissionSlice> =>
  request<CustomerPermissionSlice>({
    url: `/system/customers/${customerId}/subsystems/${encodeURIComponent(subCode)}/permissions?roleId=${roleId}`,
    method: 'GET',
  })

export const saveCustomerPermissions = (
  customerId: number,
  subCode: string,
  roleId: number,
  menuIds: number[],
): Promise<{ customerId: number; subCode: string; roleId: number; count: number }> =>
  request<{ customerId: number; subCode: string; roleId: number; count: number }>({
    url: `/system/customers/${customerId}/subsystems/${encodeURIComponent(subCode)}/permissions`,
    method: 'PUT', data: { roleId, menuIds },
  })

export const previewCustomerAuth = (
  customerId: number,
  subCode: string,
  roleId: number,
  menuIds: number[],
): Promise<CustomerAuditPreview> =>
  request<CustomerAuditPreview>({
    url: `/system/customers/${customerId}/audit-preview?subCode=${encodeURIComponent(subCode)}`
      + `&roleId=${roleId}&menuIds=${menuIds.join(',')}`,
    method: 'GET',
  })

export interface CustomerRoleScope {
  customerId: number
  roleId: number
  dataScope: string
  deptIds: number[]
}

/** 客户维度读取角色数据范围（模板角色不污染全局定义）。 */
export const getCustomerRoleScope = (
  customerId: number, roleId: number,
): Promise<CustomerRoleScope> =>
  request<CustomerRoleScope>({
    url: `/system/customers/${customerId}/roles/${roleId}/scope`, method: 'GET',
  })

/** 客户维度保存角色数据范围与授权部门。 */
export const saveCustomerRoleScope = (
  customerId: number, roleId: number, dataScope: string, deptIds: number[],
): Promise<{ customerId: number; roleId: number; dataScope: string; count: number }> =>
  request<{ customerId: number; roleId: number; dataScope: string; count: number }>({
    url: `/system/customers/${customerId}/roles/${roleId}/scope`,
    method: 'PUT', data: { dataScope, deptIds },
  })

// ---------- 第三方图标源（存 sys_config key=icon_sources） ----------

export interface IconSource {
  name: string
  url: string
}

/** 读取图标源列表：四端启动时注入样式/脚本并解析可选图标；未登录时静默失败。 */
export const fetchIconSources = (): Promise<IconSource[]> =>
  request<{ items: IconSource[] }>({
    url: '/system/icon-sources', method: 'GET', _skipAuthRedirect: true,
  }).then(data => data?.items || [])

/** 保存图标源：复用通用参数接口，key=icon_sources（json 类型）。 */
export const saveIconSources = async (sources: IconSource[]): Promise<void> => {
  const value = JSON.stringify(sources)
  const payload = {
    key: 'icon_sources', value, valueType: 'json', group: 'system',
    remark: '菜单第三方图标源（阿里 iconfont 等）',
  }
  const listed = await request<{ items: Array<{ id: number; key: string }> }>({
    url: '/system/configs', method: 'GET', params: { keyword: 'icon_sources', page: 1, pageSize: 10 },
  })
  const existing = (listed?.items || []).find(item => item.key === 'icon_sources')
  if (existing) {
    await request({ url: `/system/configs/${existing.id}`, method: 'PUT', data: payload })
  } else {
    await request({ url: '/system/configs', method: 'POST', data: payload })
  }
}

// ---------- 应用版本管理（上传/发布/应用/回滚；latest 与 ack 登录即可用） ----------

export type AppVersionStatus = 'DRAFT' | 'PUBLISHED' | 'ROLLED_BACK'

export interface AppVersionItem {
  id: number
  subCode: string
  version: string
  description: string
  fileName: string
  fileSize: number
  fileHash: string
  status: AppVersionStatus
  createdAt: string
  publishedAt: string | null
  appliedAt: string | null
  creatorName: string
  applierName: string
  updatedCount: number
  ignoredCount: number
}

export interface LatestAppVersion {
  id: number
  version: string
  description: string
  publishedAt: string
  appliedAt: string
}

/** 版本列表（管理端，system:version:list）。 */
export const listAppVersions = (params: Record<string, unknown>): Promise<{ items: AppVersionItem[]; total: number }> =>
  request<{ items: AppVersionItem[]; total: number }>({
    url: '/system/versions', method: 'GET', params,
  })

/** 上传版本包（multipart：subCode/version/description/file）。 */
export const uploadAppVersion = (form: FormData): Promise<{ id: number }> => {
  return request<{ id: number }>({
    url: '/system/versions/upload', method: 'POST', data: form,
    headers: { 'Content-Type': 'multipart/form-data' },
  })
}

/** 草稿期修订版本号与更新描述。 */
export const updateAppVersion = (id: number, data: { version?: string; description?: string }): Promise<void> =>
  request<void>({ url: `/system/versions/${id}`, method: 'PUT', data })

/** 发布：草稿 → 已发布，并按启用客户下发更新通知。 */
export const publishAppVersion = (id: number): Promise<void> =>
  request<void>({ url: `/system/versions/${id}/publish`, method: 'POST' })

/** 应用更新：仅管理员（system:version:apply）；热替换 dist 后全局生效。 */
export const applyAppVersion = (id: number): Promise<{ appliedAt: string }> =>
  request<{ appliedAt: string }>({ url: `/system/versions/${id}/apply`, method: 'POST' })

/** 回滚到最近一次备份。 */
export const rollbackAppVersion = (id: number): Promise<void> =>
  request<void>({ url: `/system/versions/${id}/rollback`, method: 'POST' })

/** 删除草稿。 */
export const deleteAppVersion = (id: number): Promise<void> =>
  request<void>({ url: `/system/versions/${id}`, method: 'DELETE' })

/** 当前生效版本（已发布且已应用）：各端启动检查，登录即可用，未登录静默。 */
export const fetchLatestVersion = (subCode: string): Promise<LatestAppVersion | null> =>
  request<{ item: LatestAppVersion | null }>({
    url: '/system/versions/latest', method: 'GET', params: { subCode }, _skipAuthRedirect: true,
  }).then(data => data?.item || null)

/** 用户知晓/采纳回执。 */
export const ackAppVersion = (id: number, action: 'UPDATED' | 'IGNORED'): Promise<void> =>
  request<void>({ url: `/system/versions/${id}/ack`, method: 'POST', data: { action }, _skipAuthRedirect: true })
