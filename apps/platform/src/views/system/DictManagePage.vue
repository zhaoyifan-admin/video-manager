<template>
  <div class="console-page">
    <tvue-crud
        ref="typeCrudRef"
        :permission="typePermission"
        :option="option"
        :data="data"
        :page="page"
        v-model:search="search"
        :before-open="onBeforeOpen"
        @on-load="onLoad"
        @search-change="onSearchChange"
        @search-reset="onSearchReset"
        @row-save="onSave"
        @row-update="onUpdate"
        @row-del="onDelete"
    >
      <template #menu-left="{ size }">
        <el-button v-if="can('system:dict:update')" type="primary" plain :size="size" :loading="refreshing"
                   @click="doRefreshCache">
          {{ t("刷新字典缓存") }}
        </el-button>
      </template>
      <template #menu="{ row, size }">
        <el-button v-if="can('system:dict:item')" link type="primary" @click="openItems(row as DictType)">
          <el-icon :size="size">
            <Menu/>
          </el-icon>
          <span>{{ t("字典项") }}</span>
        </el-button>
      </template>
      <template #name="{ row }">
        <span>{{ dictName(row as DictType) }}</span>
      </template>
      <!-- 字典名称译文：中文源文案在上面「字典名称」录入；译文为「语言下拉 + 输入框」形态，
           候选由「国际化管理」的语言注册表驱动，与字典项词条共用同一语言选中值（联动切换） -->
      <template #i18n-form="{ value }">
        <div v-if="locale.translateOptions.length" class="flex w-full items-center gap-2">
          <el-select class="flex-1 shrink-0" :model-value="currentI18nLang"
                     @update:model-value="i18nLang = $event">
            <el-option v-for="lang in locale.translateOptions" :key="lang.code"
                       :label="lang.label" :value="lang.code"/>
          </el-select>
          <el-input class="flex-3" :model-value="String(value?.[currentI18nLang] || '')"
                    :placeholder="t('选填，留空则显示中文')"
                    @update:model-value="setI18nField(value, currentI18nLang, $event)"/>
        </div>
        <div v-else class="text-xs text-[var(--el-text-color-placeholder)]">
          {{ t('请先在「国际化管理」中启用一种非中文语言') }}
        </div>
      </template>
      <template #enabled="{ row }">
        <el-tag :type="row.enabled ? 'success' : 'danger'" size="small">
          {{ row.enabled ? t('启用') : t('停用') }}
        </el-tag>
      </template>
    </tvue-crud>

    <el-dialog v-model="itemVisible" :title="`${t('字典项 · ')}${activeType ? dictName(activeType) : ''}`" width="820px"
               destroy-on-close>
      <tvue-crud
          ref="itemCrudRef"
          :permission="itemPermission"
          :option="itemOption"
          :data="items"
          :page="itemPage"
          v-model:search="itemSearch"
          :before-open="onItemBeforeOpen"
          @on-load="onItemLoad"
          @search-change="onItemSearchChange"
          @search-reset="onItemSearchReset"
          @row-save="onItemSave"
          @row-update="onItemUpdate"
          @row-del="onItemDelete"
      >
        <template #label="{ row }">
          <span>{{ dictItemLabel(row as DictItem) }}</span>
        </template>
        <!-- 字典项文案译文：中文源文案在「显示文案」录入；同为「语言下拉 + 输入框」形态 -->
        <template #i18n-form="{ value }">
          <div v-if="locale.translateOptions.length" class="flex w-full items-center gap-2">
            <el-select class="flex-1 shrink-0" :model-value="currentI18nLang"
                       @update:model-value="i18nLang = $event">
              <el-option v-for="lang in locale.translateOptions" :key="lang.code"
                         :label="lang.label" :value="lang.code"/>
            </el-select>
            <el-input class="flex-3" :model-value="String(value?.[currentI18nLang] || '')"
                      :placeholder="t('选填，留空则显示中文')"
                      @update:model-value="setI18nField(value, currentI18nLang, $event)"/>
          </div>
          <div v-else class="text-xs text-[var(--el-text-color-placeholder)]">
            {{ t('请先在「国际化管理」中启用一种非中文语言') }}
          </div>
        </template>
        <template #enabled="{ row }">
          <el-tag :type="row.enabled ? 'success' : 'danger'" size="small">
            {{ row.enabled ? t('启用') : t('停用') }}
          </el-tag>
        </template>
      </tvue-crud>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import {localizedMenu, t} from '@/locales'
import {can, crudPermission} from '@/utils/permission'
import {queryValue, useCrudSearch} from '@/utils/crud'
import {computed, onMounted, reactive, ref} from 'vue'
import {ElMessage, ElMessageBox} from 'element-plus'
import {
  createDictItem, createDictType, deleteDictItem, deleteDictType, listDictItems,
  listDictTypes, refreshDictCache, updateDictItem, updateDictType,
  type DictItem, type DictType,
} from '../../api'
import {useLocaleStore} from '../../stores/locale'

const locale = useLocaleStore()
const typePermission = crudPermission({
  addBtn: 'system:dict:create',
  editBtn: 'system:dict:update',
  delBtn: 'system:dict:delete',
})
const itemPermission = crudPermission({
  addBtn: 'system:dict:item',
  editBtn: 'system:dict:item',
  delBtn: 'system:dict:item',
})

/** 写入表单里 i18n 对象的某个语言译文。 */
const setI18nField = (target: Record<string, unknown> | undefined, lang: string, text: unknown): void => {
  if (!target) return
  target[lang] = String(text ?? '')
}

/** 弹窗译文「下拉 + 输入框」形态：字典类型与字典项词条共用同一语言选中值
 *  （空值回落首个已启用语言），候选由「国际化管理」的语言注册表驱动。 */
const i18nLang = ref('')
const currentI18nLang = computed(() => i18nLang.value || locale.translateOptions[0]?.code || '')

const data = ref<DictType[]>([])
const typeCrudRef = ref<{ tableForm?: Record<string, unknown> }>()
const itemCrudRef = ref<{ tableForm?: Record<string, unknown> }>()
const search = reactive<Record<string, unknown>>({})
const page = reactive({currentPage: 1, pageSize: 10, total: 0})
const refreshing = ref(false)
const option = reactive<Record<string, unknown>>({
  card: true, border: false, stripe: true, index: true, searchSpan: 6,
  addBtn: true, editBtn: true, delBtn: true,
  column: [
    {label: t("字典编码"), prop: 'code', search: true, width: 160},
    {label: t("字典名称"), prop: 'name', search: true, span: 12},
    {label: t("字典项数"), prop: 'itemCount', addDisplay: false, editDisplay: false, width: 100},
    {label: t("状态"), prop: 'enabled', type: 'switch', value: true},
    {label: t("国际化词条"), prop: 'i18n', hide: true, display: true},
    {label: t("备注"), prop: 'remark', type: 'textarea', span: 24},
  ],
})

const fetchTypeRows = async (paged: {
  currentPage: number;
  pageSize: number
}, params: Record<string, unknown>, done?: () => void): Promise<void> => {
  if (paged) {
    page.currentPage = paged.currentPage;
    page.pageSize = paged.pageSize
  }
  try {
    const result = await listDictTypes({
      page: page.currentPage, pageSize: page.pageSize,
      keyword: queryValue(params, 'keyword', 'code', 'name'),
    })
    data.value = result.items
    page.total = result.total
  } finally {
    done?.()
  }
}

const {onLoad, onSearchChange, onSearchReset} = useCrudSearch(fetchTypeRows, page, search)

/** 打开新增/编辑弹窗时确保 i18n 是独立对象，避免复用上次表单状态。 */
const onBeforeOpen = (callback: () => void): void => {
  const form = typeCrudRef.value?.tableForm
  if (form) form.i18n = {...((form.i18n as Record<string, string>) || {})}
  callback()
}

const onSave = async (form: Record<string, unknown>, done: () => void, loading?: () => void): Promise<void> => {
  try {
    await createDictType({...form, i18n: form.i18n || {}})
    ElMessage.success(t("字典类型已创建"))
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
    const {id, ...payload} = form
    await updateDictType(id, {...payload, i18n: payload.i18n || {}})
    ElMessage.success(t("字典类型已更新"))
    done?.()
    await onLoad(page, search)
  } catch (error) {
    ElMessage.error((error as Error).message)
    loading?.()
  }
}

const onDelete = async (row: DictType, index: number, done: () => void): Promise<void> => {
  try {
    await ElMessageBox.confirm(`${t('确认删除字典「')}${row.name}${t('」及其全部字典项？')}`, t("提示"), {type: 'warning'})
    await deleteDictType(row.id)
    ElMessage.success(t("字典类型已删除"))
    done?.()
    await onLoad(page, search)
  } catch (error) {
    if ((error as Error).message !== 'cancel') ElMessage.error((error as Error).message)
  }
}

const doRefreshCache = async (): Promise<void> => {
  refreshing.value = true
  try {
    await refreshDictCache()
    ElMessage.success(t("字典缓存已刷新"))
  } catch (error) {
    ElMessage.error((error as Error).message)
  } finally {
    refreshing.value = false
  }
}

// ---------------- 字典项 ----------------

const itemVisible = ref(false)
const activeType = ref<DictType | null>(null)
const items = ref<DictItem[]>([])
const itemSearch = reactive<Record<string, unknown>>({})
const itemPage = reactive({currentPage: 1, pageSize: 10, total: 0})
const itemOption = reactive<Record<string, unknown>>({
  border: false, stripe: true, index: true, menuWidth: 130, size: 'small', searchSpan: 8,
  addBtn: true, editBtn: true, delBtn: true, height: '350px',
  column: [
    {label: t("字典值"), prop: 'value', search: true, span: 12},
    {label: t("显示文案"), prop: 'label', search: true, span: 12},
    {label: t("排序"), prop: 'sortNo', type: 'number', span: 12, hide: true},
    {label: t("状态"), prop: 'enabled', type: 'switch', span: 12, value: true},
    {label: t("字典类型"), prop: 'dictCode', addDisplay: false, editDisplay: false, width: 140},
    {label: t("国际化词条"), prop: 'i18n', hide: true, span: 24, display: true},
  ],
})

const openItems = (row: DictType): void => {
  activeType.value = row
  // 弹窗内 crud 会随 destroy-on-close 重建，这里先清掉上一次的数据与查询条件，
  // 避免新字典类型打开瞬间展示上一个类型的内容。
  items.value = []
  Object.keys(itemSearch).forEach((key) => delete itemSearch[key])
  itemPage.currentPage = 1
  itemPage.total = 0
  itemVisible.value = true
}

const fetchItemRows = async (paged: {
  currentPage: number;
  pageSize: number
}, params: Record<string, unknown>, done?: () => void): Promise<void> => {
  if (!activeType.value) {
    done?.();
    return
  }
  if (paged) {
    itemPage.currentPage = paged.currentPage;
    itemPage.pageSize = paged.pageSize
  }
  try {
    const result = await listDictItems({
      page: itemPage.currentPage, pageSize: itemPage.pageSize,
      dictTypeId: activeType.value.id,
      keyword: queryValue(params, 'keyword', 'value', 'label'),
    })
    items.value = result.items
    itemPage.total = result.total
  } finally {
    done?.()
  }
}

const {onLoad: onItemLoad, onSearchChange: onItemSearchChange, onSearchReset: onItemSearchReset} =
    useCrudSearch(fetchItemRows, itemPage, itemSearch)

const onItemBeforeOpen = (callback: () => void): void => {
  const form = itemCrudRef.value?.tableForm
  if (form) form.i18n = {...((form.i18n as Record<string, string>) || {})}
  callback()
}

const onItemSave = async (form: Record<string, unknown>, done: () => void, loading?: () => void): Promise<void> => {
  try {
    await createDictItem({...form, dictTypeId: activeType.value?.id, i18n: form.i18n || {}})
    ElMessage.success(t("字典项已创建"))
    done()
    await onItemLoad(itemPage, itemSearch)
  } catch (error) {
    ElMessage.error((error as Error).message)
    loading?.()
  }
}

const onItemUpdate = async (
    form: Record<string, unknown> & { id: number },
    _index: number,
    done: () => void,
    loading?: () => void,
): Promise<void> => {
  try {
    const {id, ...payload} = form
    await updateDictItem(id, {...payload, dictTypeId: activeType.value?.id, i18n: payload.i18n || {}})
    ElMessage.success(t("字典项已更新"))
    done?.()
    await onItemLoad(itemPage, itemSearch)
  } catch (error) {
    ElMessage.error((error as Error).message)
    loading?.()
  }
}

const onItemDelete = async (row: DictItem, index: number, done: () => void): Promise<void> => {
  try {
    await ElMessageBox.confirm(`${t('确认删除字典项「')}${row.label}」？`, t("提示"), {type: 'warning'})
    await deleteDictItem(row.id)
    ElMessage.success(t("字典项已删除"))
    done?.()
    await onItemLoad(itemPage, itemSearch)
  } catch (error) {
    if ((error as Error).message !== 'cancel') ElMessage.error((error as Error).message)
  }
}

const dictName = (row: DictType): string => localizedMenu(row.name, row.i18n, locale.locale)
const dictItemLabel = (row: DictItem): string => localizedMenu(row.label, row.i18n, locale.locale)

onMounted(() => {
  void locale.loadLanguages()
})
</script>
