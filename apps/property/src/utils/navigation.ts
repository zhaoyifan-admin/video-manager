export const PROPERTY_BASE = '/property'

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
