/**
 * tvue-crud 查询与分页事件统一处理。
 *
 * tvue 3.9.x 源码行为：
 * - @on-load 在翻页 / 改 pageSize 时只回传分页对象，不回传查询条件；
 * - 查询条件的唯一真源是 v-model:search，@search-change 只负责触发重新加载；
 * - @search-change 的 done 用于结束按钮 loading，必须由本工具统一调用。
 */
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

/** 从查询参数中取第一个非空值，用于把多个搜索列映射到同一个后端条件 */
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
  /** 绑定 @on-load：同步分页，并始终用 v-model:search 的当前条件加载 */
  onLoad: (paged: P | unknown, params?: Record<string, unknown>, done?: () => void) => Promise<void>
  /** 对应 @search-change="onSearchChange"，签名为 (form, done) */
  onSearchChange: (form: Record<string, unknown>, done?: () => void) => void
  /** 对应 @search-reset="onSearchReset"，签名为 (form) */
  onSearchReset: (form?: Record<string, unknown>) => void
}

/**
 * 生成 crud 列表加载与查询/清空事件处理函数。
 *
 * @param load 页面已有的加载函数（分页、条件、done 签名不变）
 * @param page 可选的分页对象，用于同步 tvue 回传的 currentPage/pageSize/total
 * @param search 可选的 v-model:search 对象，作为筛选条件的唯一真源
 */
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
    // 翻页时 tvue 不传 params；search 为准，params 仅兼容手工调用与 searchProp 映射。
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
