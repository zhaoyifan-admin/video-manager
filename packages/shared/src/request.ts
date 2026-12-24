import axios, { type AxiosError, type AxiosRequestConfig, type AxiosResponse } from 'axios'
import { tabSessionHeaders } from './tabSession'

/** 后端统一响应信封：code === 0 表示成功；kicked 仅出现在 401 互踢响应 */
type ApiEnvelope<T> = {
  code: number
  msg: string
  data: T
  kicked?: boolean
}

/** 统一请求配置：_raw 透传原始响应体，_skipAuthRedirect 跳过 401 全局跳转 */
export type ApiRequestConfig = AxiosRequestConfig & {
  _raw?: boolean
  _skipAuthRedirect?: boolean
}

export interface ApiClientOptions {
  baseURL: string
  timeout: number
  messages?: {
    requestFailed?: string | (() => string)
    networkError?: string | (() => string)
  }
  onUnauthorized?: (kicked?: boolean) => void
}

/**
 * 创建按端隔离的 API 客户端：
 * 统一标签页会话头、{code, msg, data} 解包与 401 分流；
 * baseURL / timeout / 文案 / 401 回调由各端注入，子系统保持独立运行与部署边界。
 */
export const createApiClient = (options: ApiClientOptions): ReturnType<typeof axios.create> => {
  const {
    baseURL,
    timeout,
    messages = {},
    onUnauthorized,
  } = options
  const resolveMessage = (value?: string | (() => string), fallback = ''): string =>
    (typeof value === 'function' ? value() : value) || fallback
  const requestFailed = () => resolveMessage(messages.requestFailed, '请求失败')
  const networkError = () => resolveMessage(messages.networkError, '网络错误，请确认后端服务已启动')
  const client = axios.create({
    baseURL,
    timeout,
    withCredentials: true,
  })

  // 每个标签页携带独立会话标识，后端据此分配独立 cookie，多账号刷新互不影响。
  client.interceptors.request.use((config) => {
    Object.assign(config.headers, tabSessionHeaders())
    return config
  })

  client.interceptors.response.use(
    (resp: AxiosResponse) => {
      const { _raw } = resp.config as ApiRequestConfig
      if (_raw) return resp.data
      const body = resp.data as ApiEnvelope<unknown>
      if (body && body.code === 0) return body.data as never
      return Promise.reject(new Error(body?.msg || requestFailed()))
    },
    (err: AxiosError<ApiEnvelope<unknown>>) => {
      const config = err.config as ApiRequestConfig | undefined
      if (err.response?.status === 401 && !config?._skipAuthRedirect) {
        onUnauthorized?.(Boolean(err.response.data?.kicked))
      }
      return Promise.reject(new Error(err.response?.data?.msg || networkError()))
    },
  )

  return client
}
