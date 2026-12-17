import axios, { type AxiosRequestConfig, type AxiosResponse } from 'axios'
import { PROPERTY_API_BASE, type ApiResult, type CurrentUser } from '@video-manager/shared'
import type {
  BillItem, BuildingItem, CommunityItem, DictOptionSet, FeeItemItem, FormOptions,
  OptionItem, OverdueReport, OwnerItem, PageResult, PaymentItem, RoomItem, UnitItem,
} from './types'

export { PROPERTY_API_BASE }

const http = axios.create({
  baseURL: PROPERTY_API_BASE,
  timeout: 15000,
  withCredentials: true,
})

/** 平台字典/部门选项与物业同源，直接走主系统接口。 */
const platformHttp = axios.create({
  baseURL: '/api',
  timeout: 15000,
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

const unwrap = <T>(response: AxiosResponse<ApiResult<T>>): T => {
  const { code, msg, data } = response.data
  if (code !== 0) throw new Error(msg || '请求失败')
  return data
}

const call = async <T>(client: typeof http, config: AxiosRequestConfig): Promise<T> =>
  unwrap<T>(await client.request<ApiResult<T>>(config))

const get = <T>(url: string, params?: Record<string, unknown>): Promise<T> =>
  call<T>(http, { url, method: 'GET', params })

const send = <T>(method: 'POST' | 'PUT' | 'DELETE', url: string, data?: Record<string, unknown>): Promise<T> =>
  call<T>(http, { url, method, data })

export const fetchCurrentUser = (): Promise<CurrentUser> => get<CurrentUser>('/auth/me')

export const fetchDashboardOverview = (): Promise<import('./types').DashboardOverview> =>
  get<import('./types').DashboardOverview>('/dashboard/overview')

/** 侧栏菜单节点：由 sys_menu 的 property 子树生成，标题按后端词条本地化。 */
export interface PropertyMenuNode {
  id: number
  code: string
  parentId: number
  type: string
  title: string
  i18n?: Record<string, string>
  path: string
  componentKey?: string
  componentPath?: string
  componentProps?: Record<string, unknown>
  /** 仅生成路由、不在侧栏显示（细粒度资源页）。 */
  hidden?: boolean
  icon: string
  permission: string
  sort: number
  children?: PropertyMenuNode[]
}

/** 侧栏菜单来源：物业子系统接口只返回 sub_code=property 且已授权的 DIR/MENU。 */
export const fetchPropertyMenus = (): Promise<{ items: PropertyMenuNode[]; homeCode: string }> =>
  get<{ items: PropertyMenuNode[]; homeCode?: string }>('/system/menus')
    .then((data) => ({ items: data.items || [], homeCode: data.homeCode || '' }))

export const logoutCurrentUser = async (): Promise<void> => {
  await platformHttp.post('/auth/logout')
}

// ---------------- 空间档案 ----------------
export const listAssets = (
  resource: 'communities' | 'buildings' | 'units' | 'rooms',
  params: Record<string, unknown>,
): Promise<PageResult<CommunityItem | BuildingItem | UnitItem | RoomItem>> =>
  get(`/assets/${resource}`, params)

export const listAssetOptions = (
  resource: 'communities' | 'buildings' | 'units' | 'rooms',
  params?: Record<string, unknown>,
): Promise<OptionItem[]> => get(`/assets/${resource}/options`, params)

export const createAsset = (
  resource: 'communities' | 'buildings' | 'units' | 'rooms',
  data: Record<string, unknown>,
): Promise<{ id: number }> => send('POST', `/assets/${resource}`, data)

export const updateAsset = (
  resource: 'communities' | 'buildings' | 'units' | 'rooms',
  id: number,
  data: Record<string, unknown>,
): Promise<{ id: number }> => send('PUT', `/assets/${resource}/${id}`, data)

export const deleteAsset = (
  resource: 'communities' | 'buildings' | 'units' | 'rooms',
  id: number,
): Promise<{ id: number }> => send('DELETE', `/assets/${resource}/${id}`)

// ---------------- 客户档案 ----------------
export const listOwners = (params: Record<string, unknown>): Promise<PageResult<OwnerItem>> =>
  get('/customers/owners', params)

export const getOwner = (id: number): Promise<OwnerItem> => get(`/customers/owners/${id}`)

export const createOwner = (data: Record<string, unknown>): Promise<{ id: number }> =>
  send('POST', '/customers/owners', data)

export const updateOwner = (id: number, data: Record<string, unknown>): Promise<{ id: number }> =>
  send('PUT', `/customers/owners/${id}`, data)

export const deleteOwner = (id: number): Promise<{ id: number }> =>
  send('DELETE', `/customers/owners/${id}`)

// ---------------- 收费闭环 ----------------
export type BillingResource = 'feeItems' | 'bills' | 'payments'

export const listBilling = (
  resource: BillingResource,
  params: Record<string, unknown>,
): Promise<PageResult<FeeItemItem | BillItem | PaymentItem>> =>
  get(`/billing/${resource}`, params)

export const listBillingOptions = (resource: string, params?: Record<string, unknown>): Promise<OptionItem[]> =>
  get(`/billing/options/${resource}`, params)

export const createBilling = (resource: BillingResource, data: Record<string, unknown>): Promise<{ id: number }> =>
  send('POST', `/billing/${resource}`, data)

export const updateBilling = (resource: BillingResource, id: number, data: Record<string, unknown>): Promise<{ id: number }> =>
  send('PUT', `/billing/${resource}/${id}`, data)

export const deleteBilling = (resource: BillingResource, id: number): Promise<{ id: number }> =>
  send('DELETE', `/billing/${resource}/${id}`)

export const generateBills = (data: Record<string, unknown>): Promise<{ created: number; skipped: number; total: number }> =>
  send('POST', '/billing/bills/generate', data)

export const collectPayment = (data: Record<string, unknown>): Promise<{ id: number; paymentNo: string; billStatus: string }> =>
  send('POST', '/billing/payments/collect', data)

export const fetchOverdueReport = (params?: Record<string, unknown>): Promise<OverdueReport> =>
  get('/billing/overdue', params)

// ---------------- 平台选项 / 业务字典 ----------------
export const getFormOptions = (): Promise<FormOptions> => call(platformHttp, { url: '/system/options', method: 'GET' })

export const getPropertyDictOptions = (lang?: string): Promise<{ items: DictOptionSet[] }> =>
  call(platformHttp, {
    url: '/system/dict/options',
    method: 'GET',
    params: { dictCode: '', lang },
  })

// ---------------- 通知中心（平台接口，共享会话） ----------------
export const getUnreadNoticeCount = (): Promise<{ count: number }> =>
  call(platformHttp, { url: '/system/notices/unread-count', method: 'GET' })

export const markNoticeRead = (id: number): Promise<{ id: number; read: boolean }> =>
  call(platformHttp, { url: `/system/notices/${id}/read`, method: 'POST' })

// ---------------- 统一认证（平台接口，共享签名会话） ----------------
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

/** 物业系统题型配置在子系统管理页维护，登录页按 property 标识读取。 */
export const getAuthConfig = (subsystem = 'property'): Promise<AuthConfig> =>
  call(platformHttp, { url: '/auth/config', method: 'GET', params: { subsystem } })

export const platformLogin = (
  username: string,
  password: string,
  captchaVerification?: string,
): Promise<CurrentUser> =>
  call(platformHttp, {
    url: '/auth/login',
    method: 'POST',
    // 复用平台统一认证，显式带子系统标识，便于登录审计归到 property。
    data: { username, password, captchaVerification, subsystem: 'property' },
  })

export const captchaGet = (subsystem = 'property'): Promise<CaptchaResponse> =>
  rawCall<CaptchaResponse>(platformHttp, {
    url: '/captcha/get', method: 'POST', data: { subsystem },
  })

export const captchaCheck = (token: string, pointJson: string, subsystem = 'property'): Promise<CaptchaResponse> =>
  rawCall<CaptchaResponse>(platformHttp, {
    url: '/captcha/check', method: 'POST', data: { token, pointJson, subsystem },
  })
