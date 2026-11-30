/**
 * tvue-crud 查询表单事件统一处理。
 *
 * tvue-crud 的「查询」「清空」按钮只会派发 search-change / search-reset，
 * 不会自动触发 on-load；业务侧必须在这两个事件里自行重新加载数据。
 * search-change 的 done 用于结束按钮 loading，必须调用。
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

export interface CrudSearchHandlers {
  /** 对应 @search-change="onSearchChange"，签名为 (form, done) */
  onSearchChange: (form: Record<string, unknown>, done?: () => void) => void
  /** 对应 @search-reset="onSearchReset"，签名为 (form) */
  onSearchReset: (form?: Record<string, unknown>) => void
}

/**
 * 生成 crud 查询/清空事件处理函数。
 *
 * - 查询：回到第 1 页，用表单值重新加载，结束后调用 done；
 * - 清空：同步清空 v-model:search，回到第 1 页并加载无过滤条件的数据。
 *
 * @param load 页面已有的 onLoad（分页、条件、done 签名不变）
 * @param page 可选的响应式分页对象，存在时重置 currentPage
 * @param search 可选的 v-model:search 对象，清空事件时同步置空
 */
export const useCrudSearch = <P>(
  load: CrudLoad<P>,
  page?: P,
  search?: Record<string, unknown>,
): CrudSearchHandlers => {
  const reload = (params: Record<string, unknown>, done?: () => void): void => {
    if (page && typeof (page as unknown as CrudPage).currentPage === 'number') {
      (page as unknown as CrudPage).currentPage = 1
    }
    // 不把 done 透传给 load：由这里统一收口，避免页面重复关闭 loading。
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
