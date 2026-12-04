import axios, { type AxiosRequestConfig, type AxiosResponse } from 'axios'
import { SCHOOL_API_BASE, type ApiResult, type CurrentUser } from '@video-manager/shared'
import type {
  CourseItem, DashboardOverview, NoticeItem, OptionItem, OrgItem, OrgMember,
  PageResult, PeriodItem, RegulationItem, RegulationVersion, ScheduleDay,
  ScheduleItem, SchoolProfile, TermItem,
} from './types'
import type { RecordItem } from './types/extended'

export { SCHOOL_API_BASE }

export class ApiError extends Error {
  status?: number
  details?: unknown

  constructor(message: string, status?: number, details?: unknown) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.details = details
  }
}

const http = axios.create({ baseURL: SCHOOL_API_BASE, timeout: 15000, withCredentials: true })
/** 登录、验证码仍走平台统一接口，同源共享签名会话。 */
const platformHttp = axios.create({ baseURL: '/api', timeout: 15000, withCredentials: true })

let unauthorizedHandler: (() => void) | null = null
export const setUnauthorizedHandler = (handler: () => void): void => { unauthorizedHandler = handler }

const attachUnauthorized = (client: typeof http): void => {
  client.interceptors.response.use(
    (response: AxiosResponse) => response,
    (error) => {
      if (error?.response?.status === 401) unauthorizedHandler?.()
      return Promise.reject(error)
    },
  )
}
attachUnauthorized(http)
attachUnauthorized(platformHttp)

const call = async <T>(client: typeof http, config: AxiosRequestConfig): Promise<T> => {
  try {
    const response = await client.request<ApiResult<T>>(config)
    const { code, msg, data } = response.data
    if (code !== 0) throw new ApiError(msg || '请求失败', response.status)
    return data
  } catch (error) {
    if (error instanceof ApiError) throw error
    const response = (error as { response?: AxiosResponse<ApiResult<unknown>> })?.response
    if (response) {
      throw new ApiError(response.data?.msg || '请求失败', response.status, response.data?.data)
    }
    throw error
  }
}

const get = <T>(url: string, params?: Record<string, unknown>): Promise<T> =>
  call<T>(http, { url, method: 'GET', params })
const send = <T>(method: 'POST' | 'PUT' | 'DELETE', url: string, data?: Record<string, unknown>): Promise<T> =>
  call<T>(http, { url, method, data })

// ---------------- 身份 / 菜单 / 首页 ----------------
export const fetchCurrentUser = (): Promise<CurrentUser> => get<CurrentUser>('/auth/me')

export interface SchoolMenuNode {
  id: number
  code: string
  subCode?: string
  parentId: number
  type: 'DIR' | 'MENU'
  title: string
  i18n?: Record<string, string>
  path: string
  componentPath?: string
  componentProps?: Record<string, unknown>
  icon?: string
  permission?: string
  sort?: number
  children?: SchoolMenuNode[]
}

export const fetchSchoolMenus = (): Promise<{ items: SchoolMenuNode[]; homeCode: string }> =>
  get<{ items: SchoolMenuNode[]; homeCode?: string }>('/system/menus')
    .then((data) => ({ items: data.items || [], homeCode: data.homeCode || '' }))

export const fetchDashboardOverview = (): Promise<DashboardOverview> => get<DashboardOverview>('/dashboard/overview')

export const logoutCurrentUser = (): Promise<{ logout: boolean }> => send('POST', '/auth/logout')

// ---------------- 统一认证（平台接口） ----------------
export interface AuthConfig { captchaEnabled: boolean; captchaType: string }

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

export const captchaGet = (subsystem = 'school'): Promise<CaptchaResponse> =>
  platformHttp.request<CaptchaResponse>({ url: '/captcha/get', method: 'POST', data: { subsystem } })
    .then((response) => response.data)

export const captchaCheck = (token: string, pointJson: string, subsystem = 'school'): Promise<CaptchaResponse> =>
  platformHttp.request<CaptchaResponse>({
    url: '/captcha/check', method: 'POST', data: { token, pointJson, subsystem },
  }).then((response) => response.data)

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
    data: { username, password, subsystem: 'school', captchaVerification },
  })

// ---------------- 学校档案与组织 ----------------
export const getProfile = (): Promise<SchoolProfile> => get<SchoolProfile>('/profile')
export const updateProfile = (data: Record<string, unknown>): Promise<SchoolProfile> => send('PUT', '/profile', data)

export const listOrgs = (params?: Record<string, unknown>): Promise<{ items: OrgItem[]; tree: OrgItem[] }> =>
  get('/orgs', params)
export const createOrg = (data: Record<string, unknown>): Promise<{ id: number }> => send('POST', '/orgs', data)
export const updateOrg = (id: number, data: Record<string, unknown>): Promise<{ id: number }> => send('PUT', `/orgs/${id}`, data)
export const deleteOrg = (id: number): Promise<{ id: number }> => send('DELETE', `/orgs/${id}`)
export const listOrgMembers = (orgId: number): Promise<{ items: OrgMember[] }> => get(`/orgs/${orgId}/members`)
export const assignOrgMembers = (orgId: number, data: Record<string, unknown>): Promise<{ orgId: number }> =>
  send('POST', `/orgs/${orgId}/members`, data)
export const listUserOptions = (keyword?: string): Promise<OptionItem[]> => get('/orgs/user-options', { keyword })

export const listParentLinks = (): Promise<{ items: Array<Record<string, unknown> & { id: number }> }> =>
  get('/parents')
export const createParentLink = (data: Record<string, unknown>): Promise<{ id: number }> =>
  send('POST', '/parents', data)
export const deleteParentLink = (id: number): Promise<{ id: number }> => send('DELETE', `/parents/${id}`)

export const listTerms = (): Promise<{ items: TermItem[] }> => get('/terms')
export const createTerm = (data: Record<string, unknown>): Promise<{ id: number }> => send('POST', '/terms', data)
export const updateTerm = (id: number, data: Record<string, unknown>): Promise<{ id: number }> => send('PUT', `/terms/${id}`, data)

// ---------------- 校园通知 ----------------
export const listNotices = (params: Record<string, unknown>): Promise<PageResult<NoticeItem>> => get('/notices', params)
export const createNotice = (data: Record<string, unknown>): Promise<{ id: number }> => send('POST', '/notices', data)
export const getNotice = (id: number): Promise<NoticeItem> => get(`/notices/${id}`)
export const updateNotice = (id: number, data: Record<string, unknown>): Promise<{ id: number }> => send('PUT', `/notices/${id}`, data)
export const withdrawNotice = (id: number): Promise<{ id: number }> => send('PUT', `/notices/${id}/withdraw`)
export const listVisibleNotices = (params: Record<string, unknown>): Promise<PageResult<NoticeItem>> => get('/notices/visible', params)
export const getVisibleNotice = (id: number): Promise<NoticeItem> => get(`/notices/visible/${id}`)
export const getUnreadNoticeCount = (): Promise<{ count: number }> => get('/notices/visible/unread-count')
export const markNoticeRead = (id: number): Promise<{ id: number; read: boolean }> => send('POST', `/notices/${id}/read`)

// ---------------- 章程通告 ----------------
export const listRegulations = (params: Record<string, unknown>): Promise<PageResult<RegulationItem>> => get('/regulations', params)
export const createRegulation = (data: Record<string, unknown>): Promise<{ id: number; versionId: number }> =>
  send('POST', '/regulations', data)
export const getRegulation = (id: number): Promise<RegulationItem & { versions: RegulationVersion[] }> => get(`/regulations/${id}`)
export const addRegulationVersion = (id: number, data: Record<string, unknown>): Promise<{ id: number }> =>
  send('POST', `/regulations/${id}/versions`, data)
export const getRegulationVersion = (id: number, vid: number): Promise<RegulationVersion> =>
  get(`/regulations/${id}/versions/${vid}`)
export const listVisibleRegulations = (params: Record<string, unknown>): Promise<PageResult<RegulationItem>> =>
  get('/regulations/visible', params)
export const getVisibleRegulation = (id: number): Promise<RegulationVersion> => get(`/regulations/visible/${id}`)

// ---------------- 课程表 ----------------
export const listSchedules = (params: Record<string, unknown>): Promise<PageResult<ScheduleItem>> => get('/schedules', params)
export const createSchedule = (data: Record<string, unknown>): Promise<{ id: number }> => send('POST', '/schedules', data)
export const updateSchedule = (id: number, data: Record<string, unknown>): Promise<{ id: number }> => send('PUT', `/schedules/${id}`, data)
export const deleteSchedule = (id: number): Promise<{ id: number }> => send('DELETE', `/schedules/${id}`)
export const swapSchedules = (data: Record<string, unknown>): Promise<{ ok: boolean }> => send('POST', '/schedules/swap', data)
export const listPeriods = (termId?: number): Promise<{ items: PeriodItem[] }> => get('/schedules/periods', { termId })
export const createPeriod = (data: Record<string, unknown>): Promise<{ id: number }> => send('POST', '/schedules/periods', data)
export const listCourses = (): Promise<{ items: CourseItem[] }> => get('/schedules/courses')
export const createCourse = (data: Record<string, unknown>): Promise<{ id: number }> => send('POST', '/schedules/courses', data)
export const viewClassSchedule = (params: Record<string, unknown>): Promise<ScheduleDay[]> => get('/schedules/view/class', params)
export const viewTeacherSchedule = (params: Record<string, unknown>): Promise<ScheduleDay[]> => get('/schedules/view/teacher', params)
export const viewStudentSchedule = (params: Record<string, unknown>): Promise<ScheduleDay[]> => get('/schedules/view/student', params)
export const viewParentSchedule = (params: Record<string, unknown>): Promise<ScheduleDay[]> => get('/schedules/view/parent', params)

// ---------------- 通用台账（catalog） ----------------
export const listCatalog = (resource: string, params: Record<string, unknown>): Promise<PageResult<Record<string, unknown> & { id: number }>> =>
  get(`/catalog/${resource}`, params)
export const createCatalog = (resource: string, data: Record<string, unknown>): Promise<{ id: number }> =>
  send('POST', `/catalog/${resource}`, data)
export const updateCatalog = (resource: string, id: number, data: Record<string, unknown>): Promise<{ id: number }> =>
  send('PUT', `/catalog/${resource}/${id}`, data)
export const deleteCatalog = (resource: string, id: number): Promise<{ id: number }> =>
  send('DELETE', `/catalog/${resource}/${id}`)

// ---------------- 教务：选课与成绩 ----------------
export const listAcademicCourses = (termId?: number): Promise<{ items: Record<string, unknown>[] }> =>
  get('/academic/courses', { termId })
export const createAcademicCourse = (data: Record<string, unknown>): Promise<{ id: number }> =>
  send('POST', '/academic/courses', data)
export const selectCourse = (data: Record<string, unknown>): Promise<{ id: number }> =>
  send('POST', '/academic/select', data)
export const dropCourse = (id: number): Promise<{ id: number }> =>
  send('POST', `/academic/select/${id}/drop`)
export const listMySelections = (termId?: number): Promise<{ items: Record<string, unknown>[] }> =>
  get('/academic/my-selections', { termId })
export const listAllSelections = (params: Record<string, unknown>): Promise<PageResult<RecordItem>> =>
  get('/academic/selections', params)
export const listScores = (params: Record<string, unknown>): Promise<PageResult<RecordItem>> =>
  get('/academic/scores', params)
export const createScore = (data: Record<string, unknown>): Promise<{ id: number }> =>
  send('POST', '/academic/scores', data)
export const updateScore = (id: number, data: Record<string, unknown>): Promise<{ id: number }> =>
  send('PUT', `/academic/scores/${id}`, data)
export const transitionScore = (id: number, action: string): Promise<{ id: number; streamStatus: string }> =>
  send('PUT', `/academic/scores/${id}/${action}`)

// ---------------- 行政审批流 ----------------
export const listWorkflow = (kind: string, params: Record<string, unknown>): Promise<PageResult<RecordItem>> =>
  get(`/workflow/${kind}`, params)
export const createWorkflow = (kind: string, data: Record<string, unknown>): Promise<{ id: number; streamStatus: string }> =>
  send('POST', `/workflow/${kind}`, data)
export const updateWorkflow = (kind: string, id: number, data: Record<string, unknown>): Promise<{ id: number }> =>
  send('PUT', `/workflow/${kind}/${id}`, data)
export const transitionWorkflow = (kind: string, id: number, action: string): Promise<{ id: number; streamStatus: string }> =>
  send('POST', `/workflow/${kind}/${id}/${action}`)

// ---------------- 导师与数据决策 ----------------
export const listMentorGroups = (params: Record<string, unknown>): Promise<PageResult<RecordItem>> =>
  get('/mentorship/groups', params)
export const assignMentorGroups = (data: Record<string, unknown>): Promise<{ created: number }> =>
  send('POST', '/mentorship/groups', data)
export const toggleMentorGroup = (id: number): Promise<{ id: number; status: boolean }> =>
  send('POST', `/mentorship/groups/${id}/toggle`)
export const listMentorStudents = (): Promise<{ items: Record<string, unknown>[] }> =>
  get('/mentorship/my-students')
export interface AnalyticsOverview {
  schoolType: string
  students: number
  teachers: number
  openAlerts: number
  pendingApprovals: number
  unreadNotices: number
  focusMetric: string
  focusLabel: string
  focusValue: number
}
export const getAnalyticsOverview = (): Promise<AnalyticsOverview> => get('/analytics/overview')
export const getScoreTrend = (): Promise<{ items: Record<string, unknown>[] }> => get('/analytics/score-trend')
export const getAlertBoard = (): Promise<{ items: Record<string, unknown>[] }> => get('/analytics/alerts')
