import { onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { useI18n } from 'vue-i18n'
import { ApiError } from '../api'
import { queryValue, useCrudSearch } from '../utils/crud'
import type { PageResult } from '../types'

const showError = (error: unknown): void => {
  const details = error instanceof ApiError && Array.isArray(error.details) ? error.details : []
  const text = details.length
    ? `${(error as Error).message}：${details.map((item) => (item as { message?: string })?.message || '').join('；')}`
    : (error as Error).message
  ElMessage.error(text)
}

type Column = Record<string, unknown>
type Row = Record<string, unknown> & { id: number }

interface CrudApi<T> {
  list: (params: Record<string, unknown>) => Promise<PageResult<T>>
  create?: (data: Record<string, unknown>) => Promise<unknown>
  update?: (id: number, data: Record<string, unknown>) => Promise<unknown>
  remove?: (id: number) => Promise<unknown>
}

interface Config<T> {
  api: CrudApi<T>
  columns: () => Column[]
  searchKeys?: string[]
  permission?: (key: string) => boolean
  nameKey?: string
  extra?: Record<string, unknown>
}

/** 校务列表页统一 tvue-crud 逻辑：查询事件必须绑定且 done 必调。 */
export const useSchoolCrud = <T extends { id: number }>(config: Config<T>) => {
  const { t } = useI18n()
  const data = ref<Record<string, unknown>[]>([])
  const search = reactive<Record<string, unknown>>({})
  const page = reactive({ currentPage: 1, pageSize: 10, total: 0 })
  const option = reactive<Record<string, unknown>>({
    card: true, border: false, stripe: true, index: true,
    searchSpan: 6, searchMenuSpan: 6, height: 'auto',
    column: config.columns(), ...(config.extra || {}),
  })

  const buildParams = (params: Record<string, unknown>): Record<string, unknown> => {
    const result: Record<string, unknown> = {}
    if (config.searchKeys?.length) {
      const keyword = queryValue(params, 'keyword', ...config.searchKeys)
      if (keyword) result.keyword = keyword
    }
    for (const [key, value] of Object.entries(params || {})) {
      if (key === 'keyword' || value === undefined || value === null || value === '') continue
      result[key] = value
    }
    return result
  }

  const onLoad = async (
    paged: { currentPage: number; pageSize: number },
    params: Record<string, unknown>,
    done?: () => void,
  ): Promise<void> => {
    if (paged) {
      page.currentPage = paged.currentPage
      page.pageSize = paged.pageSize
    }
    try {
      const result = await config.api.list({
        page: page.currentPage, pageSize: page.pageSize, ...buildParams(params || {}),
      })
      data.value = result.items as unknown as Record<string, unknown>[]
      page.total = result.total
      option.column = config.columns()
    } finally {
      done?.()
    }
  }

  const { onSearchChange, onSearchReset } = useCrudSearch(onLoad, page, search)

  const stripId = (form: Record<string, unknown>): Record<string, unknown> => {
    const copy = { ...form }
    delete copy.id
    return copy
  }

  const onSave = async (form: Record<string, unknown>, done: () => void, loading?: () => void): Promise<void> => {
    try {
      if (!config.api.create) throw new Error(t('当前配置不支持新增'))
      await config.api.create(stripId(form))
      ElMessage.success(t('已新增'))
      done()
      await onLoad(page, search)
    } catch (error) {
      showError(error)
      loading?.()
    }
  }

  const onUpdate = async (
    form: Row, _index: number, done: () => void, loading?: () => void,
  ): Promise<void> => {
    try {
      if (!config.api.update) throw new Error(t('当前配置不支持编辑'))
      await config.api.update(form.id, stripId(form))
      ElMessage.success(t('已更新'))
      done?.()
      await onLoad(page, search)
    } catch (error) {
      showError(error)
      loading?.()
    }
  }

  const onDelete = async (row: Row, done: () => void): Promise<void> => {
    try {
      const label = String(row[config.nameKey || 'title'] || row.id)
      await ElMessageBox.confirm(`${t('确认删除「')}${label}${t('」？')}`, t('提示'), { type: 'warning' })
      if (!config.api.remove) throw new Error(t('当前配置不支持删除'))
      await config.api.remove(row.id)
      ElMessage.success(t('已删除'))
      done?.()
      await onLoad(page, search)
    } catch (error) {
      if ((error as Error).message !== 'cancel') showError(error)
    }
  }

  const reload = (): Promise<void> => onLoad(page, search)

  onMounted(() => { void reload() })

  return { data, search, page, option, onLoad, onSearchChange, onSearchReset, onSave, onUpdate, onDelete, reload }
}
