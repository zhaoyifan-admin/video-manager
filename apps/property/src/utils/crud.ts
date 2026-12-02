/** tvue-crud 查询与按钮权限统一工具（与平台侧保持同一套约定）。 */
export interface CrudPage {
  currentPage: number
  pageSize: number
  total?: number
}

type CrudLoad<P> = (
  paged: P,
  params: Record<string, unknown>,
  done?: () => void,
) => void | Promise<void>

export const queryValue = (
  params: Record<string, unknown> | undefined,
  ...keys: string[]
): string | undefined => {
  for (const key of keys) {
    const value = params?.[key]
    if (value === undefined || value === null) continue
    const text = String(value).trim()
    if (text) return text
  }
  return undefined
}

export const useCrudSearch = <P>(
  load: CrudLoad<P>,
  page?: P,
  search?: Record<string, unknown>,
): {
  onSearchChange: (form: Record<string, unknown>, done?: () => void) => void
  onSearchReset: (form?: Record<string, unknown>) => void
} => {
  const reload = (params: Record<string, unknown>, done?: () => void): void => {
    if (page && typeof (page as unknown as CrudPage).currentPage === 'number') {
      (page as unknown as CrudPage).currentPage = 1
    }
    try {
      Promise.resolve(load(page as P, params)).then(
        () => done?.(),
        () => done?.(),
      )
    } catch {
      done?.()
    }
  }
  return {
    onSearchChange: (form, done) => reload(form || {}, done),
    onSearchReset: () => {
      if (search) Object.keys(search).forEach((key) => delete search[key])
      reload({})
    },
  }
}
