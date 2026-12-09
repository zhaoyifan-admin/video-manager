import { onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { useI18n } from 'vue-i18n'
import {
  createAsset, createOwner, deleteAsset, deleteOwner, listAssets, listOwners,
  updateAsset, updateOwner,
} from '../api'
import { useRegistryStore } from '../stores/registry'
import { queryValue, useCrudSearch } from '../utils/crud'
import { crudPermission } from '../utils/permission'
import type { DictOptionSet, FormOptions, OptionItem } from '../types'

export type CrudResource = 'communities' | 'buildings' | 'units' | 'rooms' | 'owners'

type Column = Record<string, unknown>
type Translate = (key: string) => string

interface Options {
  dicts: Record<string, Array<{ value: string; label: string }>>
  departments: Array<{ id: number; name: string }>
  communities: OptionItem[]
  buildings: OptionItem[]
  units: OptionItem[]
  rooms: OptionItem[]
}

const TEXT_FIELDS: Record<CrudResource, string[]> = {
  communities: ['communityCode', 'communityName', 'contactName', 'address'],
  buildings: ['buildingCode', 'buildingName'],
  units: ['unitCode', 'unitName'],
  rooms: ['roomCode', 'roomName'],
  owners: ['ownerName', 'phone'],
}

const SEARCH_PARAMS = [
  'communityId', 'buildingId', 'unitId', 'roomId',
  'communityType', 'buildingType', 'roomType', 'useStatus', 'ownerType', 'idType',
]

/**
 * 物业档案 tvue-crud 页面统一逻辑：列配置、级联选项、查询、增删改与按钮权限。
 * 字段配置只描述展示，实际写入字段由后端白名单再次校验。
 */
export const usePropertyCrud = (resource: CrudResource) => {
  const { t } = useI18n()
  const translate = t as Translate
  // 字典/部门/资产候选走会话级缓存：多个台账页共用，写操作后定向失效。
  const registryStore = useRegistryStore()
  const data = ref<Record<string, unknown>[]>([])
  const search = reactive<Record<string, unknown>>({})
  const page = reactive({ currentPage: 1, pageSize: 10, total: 0 })
  const options = reactive<Options>({
    dicts: {}, departments: [], communities: [], buildings: [], units: [], rooms: [],
  })
  const permission = resource === 'owners'
    ? crudPermission({
        addBtn: 'property:customer:create',
        editBtn: 'property:customer:update',
        delBtn: 'property:customer:delete',
      })
    : crudPermission({
        addBtn: 'property:asset:create',
        editBtn: 'property:asset:update',
        delBtn: 'property:asset:delete',
      })

  const dict = (code: string): Column[] => options.dicts[code] || []

  const select = (prop: string, label: string, values: () => Column[], extra: Column = {}): Column => ({
    label: translate(label), prop, type: 'select', dicData: values(),
    props: { label: 'label', value: 'value' }, span: 12, ...extra,
  })

  const columns = (): Column[] => {
    const base: Column[] = []
    const add = (column: Column): void => { base.push(column) }
    if (resource === 'communities') {
      add({ label: t('项目编码'), prop: 'communityCode', search: true, width: 140 })
      add({ label: t('项目名称'), prop: 'communityName', search: true, minWidth: 160 })
      add(select('communityType', '项目类型', () => dict('prop_community_type'), { search: true, width: 110 }))
      add(select('deptId', '归属部门', () => options.departments.map((d) => ({ value: d.id, label: d.name })), { width: 120 }))
      add({ label: t('省'), prop: 'province', span: 12, hide: true })
      add({ label: t('市'), prop: 'city', span: 12, hide: true })
      add({ label: t('区'), prop: 'district', span: 12, hide: true })
      add({ label: t('详细地址'), prop: 'address', span: 24, minWidth: 180 })
      add({ label: t('物业公司'), prop: 'companyName', span: 12, hide: true })
      add({ label: t('联系人'), prop: 'contactName', span: 12 })
      add({ label: t('联系电话'), prop: 'contactPhone', span: 12 })
      add({ label: t('创建时间'), prop: 'createdAt', addDisplay: false, editDisplay: false, width: 160 })
    } else if (resource === 'buildings') {
      add(select('communityId', '所属项目', () => options.communities, { search: true, width: 140 }))
      add({ label: t('楼栋编码'), prop: 'buildingCode', search: true, width: 130 })
      add({ label: t('楼栋名称'), prop: 'buildingName', search: true })
      add(select('buildingType', '楼栋类型', () => dict('prop_building_type'), { search: true, width: 110 }))
      add({ label: t('地上层数'), prop: 'floors', type: 'number', span: 12, width: 100 })
      add({ label: t('单元数'), prop: 'unitCount', type: 'number', span: 12, width: 100 })
      add({ label: t('竣工日期'), prop: 'completedAt', type: 'date', span: 12, width: 130 })
    } else if (resource === 'units') {
      add(select('communityId', '所属项目', () => options.communities, { search: true, width: 140 }))
      add(select('buildingId', '所属楼栋', () => options.buildings, { search: true, width: 130 }))
      add({ label: t('单元编码'), prop: 'unitCode', search: true, width: 120 })
      add({ label: t('单元名称'), prop: 'unitName', search: true })
      add({ label: t('层数'), prop: 'floors', type: 'number', span: 12, width: 90 })
      add({ label: t('有电梯'), prop: 'elevatorFlag', type: 'switch', span: 12, value: false, width: 90 })
      add({ label: t('楼梯数'), prop: 'stairCount', type: 'number', span: 12, width: 90 })
    } else if (resource === 'rooms') {
      add(select('communityId', '所属项目', () => options.communities, { search: true, width: 140 }))
      add(select('buildingId', '所属楼栋', () => options.buildings, { search: true, width: 130 }))
      add(select('unitId', '所属单元', () => options.units, { search: true, width: 120 }))
      add({ label: t('房屋编码'), prop: 'roomCode', search: true, width: 120 })
      add({ label: t('房屋名称'), prop: 'roomName', search: true, width: 110 })
      add({ label: t('楼层'), prop: 'floor', type: 'number', span: 12, width: 90 })
      add(select('roomType', '房屋类型', () => dict('prop_room_type'), { search: true, width: 110 }))
      add({ label: t('建筑面积'), prop: 'area', type: 'number', span: 12, width: 110 })
      add(select('orientation', '朝向', () => dict('prop_orientation'), { span: 12, width: 90 }))
      add(select('useStatus', '使用状态', () => dict('prop_room_status'), { search: true, width: 110 }))
    } else {
      add(select('communityId', '所属项目', () => options.communities, { search: true, width: 140 }))
      add(select('roomId', '关联房屋', () => options.rooms, { search: true, width: 130 }))
      add({ label: t('姓名'), prop: 'ownerName', search: true, width: 120 })
      add(select('ownerType', '客户类型', () => dict('prop_owner_type'), { search: true, width: 110 }))
      add(select('idType', '证件类型', () => dict('prop_id_type'), { span: 12, width: 120 }))
      add({ label: t('证件号码'), prop: 'idNo', span: 12, minWidth: 170 })
      add({ label: t('手机号'), prop: 'phone', search: true, span: 12, width: 130 })
      add(select('relation', '与业主关系', () => dict('prop_relation'), { span: 12, width: 120 }))
      add({ label: t('主业主'), prop: 'isPrimary', type: 'switch', span: 12, value: false, width: 90 })
      add({ label: t('入住日期'), prop: 'moveInDate', type: 'date', span: 12, width: 130 })
    }
    add({ label: t('状态'), prop: 'status', type: 'switch', span: 12, value: true, width: 90 })
    add({ label: t('备注'), prop: 'remark', span: 24, hide: true })
    return base
  }

  const option = reactive<Record<string, unknown>>({
    card: true, border: false, stripe: true, index: true, menuWidth: 150,
    searchSpan: 6, searchMenuSpan: 6,  column: columns(),
  })

  const refreshColumns = (): void => { option.column = columns() }

  const loadOptions = async (): Promise<void> => {
    try {
      const [dictResult, formOptions] = await Promise.all([
        registryStore.ensureDictOptions(), registryStore.ensureFormOptions(),
      ])
      dictResult.items.forEach((group: DictOptionSet) => {
        if (group.code.startsWith('prop_')) {
          options.dicts[group.code] = group.items.map((item) => ({ value: item.value, label: item.label }))
        }
      })
      // /system/options 现在返回部门树；物业「归属部门」用普通 select，需展平以保留子部门。
      options.departments = formOptions.departments.flatMap(function flatten(
        node: FormOptions['departments'][number],
      ): Array<{ id: number; name: string }> {
        return [{ id: node.id, name: node.name }, ...(node.children || []).flatMap(flatten)]
      })
    } catch {
      // 字典/部门候选失败不阻塞主表加载
    }
  }

  const loadCascades = async (): Promise<void> => {
    if (resource === 'communities') return
    try {
      const [communities, buildings, units, rooms] = await Promise.all([
        registryStore.ensureAssetOptions('communities'),
        registryStore.ensureAssetOptions('buildings'),
        (resource === 'rooms' || resource === 'owners') ? registryStore.ensureAssetOptions('units') : Promise.resolve([]),
        resource === 'owners' ? registryStore.ensureAssetOptions('rooms') : Promise.resolve([]),
      ])
      options.communities = communities
      options.buildings = buildings
      options.units = units
      options.rooms = rooms
    } catch {
      // 级联候选失败时保持旧值
    }
  }

  const buildParams = (params: Record<string, unknown>): Record<string, unknown> => {
    const result: Record<string, unknown> = {}
    const keyword = queryValue(params, 'keyword', ...TEXT_FIELDS[resource])
    if (keyword) result.keyword = keyword
    SEARCH_PARAMS.forEach((key) => {
      const value = queryValue(params, key)
      if (value) result[key] = value
    })
    if (params.status !== undefined && params.status !== null && params.status !== '') {
      result.status = Number(params.status)
    }
    return result
  }

  const fetchRows = async (
    paged: { currentPage: number; pageSize: number },
    params: Record<string, unknown>,
    done?: () => void,
  ): Promise<void> => {
    if (paged) {
      page.currentPage = paged.currentPage
      page.pageSize = paged.pageSize
    }
    try {
      const query = {
        page: page.currentPage,
        pageSize: page.pageSize,
        ...buildParams(params || {}),
      }
      const result = resource === 'owners'
        ? await listOwners(query)
        : await listAssets(resource, query)
      data.value = result.items as unknown as Record<string, unknown>[]
      page.total = result.total
      await loadCascades()
      refreshColumns()
    } finally {
      done?.()
    }
  }

  const { onLoad, onSearchChange, onSearchReset } = useCrudSearch(fetchRows, page, search)

  const removeId = (form: Record<string, unknown>): Record<string, unknown> => {
    const payload = { ...form }
    delete payload.id
    return payload
  }

  const onSave = async (
    form: Record<string, unknown>,
    done: () => void,
    loading?: () => void,
  ): Promise<void> => {
    try {
      if (resource === 'owners') await createOwner(removeId(form))
      else await createAsset(resource, removeId(form))
      // 资产/业主写操作影响级联候选下拉，整体失效后由下一次加载重建。
      registryStore.invalidatePrefix('asset-options')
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
    try {
      if (resource === 'owners') await updateOwner(form.id, removeId(form))
      else await updateAsset(resource, form.id, removeId(form))
      registryStore.invalidatePrefix('asset-options')
      ElMessage.success(t('已更新'))
      done?.()
      await onLoad(page, search)
    } catch (error) {
      ElMessage.error((error as Error).message)
      loading?.()
    }
  }

  const onDelete = async (row: Record<string, unknown> & { id: number }, done: () => void): Promise<void> => {
    try {
      await ElMessageBox.confirm(`${t('确认删除「')}${row[Object.keys(row).find((key) => key.endsWith('Name') && key !== 'communityName') || 'id']}${t('」？')}`, t('提示'), { type: 'warning' })
      if (resource === 'owners') await deleteOwner(row.id)
      else await deleteAsset(resource, row.id)
      registryStore.invalidatePrefix('asset-options')
      ElMessage.success(t('已删除'))
      done?.()
      await onLoad(page, search)
    } catch (error) {
      if ((error as Error).message !== 'cancel') ElMessage.error((error as Error).message)
    }
  }

  onMounted(() => { void loadOptions() })

  return {
    t, data, search, page, option, permission,
    onLoad, onSearchChange, onSearchReset, onSave, onUpdate, onDelete,
  }
}
