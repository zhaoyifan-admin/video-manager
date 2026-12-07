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

export interface CrudSearchHandlers<P = unknown> {
  onLoad: (paged: P | unknown, params?: Record<string, unknown>, done?: () => void) => Promise<void>
  onSearchChange: (form: Record<string, unknown>, done?: () => void) => void
  onSearchReset: (form?: Record<string, unknown>) => void
}

/** tvue 翻页只回传分页对象；筛选条件以 v-model:search 为准。 */
export const useCrudSearch = <P>(
  load: CrudLoad<P>,
  page?: P,
  search?: Record<string, unknown>,
): CrudSearchHandlers<P> => {
  const pageState = page as unknown as CrudPage | undefined
  const resetPage = (): void => {
    if (pageState && typeof pageState.currentPage === 'number') pageState.currentPage = 1
  }
  const syncPage = (paged: unknown): void => {
    if (!pageState || !paged || typeof paged !== 'object') return
    const value = paged as Partial<CrudPage>
    if (typeof value.currentPage === 'number') pageState.currentPage = value.currentPage
    if (typeof value.pageSize === 'number') pageState.pageSize = value.pageSize
    if (typeof value.total === 'number') pageState.total = value.total
  }
  const replaceSearch = (form: Record<string, unknown>): void => {
    if (!search) return
    Object.keys(search).forEach((key) => delete search[key])
    Object.assign(search, form || {})
  }
  const run = (params: Record<string, unknown>, done?: () => void): Promise<void> => {
    const filters = { ...(search || {}), ...(params || {}) }
    try {
      return Promise.resolve(load(page as P, filters)).then(
        () => { done?.() },
        () => { done?.() },
      )
    } catch {
      done?.()
      return Promise.resolve()
    }
  }
  return {
    onLoad: (paged, params, done) => {
      syncPage(paged)
      return run(params || {}, done)
    },
    onSearchChange: (form, done) => {
      replaceSearch(form || {})
      resetPage()
      run(search || form || {}, done)
    },
    onSearchReset: () => {
      replaceSearch({})
      resetPage()
      run({})
    },
  }
}
