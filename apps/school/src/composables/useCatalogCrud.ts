import { onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { useI18n } from 'vue-i18n'
import { ApiError, createCatalog, deleteCatalog, listCatalog, updateCatalog } from '../api'
import { CATALOG_SPECS, DEFAULT_SPEC, type CatalogSpec } from '../configs/catalog'
import { queryValue, useCrudSearch } from '../utils/crud'
import { crudPermission } from '../utils/permission'

type Column = Record<string, unknown>
type Row = Record<string, unknown> & { id: number }

const TEXT_FIELDS: Record<string, string[]> = {
  exams: ['examName', 'location'], homework: ['title'], enrollments: ['reason'],
  awards: ['title', 'reason'], aids: ['remark'], assessments: [],
  alerts: ['detail'], growth: ['title'], 'mentor-records': ['followUp'],
  'home-contacts': ['followUp'], meetings: ['meetingTitle', 'location'],
  calendar: ['eventTitle'], dorms: ['dormCode', 'building', 'roomNo'],
  'dorm-assigns': [], repairs: ['location', 'description'], cards: ['cardNo'],
  books: ['bookTitle', 'author', 'isbn'], borrows: [], assets: ['assetNo', 'assetName', 'location'],
  'research-projects': ['projectName'], 'research-outputs': ['title'],
  'teaching-research': ['activityTitle'], visitors: ['visitorName', 'visitorPhone'],
  'access-logs': ['gateName'], messages: ['title'],
}

const FILTER_PARAMS = [
  'examType', 'streamStatus', 'changeType', 'recordType', 'level', 'aidType', 'applyStatus',
  'dimension', 'alertType', 'alertLevel', 'meetingType', 'eventType', 'repairType',
  'handleStatus', 'cardType', 'assetType', 'projectType', 'outputType', 'mentorType',
  'contactType', 'accessType', 'channel', 'status',
]

const showError = (error: unknown): void => {
  const details = error instanceof ApiError && Array.isArray(error.details) ? error.details : []
  const text = details.length
    ? `${(error as Error).message}：${details.map((item) => (item as { message?: string })?.message || '').join('；')}`
    : (error as Error).message
  ElMessage.error(text)
}

/** 校务通用台账 tvue-crud 逻辑：列、查询、增删改与按钮权限全部按 resource 驱动。 */
export const useCatalogCrud = (resource: string) => {
  const { t } = useI18n()
  const spec: CatalogSpec = CATALOG_SPECS[resource] || DEFAULT_SPEC
  const data = ref<Record<string, unknown>[]>([])
  const search = reactive<Record<string, unknown>>({})
  const page = reactive({ currentPage: 1, pageSize: 10, total: 0 })
  const permission = crudPermission({
    addBtn: `${spec.permPrefix}:create`,
    editBtn: `${spec.permPrefix}:update`,
    delBtn: `${spec.permPrefix}:delete`,
  })
  const option = reactive<Record<string, unknown>>({
    card: true, border: false, stripe: true, index: true, menuWidth: 150,
    searchSpan: 6, searchMenuSpan: 6,  column: spec.columns(t),
  })

  const buildParams = (params: Record<string, unknown>): Record<string, unknown> => {
    const result: Record<string, unknown> = {}
    const keyword = queryValue(params, 'keyword', ...(TEXT_FIELDS[resource] || []))
    if (keyword) result.keyword = keyword
    FILTER_PARAMS.forEach((key) => {
      const value = queryValue(params, key)
      if (value !== undefined && value !== null && value !== '') result[key] = value
    })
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
      const result = await listCatalog(resource, {
        page: page.currentPage, pageSize: page.pageSize, ...buildParams(params || {}),
      })
      data.value = result.items as unknown as Record<string, unknown>[]
      page.total = result.total
      option.column = spec.columns(t)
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
      await createCatalog(resource, stripId(form))
      ElMessage.success(t('已新增'))
      done()
      await onLoad(page, search)
    } catch (error) {
      showError(error)
      loading?.()
    }
  }

  const onUpdate = async (form: Row, _index: number, done: () => void, loading?: () => void): Promise<void> => {
    try {
      await updateCatalog(resource, form.id, stripId(form))
      ElMessage.success(t('已更新'))
      done()
      await onLoad(page, search)
    } catch (error) {
      showError(error)
      loading?.()
    }
  }

  const onDelete = async (row: Row, done: () => void): Promise<void> => {
    try {
      const label = String(row[spec.nameKey || 'title'] || row.id)
      await ElMessageBox.confirm(`${t('确认删除「')}${label}${t('」？')}`, t('提示'), { type: 'warning' })
      await deleteCatalog(resource, row.id)
      ElMessage.success(t('已删除'))
      done()
      await onLoad(page, search)
    } catch (error) {
      if ((error as Error).message !== 'cancel') showError(error)
    }
  }

  const reload = (): Promise<void> => onLoad(page, search)

  onMounted(() => { void reload() })

  return { data, search, page, option, permission, onLoad, onSearchChange, onSearchReset, onSave, onUpdate, onDelete, reload }
}
