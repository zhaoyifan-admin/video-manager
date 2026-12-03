export const SCHOOL_BASE = '/school'

/**
 * 后端菜单里的 route_path 是带 /school 前缀的绝对 URL（如 /school/assets/communities），
 * 但 vue-router 的 base 已是 /school/。router.push / 与 route.path 比较时必须用
 * 「应用内路径」（如 /assets/communities），否则会拼成 /school/school/xxx 导致 404。
 */
export const toSchoolRoutePath = (path: string): string => {
  if (!path) return '/'
  if (/^\/school\/?$/.test(path)) return '/'
  if (path.startsWith(`${SCHOOL_BASE}/`)) return path.slice(SCHOOL_BASE.length) || '/'
  return path
}

export const schoolHref = (path: string): string => {
  if (!path || path === '/') return `${SCHOOL_BASE}/`
  if (path.startsWith(`${SCHOOL_BASE}/`)) return path
  return `${SCHOOL_BASE}${path.startsWith('/') ? path : `/${path}`}`
}

/** 子系统自有登录页：视觉独立，但登录接口与会话仍和主系统统一。 */
export const gotoSchoolLogin = (redirect?: string): void => {
  const from = `${window.location.pathname}${window.location.search}${window.location.hash}`
  const target = redirect || schoolHref(from)
  window.location.assign(`${SCHOOL_BASE}/login?redirect=${encodeURIComponent(target)}`)
}
