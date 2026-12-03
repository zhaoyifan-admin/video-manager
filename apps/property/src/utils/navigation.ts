export const PROPERTY_BASE = '/property'

/**
 * 后端菜单里的 route_path 是带 /property 前缀的绝对 URL（如 /property/assets/communities），
 * 但 vue-router 的 base 已是 /property/。router.push / 与 route.path 比较时必须用
 * 「应用内路径」（如 /assets/communities），否则会拼成 /property/property/xxx 导致 404。
 */
export const toPropertyRoutePath = (path: string): string => {
  if (!path) return '/'
  if (/^\/property\/?$/.test(path)) return '/'
  if (path.startsWith(`${PROPERTY_BASE}/`)) return path.slice(PROPERTY_BASE.length) || '/'
  return path
}

export const propertyHref = (path: string): string => {
  if (!path || path === '/') return `${PROPERTY_BASE}/`
  if (path.startsWith(`${PROPERTY_BASE}/`)) return path
  return `${PROPERTY_BASE}${path.startsWith('/') ? path : `/${path}`}`
}

/** 子系统自有登录页：视觉独立，但登录接口与会话仍和主系统统一。 */
export const gotoPropertyLogin = (redirect?: string): void => {
  const from = `${window.location.pathname}${window.location.search}${window.location.hash}`
  const target = redirect || propertyHref(from)
  window.location.assign(`${PROPERTY_BASE}/login?redirect=${encodeURIComponent(target)}`)
}
