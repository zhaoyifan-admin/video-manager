import { onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { useI18n } from 'vue-i18n'
import {
  createResource,
  deleteResource,
  fetchDictOptions,
  fetchDicts,
  fetchResourceOptions,
  fetchResources,
  listResource,
  updateResource,
  type DictGroup,
  type OptionItem,
  type ResourceField,
  type ResourceMeta,
} from '../api'
import { useCrudSearch } from '../utils/crud'
import { crudPermission } from '../utils/permission'

/** tvue-crud 的列描述（组件内部为宽松类型，此处只声明本项目用到的键）。 */
export interface CrudColumn {
  label: string
  prop: string
  type?: string
  search?: boolean
  width?: number
  minWidth?: number
  span?: number
  hide?: boolean
  dicData?: Array<{ value: string | number; label: string }>
  props?: { label: string; value: string }
  value?: string | number | boolean
  disabled?: boolean
}

/** 资源目录与字典全局缓存：一次拉取，全部页面复用。 */
let resourcesPromise: Promise<ResourceMeta[]> | null = null
let dictsPromise: Promise<DictGroup[]> | null = null

const loadResources = (): Promise<ResourceMeta[]> => {
  if (!resourcesPromise) {
    resourcesPromise = fetchResources().catch((error) => {
      resourcesPromise = null
      throw error
    })
  }
  return resourcesPromise
}

const loadDicts = (): Promise<DictGroup[]> => {
  if (!dictsPromise) {
    dictsPromise = fetchDicts().catch(() => [])
  }
  return dictsPromise
}

/** 字典候选按 dictCode 键控缓存：同一字典码全站只请求一次（失败不缓存，下次重试）。 */
const dictOptionsPromises = new Map<string, Promise<DictGroup[]>>()

export const loadDictOptions = (dictCode = ''): Promise<DictGroup[]> => {
  const key = dictCode || '_all'
  let promise = dictOptionsPromises.get(key)
  if (!promise) {
    promise = fetchDictOptions(dictCode).catch(() => [])
    dictOptionsPromises.set(key, promise)
  }
  return promise
}

/** 字段类型 → tvue-crud 控件类型。 */
const WIDGET_MAP: Record<string, string> = {
  input: 'input',
  textarea: 'textarea',
  number: 'number',
  switch: 'switch',
  date: 'date',
  datetime: 'datetime',
  time: 'time',
  json: 'textarea',
  select: 'select',
}

/** 表格展示的列宽策略。 */
const widthOf = (field: ResourceField): number => {
  if (field.type === 'switch') return 90
  if (field.type === 'number') return 110
  if (field.type === 'date' || field.type === 'datetime') return 150
  if (field.type === 'textarea' || field.type === 'json') return 200
  if (field.type === 'select') return 130
  return 140
}

/** 表格默认展示列数上限，超出的字段只进表单。 */
const VISIBLE_COLUMNS = 9

/**
 * 智慧校园通用 CRUD：以资源目录的字段元数据驱动表格与表单。
 *
 * 设计要点
 * --------
 * 1. 页面只声明「我用的是哪张表」（resource），字段、标签、控件类型全部来自后端元数据，
 *    后端加字段时前端无需改动，避免 137 个页面各自硬编码导致的漂移。
 * 2. 外键字段（ref）自动挂下拉候选，候选来自被引用资源的 options 接口。
 * 3. 字典字段（dictCode）自动挂字典项，字典来自 /meta/dicts。
 */
export const useSchoolCrud = (resourceName: string) => {
  const { t } = useI18n()
  const meta = ref<ResourceMeta | null>(null)
  const data = ref<Array<Record<string, unknown>>>([])
  const search = reactive<Record<string, unknown>>({})
  const page = reactive({ currentPage: 1, pageSize: 10, total: 0 })
  const loading = ref(false)
  const errorMessage = ref('')

  const dictMap = ref<Record<string, Array<{ value: string; label: string }>>>({})
  const refOptions = ref<Record<string, OptionItem[]>>({})

  const permission = crudPermission({
    addBtn: 'school:resource:create',
    editBtn: 'school:resource:update',
    delBtn: 'school:resource:delete',
  })

  const url = (): string => meta.value?.url || ''

  const dictOf = (code: string): Array<{ value: string; label: string }> =>
    dictMap.value[code] || []

  /** 构造列配置：表格列 + 表单项 + 搜索项。 */
  const buildColumns = (): CrudColumn[] => {
    const fields = meta.value?.fields || []
    const columns: CrudColumn[] = []
    let visible = 0
    fields.forEach((field) => {
      const isText = field.type === 'input'
      const column: CrudColumn = {
        label: field.label,
        prop: field.name,
        type: WIDGET_MAP[field.type] || 'input',
        span: field.type === 'textarea' || field.type === 'json' ? 24 : 12,
        width: widthOf(field),
      }
      if (field.type === 'textarea' || field.type === 'json') {
        column.hide = true
      }
      // 外键 → 下拉候选
      if (field.ref) {
        const options = refOptions.value[field.ref] || []
        column.type = 'select'
        column.dicData = options.map((item) => ({ value: item.id, label: item.label }))
        column.props = { label: 'label', value: 'value' }
      } else if (field.dictCode) {
        column.type = 'select'
        column.dicData = dictOf(field.dictCode)
        column.props = { label: 'label', value: 'value' }
      } else if (field.options && field.options.length) {
        // 枚举列 → 下拉 + 中文含义映射
        column.type = 'select'
        column.dicData = field.options
        column.props = { label: 'label', value: 'value' }
      }
      // 搜索项：文本字段与枚举字段各取前若干个
      if (isText && visible < 3) {
        column.search = true
        visible += 1
      } else if ((field.ref || field.dictCode || (field.options && field.options.length)) && visible < 5) {
        column.search = true
        visible += 1
      }
      columns.push(column)
    })
    return columns
  }

  const option = reactive<Record<string, unknown>>({
    card: true,
    border: false,
    stripe: true,
    index: true,
    menuWidth: 150,
    searchSpan: 6,
    searchMenuSpan: 6,
    column: [] as CrudColumn[],
  })

  const refreshColumns = (): void => {
    option.column = buildColumns()
  }

  /**
   * 枚举兜底：库里可能出现元数据未声明的取值（例如历史数据或外部写入）。
   * 逐列比对当前页实际值，缺失时补一个同名候选项，避免下拉渲染出空白单元格。
   */
  const patchEnumOptions = (rows: Array<Record<string, unknown>>): void => {
    const enumFields = (meta.value?.fields || []).filter(
      (field) => field.options && field.options.length && !field.ref && !field.dictCode,
    )
    if (!enumFields.length) return
    const columns = option.column as CrudColumn[]
    enumFields.forEach((field) => {
      const column = columns.find((item) => item.prop === field.name)
      if (!column || !column.dicData) return
      const known = new Set(column.dicData.map((item) => String(item.value)))
      let added = false
      rows.forEach((row) => {
        const value = row[field.name]
        if (value === undefined || value === null || value === '') return
        const text = String(value)
        if (known.has(text)) return
        known.add(text)
        column.dicData!.push({ value: text, label: text })
        added = true
      })
      if (added) {
        // 触发响应式更新：替换数组引用
        column.dicData = [...column.dicData!]
      }
    })
  }

  /** 拉取外键候选：按 ref 聚合，避免同一外键重复请求。 */
  const loadRefOptions = async (fields: ResourceField[]): Promise<void> => {
    const refs = Array.from(new Set(fields.map((field) => field.ref).filter(Boolean) as string[]))
    if (!refs.length) return
    const all = await loadResources()
    await Promise.all(refs.map(async (ref) => {
      const target = all.find((item) => item.name === ref)
      if (!target) return
      try {
        refOptions.value[ref] = await fetchResourceOptions(target.url, { limit: 200 })
      } catch {
        refOptions.value[ref] = []
      }
    }))
  }

  /** 初始化：拉取资源目录、字典、外键候选。 */
  const initialize = async (): Promise<void> => {
    loading.value = true
    errorMessage.value = ''
    try {
      const [all, dicts] = await Promise.all([loadResources(), loadDicts()])
      const target = all.find((item) => item.name === resourceName)
      if (!target) {
        errorMessage.value = `未找到资源「${resourceName}」`
        return
      }
      meta.value = target
      dictMap.value = dicts.reduce<Record<string, Array<{ value: string; label: string }>>>(
        (acc, group) => {
          acc[group.code] = group.items.map((item) => ({ value: item.value, label: item.label }))
          return acc
        },
        {},
      )
      await loadRefOptions(target.fields)
      refreshColumns()
    } catch (error) {
      errorMessage.value = (error as Error).message
    } finally {
      loading.value = false
    }
  }

  const fetchRows = async (
    paged: { currentPage: number; pageSize: number },
    params: Record<string, unknown>,
    done?: () => void,
  ): Promise<void> => {
    if (!meta.value) {
      done?.()
      return
    }
    if (paged) {
      page.currentPage = paged.currentPage
      page.pageSize = paged.pageSize
    }
    try {
      const query: Record<string, unknown> = {
        pageNum: page.currentPage,
        pageSize: page.pageSize,
        sortBy: meta.value.defaultSort,
      }
      Object.entries(params || {}).forEach(([key, value]) => {
        if (value === undefined || value === null || value === '') return
        query[key] = value
      })
      const result = await listResource<Record<string, unknown>>(meta.value.url, query)
      data.value = result.records || []
      page.total = result.total || 0
      patchEnumOptions(data.value)
    } catch (error) {
      ElMessage.error((error as Error).message)
    } finally {
      done?.()
    }
  }

  const { onLoad, onSearchChange, onSearchReset } = useCrudSearch(fetchRows, page, search)

  /** 必填校验：后端只做白名单过滤，业务必填在前端先行拦截。 */
  const validate = (form: Record<string, unknown>): boolean => {
    const required = (meta.value?.fields || []).filter((field) => field.required)
    const missing = required.find((field) => {
      const value = form[field.name]
      return value === undefined || value === null || value === ''
    })
    if (missing) {
      ElMessage.warning(`${t('请填写')}${missing.label}`)
      return false
    }
    return true
  }

  const stripServerFields = (form: Record<string, unknown>): Record<string, unknown> => {
    const payload = { ...form }
    delete payload.id
    delete payload.create_by
    delete payload.create_time
    delete payload.update_by
    delete payload.update_time
    delete payload.customer_id
    delete payload.del_flag
    return payload
  }

  const onSave = async (
    form: Record<string, unknown>,
    done: () => void,
    loading?: () => void,
  ): Promise<void> => {
    if (!validate(form)) {
      loading?.()
      return
    }
    try {
      await createResource(url(), stripServerFields(form))
      ElMessage.success(t('已新增'))
      done()
      await onLoad(page, search)
    } catch (error) {
      ElMessage.error((error as Error).message)
      loading?.()
    }
  }

  const onUpdate = async (
    form: Record<string, unknown> & { id: number },
    _index: number,
    done: () => void,
    loading?: () => void,
  ): Promise<void> => {
    if (!validate(form)) {
      loading?.()
      return
    }
    try {
      await updateResource(url(), form.id, stripServerFields(form))
      ElMessage.success(t('已更新'))
      done?.()
      await onLoad(page, search)
    } catch (error) {
      ElMessage.error((error as Error).message)
      loading?.()
    }
  }

  const onDelete = async (
    row: Record<string, unknown> & { id: number },
    done: () => void,
  ): Promise<void> => {
    try {
      await ElMessageBox.confirm(
        `${t('确认删除该条记录？')}`,
        t('提示'),
        { type: 'warning' },
      )
      await deleteResource(url(), row.id)
      ElMessage.success(t('已删除'))
      done?.()
      await onLoad(page, search)
    } catch (error) {
      if ((error as Error).message !== 'cancel') ElMessage.error((error as Error).message)
    }
  }

  /** 无参重载：按当前分页与筛选条件重新拉取列表。 */
  const reload = async (): Promise<void> => {
    await onLoad(page, search)
  }

  /** 顶部关键字搜索：后端在若干文本列上做模糊匹配。 */
  const keyword = ref('')

  const onKeywordSearch = async (): Promise<void> => {
    if (keyword.value) {
      search.keyword = keyword.value
    } else {
      delete search.keyword
    }
    page.currentPage = 1
    await onLoad(page, search)
  }

  onMounted(() => { void initialize() })

  return {
    t,
    meta,
    data,
    search,
    page,
    option,
    permission,
    loading,
    errorMessage,
    keyword,
    reload,
    initialize,
    refreshColumns,
    onLoad,
    onSearchChange,
    onSearchReset,
    onKeywordSearch,
    onSave,
    onUpdate,
    onDelete,
  }
}
