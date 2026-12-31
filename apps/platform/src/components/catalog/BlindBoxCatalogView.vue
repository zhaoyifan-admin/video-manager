<script setup lang="ts">
import {computed, onMounted, reactive, ref, watch} from 'vue'
import {ElMessage, ElMessageBox} from 'element-plus'
import {can, crudPermission} from '@/utils/permission'
import {queryValue, useCrudSearch} from '@/utils/crud'
import {
  createCatalogSeries, deleteCatalogSeries, getCatalogSeries, setCatalogOwnership,
  setCatalogSeriesOwnership, setCatalogWishlist, updateCatalogSeries,
  type CatalogBrand, type CatalogSeries, type CatalogStyle, type CatalogSummary,
} from '@/api/catalog'
import CatalogStylesDialog from '@/components/catalog/CatalogStylesDialog.vue'
import CatalogImagePreview, {
  type CatalogPreviewImage,
} from '@/components/catalog/CatalogImagePreview.vue'

const props = defineProps<{brand: CatalogBrand}>()

const canManage = computed(() => can(`catalog:${props.brand}:manage`))
const managePermission = computed(() => crudPermission({
  addBtn: `catalog:${props.brand}:manage`,
  editBtn: `catalog:${props.brand}:manage`,
  delBtn: `catalog:${props.brand}:manage`,
}))

const viewMode = ref<'browse' | 'manage'>('browse')
const loading = ref(false)
const items = ref<CatalogSeries[]>([])
const total = ref(0)
const browsePage = ref(1)
const browsePageSize = ref(12)
const summary = ref<CatalogSummary | null>(null)

const keyword = ref('')
const debouncedKeyword = ref('')
const activeIp = ref('全部')
const onlySecret = ref(false)
const onlySale = ref(false)
const onlyArt = ref(false)
const ownedFilter = ref<'all' | 'owned' | 'unfinished' | 'complete'>('all')
const ownedIds = ref<Set<number>>(new Set())
const onlyWishlist = ref(false)
const wishlistIds = ref<Set<number>>(new Set())
const allExpanded = ref(false)
const manualToggle = ref<Record<number, boolean>>({})

const setOwnedFilter = (next: 'owned' | 'unfinished' | 'complete'): void => {
  ownedFilter.value = ownedFilter.value === next ? 'all' : next
  browsePage.value = 1
}

const setWishlistFilter = (): void => {
  onlyWishlist.value = !onlyWishlist.value
  browsePage.value = 1
}

// 数据管理（tvue-crud）独立分页与查询真源
const crudRef = ref<{tableForm?: Record<string, unknown>; rowEdit?: (row: CatalogSeries, index: number) => void}>()
const manageData = ref<CatalogSeries[]>([])
const manageSearch = reactive<Record<string, unknown>>({})
const managePage = reactive({currentPage: 1, pageSize: 20, total: 0})
const manageOption = computed<Record<string, unknown>>(() => ({
  card: true, border: false, stripe: true, searchSpan: 6, menuWidth: 220,
  addBtn: true, editBtn: true, delBtn: true, refreshBtn: true,
  column: [
    {label: '关键字', prop: 'keyword', hide: true, search: true, searchPlaceholder: '系列名 / IP / 款式'},
    {label: '仅隐藏款', prop: 'onlySecret', hide: true, search: true, type: 'switch'},
    {label: '仅官网在售', prop: 'onlySale', hide: true, search: true, type: 'switch'},
    {label: '仅官方图', prop: 'onlyArt', hide: true, search: true, type: 'switch'},
    {label: '编号', prop: 'seriesNo', type: 'number', width: 90},
    {label: '系列名称', prop: 'title', search: true, span: 12},
    {label: 'IP 分类', prop: 'ipCategory', search: true, span: 12},
    {label: '代次', prop: 'generation', search: true, span: 12},
    {label: '款数', prop: 'styleCount', addDisplay: false, editDisplay: false, width: 80},
    {label: '隐藏款数', prop: 'secretCount', addDisplay: false, editDisplay: false, width: 90},
    {label: '单盒参考价（元）', prop: 'referencePrice', type: 'number', width: 140},
    {label: '整端参考价（元）', prop: 'boxPrice', type: 'number', width: 140},
    {label: '官网在售', prop: 'isOnSale', type: 'switch', value: false},
    {label: '官方封面图', prop: 'hasOfficialArt', type: 'switch', value: false},
    {label: 'IP 占位图', prop: 'isIpPlaceholder', type: 'switch', value: false},
    {label: '封面 URL', prop: 'coverArt', hide: true, span: 24},
    {label: '封面来源', prop: 'coverOrigin', hide: true, span: 12},
    {label: '资料来源（逗号分隔）', prop: 'sources', type: 'textarea', hide: true, span: 12},
    {label: '发售日期', prop: 'releaseDate', type: 'date', hide: true, span: 12},
  ],
}))

const stylesDialog = reactive({open: false, seriesId: 0, seriesTitle: ''})
const preview = reactive({open: false, images: [] as CatalogPreviewImage[], startIndex: 0})

const openSeriesPreview = (series: CatalogSeries, style?: CatalogStyle): void => {
  const images: CatalogPreviewImage[] = [
    {url: series.coverArt || fallbackArt(series), caption: `${series.title} · 系列封面`},
  ]
  let startIndex = 0
  for (const item of series.styles) {
    if (!item.artUrl) continue
    images.push({
      url: item.artUrl,
      caption: `${series.title} · ${String(item.styleNo).padStart(2, '0')} ${item.styleName}`,
      secret: item.isSecret,
    })
    if (style && item.styleNo === style.styleNo) startIndex = images.length - 1
  }
  preview.images = images
  preview.startIndex = startIndex
  preview.open = true
}

const heroStyle = computed(() => props.brand === 'popmart'
  ? '--cat-accent:#ff5c8a; --cat-accent-2:#ffc36b; --cat-hero:linear-gradient(122deg,#2b0c2e 0%,#6d1648 44%,#c92562 100%)'
  : '--cat-accent:#6c8cff; --cat-accent-2:#55e3d2; --cat-hero:linear-gradient(122deg,#081733 0%,#173874 44%,#355ac8 100%)')

const heroTitle = computed(() => props.brand === 'popmart'
  ? '泡泡玛特 POP MART 盲盒全系列 · 款式图鉴'
  : 'TNTSPACE 盲盒全系列 · 款式图鉴')

const heroSub = computed(() => props.brand === 'popmart'
  ? '已上架发售系列与逐款明细 · 支持关键词检索、IP 分类与官方图筛选'
  : '已上架与已下架系列汇总 · 支持系列名 / IP / 款式名搜索与分类筛选')

const stats = computed(() => {
  const {seriesCount, styleCount, secretCount, officialArtSeries, onSaleSeries,
    styleArtCount, ipCount, ownedReferenceValue} = summary.value || {}
  const ownedAmountStat = {label: '已拥有款式金额', value: `¥${(ownedReferenceValue || 0).toFixed(2)}`}
  return props.brand === 'popmart'
    ? [
        ownedAmountStat,
        {label: '系列总数', value: seriesCount || 0},
        {label: '款式总数（含隐藏款）', value: styleCount || 0},
        {label: '隐藏款', value: secretCount || 0},
        {label: '已接入官方图系列', value: officialArtSeries || 0},
        {label: '官网抽盒在售', value: onSaleSeries || 0},
      ]
    : [
        ownedAmountStat,
        {label: '系列总数（含已下架）', value: seriesCount || 0},
        {label: '款式总数', value: styleCount || 0},
        {label: '隐藏 / 惊喜款', value: secretCount || 0},
        {label: 'IP / 产品线', value: ipCount || 0},
        {label: '已接入官方图系列', value: officialArtSeries || 0},
        {label: '已接入款式图', value: styleArtCount || 0},
      ]
})

const categories = computed(() => summary.value?.categories || [])
const visibleStyleCount = computed(() => items.value.reduce((sum, series) => sum + series.styleCount, 0))

const fallbackArt = (series: CatalogSeries): string => {
  const label = (series.ipCategory || 'CATALOG').split(' ')[0]
  const no = String(series.seriesNo).padStart(3, '0')
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 320"><rect width="320" height="320" fill="#e5e7eb"/><text x="160" y="152" text-anchor="middle" fill="#6b7280" font-size="24" font-weight="700" font-family="PingFang SC,sans-serif">${label}</text><text x="160" y="186" text-anchor="middle" fill="#9ca3af" font-size="14" font-family="PingFang SC,sans-serif">NO.${no} · 官方图待补</text></svg>`
  return `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`
}

const isExpanded = (series: CatalogSeries): boolean => manualToggle.value[series.id] ?? allExpanded.value

const toggleSeries = (series: CatalogSeries): void => {
  manualToggle.value = {...manualToggle.value, [series.id]: !isExpanded(series)}
}

const toggleAll = (): void => {
  allExpanded.value = !allExpanded.value
  manualToggle.value = {}
}

const handleSearch = (): void => {
  browsePage.value = 1
  debouncedKeyword.value = keyword.value.trim()
}

let timer: number | undefined
watch(keyword, (value) => {
  window.clearTimeout(timer)
  timer = window.setTimeout(() => {
    browsePage.value = 1
    debouncedKeyword.value = value.trim()
  }, 260)
})

const fetchBrowse = async (): Promise<void> => {
  loading.value = true
  try {
    const result = await getCatalogSeries({
      brand: props.brand,
      page: browsePage.value,
      pageSize: browsePageSize.value,
      keyword: debouncedKeyword.value,
      ip: activeIp.value,
      onlySecret: onlySecret.value,
      onlySale: onlySale.value,
      onlyArt: onlyArt.value,
      onlyOwned: ownedFilter.value === 'owned' ? true : undefined,
      onlyUnfinished: ownedFilter.value === 'unfinished' ? true : undefined,
      onlyComplete: ownedFilter.value === 'complete' ? true : undefined,
      onlyWishlist: onlyWishlist.value ? true : undefined,
    })
    items.value = result.items
    total.value = result.total
    summary.value = result.summary
    ownedIds.value = new Set(result.ownedStyleIds || [])
    wishlistIds.value = new Set(result.wishlistSeriesIds || [])
  } finally {
    loading.value = false
  }
}

const fetchManageRows = async (
    paged: {currentPage: number; pageSize: number},
    params: Record<string, unknown>,
    done?: () => void,
): Promise<void> => {
  if (paged) {
    managePage.currentPage = paged.currentPage
    managePage.pageSize = paged.pageSize
  }
  try {
    const result = await getCatalogSeries({
      brand: props.brand,
      page: managePage.currentPage,
      pageSize: managePage.pageSize,
      keyword: queryValue(params, 'keyword', 'title', 'ipCategory'),
      onlySecret: params?.onlySecret ? true : undefined,
      onlySale: params?.onlySale ? true : undefined,
      onlyArt: params?.onlyArt ? true : undefined,
    })
    manageData.value = result.items
    managePage.total = result.total
    summary.value = result.summary
  } finally {
    done?.()
  }
}

const {onLoad, onSearchChange, onSearchReset} = useCrudSearch(fetchManageRows, managePage, manageSearch)

const reloadAll = async (): Promise<void> => {
  await Promise.all([fetchBrowse(), onLoad(managePage, manageSearch)])
}

const onBeforeOpen = (callback: () => void): void => {
  const form = crudRef.value?.tableForm
  if (form && Array.isArray(form.sources)) form.sources = form.sources.join(', ')
  callback()
}

const normalizeForm = (form: Record<string, unknown>): Record<string, unknown> => {
  const {id: _id, styleCount: _sc, secretCount: _sec, styles: _styles, ...rest} = form
  const sources = typeof form.sources === 'string'
    ? form.sources.split(/[,，]/).map((item) => item.trim()).filter(Boolean)
    : form.sources
  return {...rest, brand: props.brand, sources}
}

const onSave = async (form: Record<string, unknown>, done: () => void, loading?: () => void): Promise<void> => {
  try {
    await createCatalogSeries(normalizeForm(form))
    ElMessage.success('系列已新增')
    done()
    await reloadAll()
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
    const {id} = form
    const payload = normalizeForm(form)
    await updateCatalogSeries(Number(id), payload)
    ElMessage.success('系列已更新')
    done?.()
    await reloadAll()
  } catch (error) {
    ElMessage.error((error as Error).message)
    loading?.()
  }
}

const onDelete = async (row: CatalogSeries, _index: number, done: () => void): Promise<void> => {
  try {
    await ElMessageBox.confirm(`确认删除系列「${row.title}」及其全部款式？`, '提示', {type: 'warning'})
  } catch {
    done()
    return
  }
  try {
    await deleteCatalogSeries(row.id)
    ElMessage.success('系列已删除')
    done?.()
    await reloadAll()
  } catch (error) {
    ElMessage.error((error as Error).message)
    done()
  }
}

const openStyles = (row: CatalogSeries): void => {
  stylesDialog.seriesId = row.id
  stylesDialog.seriesTitle = row.title
  stylesDialog.open = true
}

const editFromBrowse = (row: CatalogSeries): void => {
  const index = manageData.value.findIndex((item) => item.id === row.id)
  crudRef.value?.rowEdit?.(row, index >= 0 ? index : 0)
}

const deleteFromBrowse = (row: CatalogSeries): void => {
  void onDelete(row, 0, () => {})
}

const toggleStyleOwned = async (style: CatalogStyle): Promise<void> => {
  if (!style.id) return
  const owned = !ownedIds.value.has(style.id)
  const previous = ownedIds.value
  const optimistic = new Set(previous)
  if (owned) optimistic.add(style.id)
  else optimistic.delete(style.id)
  ownedIds.value = optimistic
  try {
    const result = await setCatalogOwnership(style.id, owned)
    ownedIds.value = new Set(result.ownedStyleIds)
    summary.value = result.summary
    await fetchBrowse()
  } catch (error) {
    ownedIds.value = previous
    ElMessage.error((error as Error).message)
  }
}

const toggleSeriesOwned = async (series: CatalogSeries): Promise<void> => {
  const owned = !series.isComplete
  try {
    const result = await setCatalogSeriesOwnership(series.id, owned)
    ownedIds.value = new Set(result.ownedStyleIds)
    summary.value = result.summary
    await fetchBrowse()
    ElMessage.success(owned ? `已标记「${series.title}」整套拥有` : `已取消「${series.title}」整套拥有`)
  } catch (error) {
    ElMessage.error((error as Error).message)
  }
}

const toggleWishlist = async (series: CatalogSeries): Promise<void> => {
  const wishlisted = !wishlistIds.value.has(series.id)
  const previous = wishlistIds.value
  const optimistic = new Set(previous)
  if (wishlisted) optimistic.add(series.id)
  else optimistic.delete(series.id)
  wishlistIds.value = optimistic
  try {
    const result = await setCatalogWishlist(series.id, wishlisted)
    wishlistIds.value = new Set(result.wishlistSeriesIds)
    summary.value = result.summary
    await fetchBrowse()
    ElMessage.success(wishlisted ? `已将「${series.title}」加入心愿单` : `已将「${series.title}」移出心愿单`)
  } catch (error) {
    wishlistIds.value = previous
    ElMessage.error((error as Error).message)
  }
}

watch(
  () => [props.brand, debouncedKeyword.value, activeIp.value,
    onlySecret.value, onlySale.value, onlyArt.value, ownedFilter.value, onlyWishlist.value,
    browsePage.value, browsePageSize.value],
  () => {
    manualToggle.value = {}
    void fetchBrowse()
  },
)

onMounted(() => {
  void fetchBrowse()
})
</script>

<template>
  <div class="console-page catalog-view" :style="heroStyle">
    <header class="catalog-hero">
      <h1>{{ heroTitle }}</h1>
      <p class="catalog-hero__sub">{{ heroSub }}</p>
      <div class="catalog-stats">
        <div v-for="stat in stats" :key="stat.label" class="catalog-stat">
          <b>{{ stat.value.toLocaleString() }}</b>
          <span>{{ stat.label }}</span>
        </div>
      </div>
      <div class="catalog-progress">
        <div class="catalog-progress__head">
          <span>个人收集进度</span>
          <b>{{ (summary?.progress ?? 0).toFixed(2) }}%</b>
        </div>
        <div class="catalog-progress__track">
          <div class="catalog-progress__fill" :style="{width: `${summary?.progress ?? 0}%`}" />
        </div>
        <div class="catalog-progress__foot">
          已拥有 {{ summary?.ownedStyleCount ?? 0 }} / {{ summary?.styleCount ?? 0 }} 款 ·
          涉及 {{ summary?.ownedSeriesCount ?? 0 }} 套 · 已集齐 {{ summary?.completeSeriesCount ?? 0 }} 套
        </div>
        <div class="catalog-progress__value">
          已拥有款式金额汇总 <b>¥{{ (summary?.ownedReferenceValue ?? 0).toFixed(2) }}</b>
          <span>（{{ summary?.ownedPricedCount ?? 0 }} 款按款式参考价 ·
            {{ summary?.ownedEstimatedCount ?? 0 }} 款按单盒参考价估算）</span>
        </div>
      </div>
    </header>

    <div class="catalog-mode">
      <el-radio-group v-model="viewMode" size="small">
        <el-radio-button value="browse">图鉴浏览</el-radio-button>
        <el-radio-button v-if="canManage" value="manage">数据管理</el-radio-button>
      </el-radio-group>
    </div>

    <div v-show="viewMode === 'browse'">
      <div class="catalog-toolbar">
        <div class="catalog-toolbar__row">
          <el-input
              v-model="keyword"
              clearable
              placeholder="搜索系列或款式，例如：LABUBU / 隐藏款 / DORA"
              class="catalog-search"
              @clear="handleSearch"
          />
          <el-button :type="onlySecret ? 'primary' : 'default'" @click="onlySecret = !onlySecret">
            仅看含隐藏款
          </el-button>
          <el-button v-if="brand === 'popmart'" :type="onlySale ? 'primary' : 'default'" @click="onlySale = !onlySale">
            仅看官网抽盒在售
          </el-button>
          <el-button :type="onlyArt ? 'primary' : 'default'" @click="onlyArt = !onlyArt">
            仅看有官方图
          </el-button>
          <el-button @click="toggleAll">{{ allExpanded ? '全部收起' : '全部展开' }}</el-button>
          <el-button :type="ownedFilter === 'owned' ? 'primary' : 'default'" @click="setOwnedFilter('owned')">
            仅看已拥有
          </el-button>
          <el-button :type="ownedFilter === 'unfinished' ? 'primary' : 'default'" @click="setOwnedFilter('unfinished')">
            仅看未集齐
          </el-button>
          <el-button :type="ownedFilter === 'complete' ? 'primary' : 'default'" @click="setOwnedFilter('complete')">
            仅看已集齐
          </el-button>
          <el-button
              class="catalog-wish-filter"
              :class="{'is-active': onlyWishlist}"
              @click="setWishlistFilter"
          >
            ★ 心愿单{{ summary?.wishlistCount ? ` (${summary.wishlistCount})` : '' }}
          </el-button>
        </div>
        <div class="catalog-chips">
          <button
              v-for="chip in ['全部', ...categories.map(({name}) => name)]"
              :key="chip"
              type="button"
              class="catalog-chip"
              :class="{'is-active': activeIp === chip}"
              @click="activeIp = chip; browsePage = 1"
          >
            {{ chip }}
          </button>
        </div>
      </div>

      <div class="catalog-meta">
        <span>当前显示 {{ total }} 套系列 / {{ visibleStyleCount }} 款</span>
        <span class="catalog-meta__hint">数据源自平台数据库 · 实时检索</span>
      </div>

      <div v-loading="loading" class="catalog-list">
        <section v-for="series in items" :key="series.id" class="catalog-series">
          <div
              class="catalog-series__head"
              :class="{
                'is-owned': series.ownedCount > 0,
                'is-complete': series.isComplete,
                'is-wishlisted': wishlistIds.has(series.id),
              }"
              @click="toggleSeries(series)"
          >
            <img
                class="catalog-series__cover"
                :src="series.coverArt || fallbackArt(series)"
                :alt="series.title"
                title="点击预览大图"
                loading="lazy"
                decoding="async"
                @click.stop="openSeriesPreview(series)"
                @error="($event.target as HTMLImageElement).src = fallbackArt(series)"
            >
            <span class="catalog-no">{{ String(series.seriesNo).padStart(3, '0') }}</span>
            <span class="catalog-series__title">{{ series.title }}</span>
            <span v-if="series.isOnSale" class="catalog-tag catalog-tag--sale">官网抽盒在售</span>
            <span class="catalog-tag catalog-tag--cat">{{ series.ipCategory }}</span>
            <span v-if="series.generation" class="catalog-tag catalog-tag--gen">{{ series.generation }}</span>
            <span class="catalog-tag catalog-tag--cnt">{{ series.styleCount }} 款</span>
            <span v-if="series.referencePrice > 0" class="catalog-tag catalog-tag--price">
              ¥{{ series.referencePrice.toFixed(2) }}/盒
            </span>
            <span v-if="series.boxPrice > 0" class="catalog-tag catalog-tag--price">
              ¥{{ series.boxPrice.toFixed(2) }}/端
            </span>
            <span
                class="catalog-tag catalog-tag--progress"
                :class="{'is-owned': series.ownedCount > 0 && !series.isComplete, 'is-complete': series.isComplete}"
            >
              {{ series.isComplete ? '已集齐' : `已拥有 ${series.ownedCount}/${series.styleCount}` }}
            </span>
            <span v-if="series.ownedAmount > 0" class="catalog-tag catalog-tag--owned-amount">
              已拥有 ¥{{ series.ownedAmount.toFixed(2) }}
            </span>
            <span class="catalog-series__bar" :title="`收集进度 ${series.progress}%`">
              <i :style="{width: `${series.progress}%`}" />
            </span>
            <span v-if="series.sources.length" class="catalog-tag catalog-tag--src">
              {{ series.sources.join(' / ') }}
            </span>
            <span v-if="series.coverOrigin" class="catalog-tag"
                  :class="series.hasOfficialArt ? 'catalog-tag--art' : 'catalog-tag--ph'">
              {{ series.coverOrigin }}
            </span>
            <div class="catalog-actions" @click.stop>
              <el-button
                  link
                  size="small"
                  class="catalog-wish-btn"
                  :class="{'is-active': wishlistIds.has(series.id)}"
                  @click="toggleWishlist(series)"
              >
                {{ wishlistIds.has(series.id) ? '★ 移出心愿' : '☆ 加入心愿' }}
              </el-button>
              <el-button link type="primary" size="small" @click="toggleSeriesOwned(series)">
                {{ series.isComplete ? '取消整套' : '整套拥有' }}
              </el-button>
              <template v-if="canManage">
                <el-button link type="primary" size="small" @click="editFromBrowse(series)">编辑</el-button>
                <el-button link type="primary" size="small" @click="openStyles(series)">款式</el-button>
                <el-button link type="danger" size="small" @click="deleteFromBrowse(series)">删除</el-button>
              </template>
            </div>
            <span class="catalog-arrow" :class="{'is-closed': !isExpanded(series)}">▼</span>
          </div>
          <div v-if="isExpanded(series)" class="catalog-series__body">
            <div class="catalog-styles">
              <div v-for="style in series.styles" :key="style.styleNo" class="catalog-style"
                   :class="{'is-secret': style.isSecret, 'is-owned': style.id != null && ownedIds.has(style.id)}">
                <img class="catalog-style__art" :src="style.artUrl"
                     :alt="style.styleName" title="点击预览大图" loading="lazy" decoding="async"
                     @click.stop="openSeriesPreview(series, style)"
                     @error="($event.target as HTMLImageElement).remove()">
                <span class="catalog-style__no">{{ String(style.styleNo).padStart(2, '0') }}</span>
                <div class="catalog-style__info">
                  <div class="catalog-style__name">
                    {{ style.styleName }}
                    <span v-if="style.isSecret" class="catalog-badge">
                      {{ brand === 'popmart' ? '隐藏款' : '隐藏/惊喜' }}
                    </span>
                  </div>
                  <div v-if="style.styleEn" class="catalog-style__sub">{{ style.styleEn }}</div>
                  <div v-if="style.weight" class="catalog-style__sub">含盒参考重量 {{ style.weight }}</div>
                  <div
                      v-if="style.referencePrice > 0 || series.referencePrice > 0"
                      class="catalog-style__sub catalog-style__price"
                  >
                    ¥{{ (style.referencePrice > 0 ? style.referencePrice : series.referencePrice).toFixed(2) }}
                    <span v-if="style.referencePrice > 0">· 款式参考价</span>
                  </div>
                </div>
                <button
                    v-if="style.id != null"
                    type="button"
                    class="catalog-style__own"
                    :class="{'is-checked': ownedIds.has(style.id)}"
                    :title="ownedIds.has(style.id) ? '取消已拥有' : '标记为已拥有'"
                    @click="toggleStyleOwned(style)"
                >
                  {{ ownedIds.has(style.id) ? '✓ 已拥有' : '＋ 拥有' }}
                </button>
              </div>
            </div>
            <div v-if="series.ownedAmount > 0" class="catalog-series__total">
              本系列已拥有 {{ series.ownedCount }} 款 · 金额汇总
              <b>¥{{ series.ownedAmount.toFixed(2) }}</b>
            </div>
          </div>
        </section>
        <div v-if="!loading && !items.length" class="catalog-empty">没有匹配的系列或款式</div>
      </div>

      <div class="catalog-pager">
        <el-pagination
            v-model:current-page="browsePage"
            v-model:page-size="browsePageSize"
            :total="total"
            :page-sizes="[12, 24, 48]"
            layout="total, sizes, prev, pager, next"
            background
        />
      </div>
    </div>

    <div v-show="viewMode === 'manage' && canManage">
      <tvue-crud
          ref="crudRef"
          :permission="managePermission"
          :option="manageOption"
          :data="manageData"
          :page="managePage"
          v-model:search="manageSearch"
          :before-open="onBeforeOpen"
          @on-load="onLoad"
          @refresh-change="onLoad"
          @search-change="onSearchChange"
          @search-reset="onSearchReset"
          @row-save="onSave"
          @row-update="onUpdate"
          @row-del="onDelete"
      >
        <template #menu="{ row, size }">
          <el-button link type="primary" :size="size" @click="openStyles(row as CatalogSeries)">
            款式维护
          </el-button>
        </template>
      </tvue-crud>
    </div>

    <footer class="catalog-footnote">
      <p v-if="brand === 'popmart'">
        <b>数据口径：</b>系列与逐款名称来自 PopHint 泡泡玛特盲盒图鉴库（2026-12-27 更新）；
        「官网抽盒在售」依据 2026-12-29 官网线上抽盒商品核对标注，实际状态以官方渠道为准。
        隐藏款依据名称中的「隐藏 / 隱藏 / Secret」标识识别；重量为含盒参考值。
      </p>
      <p v-else>
        <b>数据口径：</b>汇总自 TNTSPACE 官方产品图册、TOYSEZ 历史系列档案、模玩迷中文发售公告、
        Clear Box Toys 中文款式目录及 EveryToys 商品库（整理时点 2026-12-29）；
        一番赏、周边单品及非盲盒大娃未纳入本图鉴。
      </p>
    </footer>

    <CatalogStylesDialog
        v-model="stylesDialog.open"
        :series-id="stylesDialog.seriesId"
        :series-title="stylesDialog.seriesTitle"
        :brand="brand"
        @changed="reloadAll"
    />
    <CatalogImagePreview
        v-model="preview.open"
        :images="preview.images"
        :start-index="preview.startIndex"
    />
  </div>
</template>

<style scoped>
.catalog-view {
  padding: 0 20px 32px;
  --cat-accent: #6c8cff;
  --cat-accent-2: #55e3d2;
  --cat-hero: linear-gradient(122deg, #081733 0%, #173874 44%, #355ac8 100%);
}
.catalog-hero {
  position: relative; overflow: hidden;
  margin-top: 16px; border-radius: 20px; padding: 28px 32px; color: #fff;
  background: var(--cat-hero);
  box-shadow: 0 18px 48px color-mix(in srgb, var(--cat-accent) 26%, transparent);
}
/* 星图底纹 + 漂浮光晕，营造「奇想陈列馆」氛围 */
.catalog-hero::before {
  content: ''; position: absolute; inset: 0; pointer-events: none;
  background:
    radial-gradient(circle at 88% 18%, color-mix(in srgb, var(--cat-accent-2) 42%, transparent) 0%, transparent 34%),
    radial-gradient(circle at 12% 92%, color-mix(in srgb, var(--cat-accent) 48%, transparent) 0%, transparent 40%),
    radial-gradient(circle, rgba(255, 255, 255, .55) 1px, transparent 1.4px) 0 0 / 38px 38px;
  opacity: .72;
}
.catalog-hero::after {
  content: ''; position: absolute; right: -6%; top: -38%;
  width: 46%; height: 180%; pointer-events: none;
  transform: rotate(18deg);
  background: linear-gradient(90deg, transparent, rgba(255, 255, 255, .09), transparent);
}
.catalog-hero > * { position: relative; z-index: 1; }
.catalog-hero h1 {
  margin: 0 0 6px; font-size: 26px; font-weight: 800; letter-spacing: 1px;
  background: linear-gradient(96deg, #fff 0%, color-mix(in srgb, var(--cat-accent-2) 55%, #fff) 100%);
  -webkit-background-clip: text; background-clip: text; color: transparent;
}
.catalog-hero__sub { margin: 0; font-size: 13px; opacity: .88; letter-spacing: .3px; }
.catalog-stats { display: flex; gap: 12px; flex-wrap: wrap; margin-top: 20px; }
.catalog-stat {
  min-width: 108px; padding: 10px 16px; border-radius: 14px;
  background: rgba(255, 255, 255, .11);
  border: 1px solid rgba(255, 255, 255, .18);
  backdrop-filter: blur(8px);
  transition: transform .22s ease, background .22s ease;
}
.catalog-stat:hover {
  transform: translateY(-3px);
  background: rgba(255, 255, 255, .18);
}
.catalog-stat b {
  display: block; font-size: 22px; font-weight: 800; line-height: 1.2;
  color: color-mix(in srgb, var(--cat-accent-2) 42%, #fff);
}
.catalog-stat span { font-size: 11px; opacity: .86; }

.catalog-progress {
  margin-top: 16px; padding: 14px 18px; border-radius: 14px;
  background: rgba(255, 255, 255, .1);
  border: 1px solid rgba(255, 255, 255, .16);
  backdrop-filter: blur(10px);
}
.catalog-progress__head { display: flex; justify-content: space-between; align-items: baseline; font-size: 12px; }
.catalog-progress__head b {
  font-size: 19px; font-weight: 800;
  color: color-mix(in srgb, var(--cat-accent-2) 55%, #fff);
}
.catalog-progress__track {
  height: 7px; border-radius: 999px; background: rgba(255, 255, 255, .22);
  margin: 9px 0 7px; overflow: hidden;
}
.catalog-progress__fill {
  height: 100%; border-radius: 999px;
  background: linear-gradient(90deg, var(--cat-accent-2), #fff);
  box-shadow: 0 0 12px color-mix(in srgb, var(--cat-accent-2) 75%, transparent);
  transition: width .4s ease;
}
.catalog-progress__foot { font-size: 12px; opacity: .9; }
.catalog-progress__value { margin-top: 6px; font-size: 12px; opacity: .95; }
.catalog-progress__value b { font-size: 15px; margin: 0 2px; color: #ffe4a8; }
.catalog-progress__value span { opacity: .75; }

.catalog-mode { margin-top: 14px; }
.catalog-toolbar {
  position: sticky; top: 0; z-index: 10;
  padding: 14px 20px 12px; margin: 4px -20px 0;
  background: color-mix(in srgb, var(--nf-bg-page) 88%, transparent);
  backdrop-filter: blur(14px);
  border-bottom: 1px solid color-mix(in srgb, var(--cat-accent) 14%, transparent);
}
.catalog-toolbar::before { display: none; }
.catalog-toolbar__row { display: flex; gap: 8px; flex-wrap: wrap; align-items: center; }
.catalog-search { flex: 1 1 280px; max-width: 460px; }
.catalog-chips { display: flex; gap: 8px; flex-wrap: wrap; margin-top: 10px; }
.catalog-chip {
  border: 1px solid color-mix(in srgb, var(--cat-accent) 14%, transparent);
  cursor: pointer; border-radius: 999px;
  padding: 5px 13px; font-size: 12px;
  background: color-mix(in srgb, var(--nf-bg-card) 82%, var(--cat-accent) 4%);
  color: var(--nf-text-secondary);
  transition: transform .18s ease, border-color .18s ease, box-shadow .18s ease;
}
.catalog-chip:hover {
  transform: translateY(-1px); color: var(--cat-accent);
  border-color: color-mix(in srgb, var(--cat-accent) 40%, transparent);
}
.catalog-chip.is-active {
  background: linear-gradient(120deg,
    color-mix(in srgb, var(--cat-accent) 24%, transparent),
    color-mix(in srgb, var(--cat-accent-2) 14%, transparent));
  color: var(--cat-accent); font-weight: 650;
  border-color: color-mix(in srgb, var(--cat-accent) 45%, transparent);
  box-shadow: 0 2px 12px color-mix(in srgb, var(--cat-accent) 18%, transparent);
}

.catalog-meta {
  display: flex; justify-content: space-between; align-items: center;
  font-size: 12px; color: var(--nf-text-secondary); margin: 12px 0;
}
.catalog-meta__hint { opacity: .72; }

.catalog-list { display: flex; flex-direction: column; gap: 14px; }
.catalog-series {
  position: relative;
  background: var(--nf-bg-card); border-radius: 18px; overflow: hidden;
  border: 1px solid color-mix(in srgb, var(--cat-accent) 16%, transparent);
  box-shadow: 0 6px 24px rgba(0, 0, 0, .14);
  transition: border-color .24s ease, box-shadow .24s ease, transform .24s ease;
}
.catalog-series:hover {
  border-color: color-mix(in srgb, var(--cat-accent) 38%, transparent);
  box-shadow: 0 12px 32px color-mix(in srgb, var(--cat-accent) 14%, rgba(0, 0, 0, .2));
}
.catalog-series__head {
  position: relative; overflow: hidden;
  display: flex; align-items: center; gap: 10px; padding: 14px 18px;
  cursor: pointer; user-select: none;
  background: linear-gradient(110deg,
    color-mix(in srgb, var(--cat-accent) 10%, var(--nf-bg-card)) 0%,
    color-mix(in srgb, var(--cat-accent-2) 4%, var(--nf-bg-card)) 46%,
    var(--nf-bg-card) 100%);
  transition: background .24s ease;
}
/* 斜向星轨暗纹 + 角落光斑 */
.catalog-series__head::before {
  content: ''; position: absolute; inset: 0; pointer-events: none;
  background:
    radial-gradient(circle at 94% 8%, color-mix(in srgb, var(--cat-accent-2) 16%, transparent) 0%, transparent 32%),
    repeating-linear-gradient(135deg,
      transparent 0 13px,
      color-mix(in srgb, var(--cat-accent) 5%, transparent) 13px 14px);
  transition: opacity .24s ease;
}
.catalog-series__head > * { position: relative; z-index: 1; }
.catalog-series__head.is-owned {
  background: linear-gradient(110deg,
    color-mix(in srgb, var(--cat-accent) 18%, var(--nf-bg-card)) 0%,
    color-mix(in srgb, var(--cat-accent-2) 8%, var(--nf-bg-card)) 54%,
    var(--nf-bg-card) 100%);
}
.catalog-series__head.is-complete {
  background: linear-gradient(110deg,
    color-mix(in srgb, #10b981 18%, var(--nf-bg-card)) 0%,
    color-mix(in srgb, #34d399 6%, var(--nf-bg-card)) 54%,
    var(--nf-bg-card) 100%);
}
.catalog-series__head:hover {
  background:
    radial-gradient(circle at 92% 0%, color-mix(in srgb, var(--cat-accent-2) 26%, transparent) 0%, transparent 46%),
    linear-gradient(110deg,
      color-mix(in srgb, var(--cat-accent) 20%, var(--nf-bg-card)) 0%,
      color-mix(in srgb, var(--cat-accent) 8%, var(--nf-bg-card)) 100%);
}
.catalog-series__head.is-complete:hover {
  background: radial-gradient(circle at 92% 0%, color-mix(in srgb, #34d399 28%, transparent) 0%, transparent 46%),
              linear-gradient(110deg,
                color-mix(in srgb, #10b981 22%, var(--nf-bg-card)) 0%,
                color-mix(in srgb, #10b981 9%, var(--nf-bg-card)) 100%);
}
.catalog-series__head:hover::before { opacity: 1.6; }
.catalog-series__head:hover .catalog-series__title,
.catalog-series__head:hover .catalog-arrow { color: var(--cat-accent); }
.catalog-series__head:hover .catalog-series__title { font-weight: 700; }
.catalog-series__head:hover .catalog-arrow:not(.is-closed) { transform: translateX(3px); }
.catalog-series__head:hover .catalog-no {
  background: color-mix(in srgb, var(--cat-accent) 28%, transparent);
  box-shadow: 0 0 14px color-mix(in srgb, var(--cat-accent) 28%, transparent);
}
.catalog-series__head.is-complete:hover .catalog-series__title,
.catalog-series__head.is-complete:hover .catalog-arrow { color: #34d399; }
.catalog-series__head.is-complete:hover .catalog-no {
  color: #34d399; background: color-mix(in srgb, #10b981 24%, transparent);
}
/* 心愿单：暖金色星轨，与已拥有 / 已集齐三态并存 */
.catalog-series__head.is-wishlisted {
  background: linear-gradient(110deg,
    color-mix(in srgb, #f59e0b 18%, var(--nf-bg-card)) 0%,
    color-mix(in srgb, var(--cat-accent-2) 8%, var(--nf-bg-card)) 54%,
    var(--nf-bg-card) 100%);
}
.catalog-series__head.is-wishlisted:hover {
  background: radial-gradient(circle at 92% 0%, color-mix(in srgb, #fde047 28%, transparent) 0%, transparent 46%),
              linear-gradient(110deg,
                color-mix(in srgb, #f59e0b 22%, var(--nf-bg-card)) 0%,
                var(--nf-bg-card) 100%);
}
.catalog-series__head.is-wishlisted .catalog-no {
  color: #fbbf72;
  background: color-mix(in srgb, #f59e0b 20%, transparent);
  border-color: color-mix(in srgb, #fbbf72 36%, transparent);
}
.catalog-wish-filter.is-active {
  background: linear-gradient(120deg,
    color-mix(in srgb, #f59e0b 24%, transparent),
    color-mix(in srgb, var(--cat-accent-2) 14%, transparent));
  border-color: color-mix(in srgb, #fbbf72 45%, transparent);
  color: #fbbf72; font-weight: 650;
  box-shadow: 0 2px 12px color-mix(in srgb, #f59e0b 18%, transparent);
}
.catalog-wish-btn { color: var(--nf-text-secondary); }
.catalog-wish-btn.is-active {
  color: #fbbf72; font-weight: 700;
  text-shadow: 0 0 10px color-mix(in srgb, #fbbf72 40%, transparent);
}
.catalog-wish-btn:hover { color: #fbbf72; }
/* 拍立得式悬浮封面 */
.catalog-series__cover {
  width: 58px; height: 58px; flex: none; border-radius: 12px; object-fit: cover;
  background: var(--nf-bg-subtle); cursor: zoom-in;
  border: 2px solid rgba(255, 255, 255, .72);
  transform: rotate(-4deg);
  box-shadow: 0 6px 18px rgba(0, 0, 0, .32);
  transition: transform .26s cubic-bezier(.2, .9, .3, 1.3), box-shadow .26s ease;
}
.catalog-series__head:hover .catalog-series__cover {
  transform: translateY(-3px) rotate(2deg) scale(1.07);
  box-shadow: 0 10px 24px color-mix(in srgb, var(--cat-accent) 36%, rgba(0, 0, 0, .3)),
              0 0 0 2px color-mix(in srgb, var(--cat-accent-2) 45%, transparent);
}
.catalog-no {
  font-size: 12px; font-weight: 800; min-width: 36px; height: 25px;
  display: inline-flex; align-items: center; justify-content: center; border-radius: 8px;
  color: var(--cat-accent);
  background: color-mix(in srgb, var(--cat-accent) 14%, transparent);
  border: 1px solid color-mix(in srgb, var(--cat-accent) 24%, transparent);
  transition: background .22s ease, box-shadow .22s ease;
}
.catalog-series__title {
  font-size: 16px; font-weight: 650; flex: 1; min-width: 120px; letter-spacing: .2px;
  transition: color .22s ease;
}
.catalog-tag {
  font-size: 11px; padding: 3px 9px; border-radius: 999px; white-space: nowrap;
  background: var(--nf-bg-subtle); color: var(--nf-text-secondary);
  border: 1px solid color-mix(in srgb, var(--cat-accent) 12%, transparent);
}
.catalog-tag--sale {
  background: color-mix(in srgb, #10b981 16%, transparent);
  color: #34d399; font-weight: 650;
  border-color: color-mix(in srgb, #34d399 30%, transparent);
}
.catalog-tag--art {
  background: color-mix(in srgb, #3b82f6 16%, transparent);
  color: #7db4ff; border-color: color-mix(in srgb, #60a5fa 28%, transparent);
}
.catalog-tag--ph { opacity: .78; }
.catalog-tag--src {
  background: color-mix(in srgb, #8b5cf6 16%, transparent);
  color: #c4a6ff; border-color: color-mix(in srgb, #a78bfa 28%, transparent);
}
.catalog-tag--price {
  background: color-mix(in srgb, #f59e0b 16%, transparent);
  color: #fbbf72; font-weight: 650;
  border-color: color-mix(in srgb, #fbbf24 28%, transparent);
}
.catalog-tag--owned-amount {
  background: color-mix(in srgb, #10b981 16%, transparent);
  color: #6ee7b7; font-weight: 700;
  border-color: color-mix(in srgb, #34d399 34%, transparent);
}
.catalog-series__total {
  display: flex; justify-content: flex-end; align-items: center; gap: 6px;
  margin-top: 10px; padding: 8px 12px; border-radius: 10px;
  background: color-mix(in srgb, #10b981 12%, var(--nf-bg-subtle));
  color: var(--nf-text-secondary); font-size: 12px;
  border: 1px solid color-mix(in srgb, #34d399 24%, transparent);
}
.catalog-series__total b { color: #6ee7b7; font-size: 14px; font-weight: 800; }
.catalog-tag--progress {
  background: var(--nf-bg-subtle); color: var(--nf-text-secondary); font-weight: 500;
  transition: background .22s ease, color .22s ease;
}
.catalog-tag--progress.is-owned {
  background: color-mix(in srgb, var(--cat-accent) 17%, transparent);
  color: var(--cat-accent); font-weight: 650;
  border-color: color-mix(in srgb, var(--cat-accent) 30%, transparent);
}
.catalog-tag--progress.is-complete {
  background: color-mix(in srgb, #10b981 17%, transparent);
  color: #34d399; font-weight: 650;
  border-color: color-mix(in srgb, #34d399 30%, transparent);
}
.catalog-tag--progress.is-complete::before { content: '✓ '; }
.catalog-series__bar {
  width: 64px; height: 6px; flex: none; border-radius: 999px;
  background: color-mix(in srgb, var(--nf-text-secondary) 14%, transparent); overflow: hidden;
}
.catalog-series__bar i {
  display: block; height: 100%; border-radius: 999px;
  background: linear-gradient(90deg, var(--cat-accent), var(--cat-accent-2));
  box-shadow: 0 0 8px color-mix(in srgb, var(--cat-accent) 60%, transparent);
  transition: width .3s ease, background .22s ease;
}
.catalog-series__head.is-complete .catalog-series__bar i {
  background: linear-gradient(90deg, #10b981, #6ee7b7);
  box-shadow: 0 0 8px color-mix(in srgb, #34d399 60%, transparent);
}
.catalog-actions { display: flex; align-items: center; gap: 6px; flex: none; }
.catalog-arrow {
  font-size: 12px; color: var(--nf-text-secondary);
  transition: transform .2s ease, color .22s ease;
}
.catalog-arrow.is-closed { transform: rotate(-90deg); }

.catalog-series__body { padding: 0 16px 16px; }
.catalog-styles {
  display: grid; grid-template-columns: repeat(auto-fill, minmax(230px, 1fr));
  gap: 10px; padding-top: 12px;
}
/* 藏品票券：微倾光膜 + 细描边，hover 时出现虹彩折射 */
.catalog-style {
  position: relative; overflow: hidden;
  display: flex; align-items: flex-start; gap: 9px; border-radius: 14px;
  padding: 10px 11px 10px 14px;
  border: 1px solid color-mix(in srgb, var(--cat-accent) 14%, transparent);
  background: linear-gradient(125deg,
    color-mix(in srgb, var(--cat-accent) 7%, var(--nf-bg-card)) 0%,
    var(--nf-bg-subtle) 100%);
  transition: background .24s ease, box-shadow .24s ease, transform .24s ease, border-color .24s ease;
}
.catalog-style::before {
  content: ''; position: absolute; inset: 0; pointer-events: none;
  background:
    radial-gradient(circle at 100% 0%, color-mix(in srgb, var(--cat-accent-2) 14%, transparent) 0%, transparent 46%),
    repeating-linear-gradient(135deg,
      transparent 0 11px,
      color-mix(in srgb, var(--cat-accent) 5%, transparent) 11px 12px);
}
.catalog-style > * { position: relative; z-index: 1; }
.catalog-style:hover {
  transform: translateY(-3px) rotate(-.4deg);
  border-color: color-mix(in srgb, var(--cat-accent-2) 42%, transparent);
  box-shadow: 0 8px 22px color-mix(in srgb, var(--cat-accent) 20%, rgba(0, 0, 0, .22)),
              0 0 0 1px color-mix(in srgb, var(--cat-accent-2) 22%, transparent);
}
/* 隐藏款：流金极光，与常规藏品拉开层次 */
.catalog-style.is-secret {
  border-color: rgba(251, 191, 36, .38);
  background: radial-gradient(circle at 90% 10%, rgba(251, 191, 36, .34) 0%, transparent 48%),
              linear-gradient(125deg, #3b2a12 0%, #241c14 58%, #1c1a1e 100%);
  box-shadow: 0 4px 18px rgba(245, 158, 11, .16);
}
.catalog-style.is-secret::before {
  background:
    radial-gradient(circle, rgba(253, 224, 71, .55) 1px, transparent 1.5px) 0 0 / 26px 26px,
    repeating-linear-gradient(135deg,
      transparent 0 11px,
      rgba(251, 191, 36, .08) 11px 12px);
}
/* 已拥有：主色虹彩封膜 */
.catalog-style.is-owned {
  padding-left: 11px;
  border-color: color-mix(in srgb, var(--cat-accent) 42%, transparent);
  background:
    radial-gradient(circle at 94% 8%, color-mix(in srgb, var(--cat-accent-2) 32%, transparent) 0%, transparent 48%),
    linear-gradient(125deg,
      color-mix(in srgb, var(--cat-accent) 24%, var(--nf-bg-card)) 0%,
      color-mix(in srgb, var(--cat-accent) 10%, var(--nf-bg-subtle)) 62%,
      var(--nf-bg-subtle) 100%);
}
.catalog-style.is-owned::before {
  background: repeating-linear-gradient(135deg,
    transparent 0 11px,
    color-mix(in srgb, var(--cat-accent-2) 10%, transparent) 11px 12px);
}
/* 右下角收藏印记，作为「已拥有」的背景语义 */
.catalog-style.is-owned::after {
  content: '✓'; position: absolute; right: -4px; bottom: -12px;
  width: 48px; height: 48px; border-radius: 50%; pointer-events: none;
  display: flex; align-items: center; justify-content: center;
  font-size: 19px; font-weight: 700; transform: rotate(-14deg);
  color: color-mix(in srgb, var(--cat-accent-2) 50%, transparent);
  background: color-mix(in srgb, var(--cat-accent) 18%, transparent);
}
.catalog-style.is-secret.is-owned {
  border-color: rgba(253, 224, 71, .62);
  background: radial-gradient(circle at 90% 10%, rgba(253, 224, 71, .42) 0%, transparent 50%),
              linear-gradient(125deg, #4b3412 0%, #2f2314 60%, #221c17 100%);
}
.catalog-style.is-owned .catalog-style__name {
  color: color-mix(in srgb, var(--cat-accent-2) 42%, #fff); font-weight: 700;
}
.catalog-style__art {
  width: 46px; height: 46px; flex: none; border-radius: 10px; object-fit: cover; cursor: zoom-in;
  border: 1.5px solid rgba(255, 255, 255, .58);
  box-shadow: 0 4px 12px rgba(0, 0, 0, .28);
  transition: transform .24s ease, box-shadow .24s ease;
}
.catalog-style:hover .catalog-style__art {
  transform: scale(1.06) rotate(2deg);
  box-shadow: 0 6px 16px color-mix(in srgb, var(--cat-accent) 32%, rgba(0, 0, 0, .3));
}
.catalog-style__no {
  font-size: 11px; font-weight: 800; font-variant-numeric: tabular-nums;
  color: var(--nf-text-secondary); min-width: 25px; text-align: center;
  padding: 3px 5px; margin-top: 1px; border-radius: 7px;
  background: color-mix(in srgb, var(--nf-text-secondary) 10%, transparent);
  transition: background .22s ease, color .22s ease;
}
.catalog-style.is-owned .catalog-style__no {
  color: var(--cat-accent-2);
  background: color-mix(in srgb, var(--cat-accent) 28%, transparent);
}
.catalog-style__info { min-width: 0; flex: 1; }
.catalog-style__own {
  margin-left: auto; flex: none; align-self: center;
  border: 1px solid color-mix(in srgb, var(--cat-accent) 22%, transparent);
  cursor: pointer; border-radius: 999px;
  padding: 4px 10px; font-size: 11px; white-space: nowrap;
  background: color-mix(in srgb, var(--nf-bg-card) 78%, transparent);
  color: var(--nf-text-secondary);
  transition: background .2s ease, color .2s ease, box-shadow .2s ease, border-color .2s ease;
}
.catalog-style__own:hover {
  background: color-mix(in srgb, var(--cat-accent) 16%, var(--nf-bg-card));
  color: var(--cat-accent-2);
  border-color: color-mix(in srgb, var(--cat-accent-2) 50%, transparent);
}
.catalog-style__own.is-checked {
  border-color: transparent;
  background: linear-gradient(125deg, var(--cat-accent), var(--cat-accent-2));
  color: #0b1120; font-weight: 700;
  box-shadow: 0 3px 12px color-mix(in srgb, var(--cat-accent) 36%, transparent);
}
.catalog-style__own.is-checked:hover {
  filter: brightness(1.1);
  box-shadow: 0 4px 16px color-mix(in srgb, var(--cat-accent-2) 46%, transparent);
}
.catalog-style__name { font-size: 13px; font-weight: 600; line-height: 1.4; transition: color .2s ease; }
.catalog-style__sub { font-size: 11px; color: var(--nf-text-secondary); margin-top: 2px; }
.catalog-style__price { color: #fbbf72; font-weight: 650; }
.catalog-style__price span { font-weight: 400; opacity: .75; }
.catalog-badge {
  display: inline-block; font-size: 10px; color: #fde68a;
  background: rgba(245, 158, 11, .26); border: 1px solid rgba(251, 191, 36, .35);
  border-radius: 999px; padding: 1px 7px; margin-left: 4px; vertical-align: middle;
}
.catalog-empty { text-align: center; padding: 60px 0; color: var(--nf-text-secondary); }
.catalog-pager { display: flex; justify-content: flex-end; margin-top: 18px; }
.catalog-footnote {
  margin-top: 20px; padding: 14px 18px; border-radius: 14px;
  background: color-mix(in srgb, var(--nf-bg-card) 88%, var(--cat-accent) 4%);
  border: 1px solid color-mix(in srgb, var(--cat-accent) 14%, transparent);
  font-size: 12px; color: var(--nf-text-secondary);
}
.catalog-footnote p { margin: 0 0 6px; }
.catalog-footnote p:last-child { margin-bottom: 0; }
.catalog-footnote b { color: var(--nf-text-primary); }

/* 隐藏款卡片是深琥珀极光底，文字统一暖金色，保证深浅主题一致可读 */
.catalog-style.is-secret .catalog-style__name,
.catalog-style.is-secret.is-owned .catalog-style__name {
  color: #fde68a; font-weight: 700;
}
.catalog-style.is-secret.is-owned .catalog-style__name { color: #fef3c7; }
.catalog-style.is-secret .catalog-style__sub { color: #e6c584; }
.catalog-style.is-secret .catalog-style__no {
  color: #fcd34d; background: rgba(251, 191, 36, .18);
}
.catalog-style.is-secret .catalog-style__own:not(.is-checked) {
  background: rgba(251, 191, 36, .16); color: #fde68a;
  border-color: rgba(251, 191, 36, .36);
}
.catalog-style.is-secret .catalog-style__own:not(.is-checked):hover {
  background: rgba(251, 191, 36, .28); color: #fffbeb;
}
</style>
