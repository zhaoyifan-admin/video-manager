<script setup lang="ts">
import {reactive, ref, watch} from 'vue'
import {ElMessage, ElMessageBox} from 'element-plus'
import {can, crudPermission} from '@/utils/permission'
import {queryValue, useCrudSearch} from '@/utils/crud'
import {
  createCatalogStyle, deleteCatalogStyle, listCatalogStyles, updateCatalogStyle,
  type CatalogBrand, type CatalogStyle,
} from '@/api/catalog'

const props = defineProps<{
  modelValue: boolean
  seriesId: number
  seriesTitle: string
  brand: CatalogBrand
}>()

const emit = defineEmits<{
  (e: 'update:modelValue', value: boolean): void
  (e: 'changed'): void
}>()

const permission = crudPermission({
  addBtn: `catalog:${props.brand}:manage`,
  editBtn: `catalog:${props.brand}:manage`,
  delBtn: `catalog:${props.brand}:manage`,
})

const data = ref<CatalogStyle[]>([])
const search = reactive<Record<string, unknown>>({})
const page = reactive({currentPage: 1, pageSize: 20, total: 0})

const option = reactive<Record<string, unknown>>({
  card: true, border: false, stripe: true, searchSpan: 6,
  menuWidth: 160,
  addBtn: true, editBtn: true, delBtn: true, refreshBtn: true,
  column: [
    {label: '关键字', prop: 'keyword', hide: true, search: true, searchPlaceholder: '款式名 / 英文名'},
    {label: '仅隐藏款', prop: 'onlySecret', hide: true, search: true, type: 'switch'},
    {label: '序号', prop: 'styleNo', type: 'number', width: 90},
    {label: '款式名称', prop: 'styleName', search: true, span: 12},
    {label: '英文名', prop: 'styleEn', span: 12},
    {label: '含盒参考重量', prop: 'weight', width: 130},
    {label: '款式参考价（元）', prop: 'referencePrice', type: 'number', width: 140},
    {label: '隐藏/惊喜款', prop: 'isSecret', type: 'switch', value: false},
    {label: '款式图 URL', prop: 'artUrl', hide: true, span: 24},
  ],
})

const fetchRows = async (
    paged: {currentPage: number; pageSize: number},
    params: Record<string, unknown>,
    done?: () => void,
): Promise<void> => {
  if (!props.seriesId) {
    data.value = []
    page.total = 0
    done?.()
    return
  }
  if (paged) {
    page.currentPage = paged.currentPage
    page.pageSize = paged.pageSize
  }
  try {
    const result = await listCatalogStyles({
      seriesId: props.seriesId,
      page: page.currentPage,
      pageSize: page.pageSize,
      keyword: queryValue(params, 'keyword', 'styleName'),
      onlySecret: params?.onlySecret ? true : undefined,
    })
    data.value = result.items
    page.total = result.total
  } finally {
    done?.()
  }
}

const {onLoad, onSearchChange, onSearchReset} = useCrudSearch(fetchRows, page, search)

watch(() => props.modelValue, (open) => {
  if (open) {
    Object.keys(search).forEach((key) => delete search[key])
    page.currentPage = 1
    void onLoad(page, search)
  }
})

const close = (): void => emit('update:modelValue', false)

const onSave = async (form: Record<string, unknown>, done: () => void, loading?: () => void): Promise<void> => {
  try {
    await createCatalogStyle({...form, seriesId: props.seriesId})
    ElMessage.success('款式已新增')
    done()
    emit('changed')
    await onLoad(page, search)
  } catch (error) {
    ElMessage.error((error as Error).message)
    loading?.()
  }
}

const onUpdate = async (
    form: Record<string, unknown> & {id: number},
    _index: number,
    done: () => void,
    loading?: () => void,
): Promise<void> => {
  try {
    const {id, ...payload} = form
    await updateCatalogStyle(id, payload)
    ElMessage.success('款式已更新')
    done?.()
    emit('changed')
    await onLoad(page, search)
  } catch (error) {
    ElMessage.error((error as Error).message)
    loading?.()
  }
}

const onDelete = async (row: CatalogStyle, _index: number, done: () => void): Promise<void> => {
  try {
    await ElMessageBox.confirm(`确认删除款式「${row.styleName}」？`, '提示', {type: 'warning'})
  } catch {
    done()
    return
  }
  try {
    await deleteCatalogStyle(row.id!)
    ElMessage.success('款式已删除')
    done?.()
    emit('changed')
    await onLoad(page, search)
  } catch (error) {
    ElMessage.error((error as Error).message)
    done()
  }
}

const canManage = can(`catalog:${props.brand}:manage`)
</script>

<template>
  <el-dialog
      :model-value="modelValue"
      :title="`款式维护 · ${seriesTitle}`"
      width="880px"
      destroy-on-close
      @update:model-value="close"
  >
    <tvue-crud
        v-if="canManage"
        :permission="permission"
        :option="option"
        :data="data"
        :page="page"
        v-model:search="search"
        @on-load="onLoad"
        @refresh-change="onLoad"
        @search-change="onSearchChange"
        @search-reset="onSearchReset"
        @row-save="onSave"
        @row-update="onUpdate"
        @row-del="onDelete"
    />
    <el-alert v-else type="warning" :closable="false" title="当前账号无图鉴维护权限" />
  </el-dialog>
</template>
