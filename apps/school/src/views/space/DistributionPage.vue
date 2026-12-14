<script setup lang="ts">
import { reactive, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElMessage } from 'element-plus'
import { fetchSpaceDistribution, fetchSpaceTree } from '@/api'
import { useCrudSearch } from '@/utils/crud'

const { t } = useI18n()

interface SpaceRow {
  id: number
  space_code: string
  space_name: string
  space_type: string
  capacity: number
  area: number
  teaching_stage: string
  is_seatable: number
  is_bookable: number
  status: number
  building_name: string
  floor_name: string
  floor_no: number
}

interface TreeNode {
  id: string
  label: string
  type: string
  rawId: number
  children?: TreeNode[]
}

const rows = ref<SpaceRow[]>([])
const tree = ref<TreeNode[]>([])
const loading = ref(false)
// 查询条件单一真源：v-model:search 绑 crud 内置搜索区（keyword/space_type/min_capacity/seatable 均为列 search:true）；
// 左树楼栋/楼层筛选为独立真源（树选中态不走搜索区），二者叠加后传后端。
const search = reactive<Record<string, unknown>>({})
const buildingId = ref<number | undefined>(undefined)
const floorId = ref<number | undefined>(undefined)

const treeProps = { children: 'children', label: 'label' }

const loadTree = async (): Promise<void> => {
  try {
    const data = await fetchSpaceTree()
    tree.value = (Array.isArray(data) ? data : (data.tree as TreeNode[]) || []) as TreeNode[]
  } catch {
    tree.value = []
  }
}

const load = async (): Promise<void> => {
  loading.value = true
  try {
    const params: Record<string, unknown> = {}
    const keyword = String(search.keyword || '').trim()
    if (keyword) params.keyword = keyword
    if (search.space_type) params.spaceType = search.space_type
    if (search.min_capacity) params.minCapacity = search.min_capacity
    if (buildingId.value) params.buildingId = buildingId.value
    if (floorId.value) params.floorId = floorId.value
    if (search.seatable) params.seatable = '1'
    const data = await fetchSpaceDistribution(params)
    rows.value = (Array.isArray(data) ? data : (data.items as SpaceRow[]) || []) as SpaceRow[]
  } catch (error) {
    ElMessage.error((error as Error).message)
  } finally {
    loading.value = false
  }
}

onMounted(loadTree)

// 首载/刷新/搜索统一走 crud 内置链路：@on-load 首载，内置搜索区触发 search-change/search-reset，done 由 useCrudSearch 内部必调。
const { onLoad, onSearchChange, onSearchReset } = useCrudSearch(load, undefined, search)

const onTreeClick = (node: TreeNode): void => {
  if (node.type === 'building') {
    buildingId.value = node.rawId
    floorId.value = undefined
  } else if (node.type === 'floor') {
    floorId.value = node.rawId
  } else {
    buildingId.value = undefined
    floorId.value = undefined
  }
  void onLoad(undefined)
}

/** 空间类型字典：搜索下拉与展示列共用 tvue 列内置 dicData。 */
const spaceTypeDic = [
  { value: 'CLASSROOM', label: t('教室') },
  { value: 'LAB', label: t('实验室') },
  { value: 'OFFICE', label: t('办公室') },
  { value: 'MEETING', label: t('会议室') },
  { value: 'GYM', label: t('场馆') },
]

/** 空间分布清单：tvue-crud 只读 + 可排座标签列。
 *  查询条件全部走 crud 内置搜索区（search:true）：
 *  - space_type 为真实表格列，搜索/展示共用 dicData；
 *  - keyword / min_capacity / seatable 为后端检索参数，hide:true 虚拟搜索列承接（不占表格列）。 */
const distributionOption = {
  addBtn: false,
  editBtn: false,
  delBtn: false,
  menu: false,
  searchMenuSpan: 6,
  column: [
    { label: t('关键字'), prop: 'keyword', hide: true, search: true, searchPlaceholder: t('名称 / 编码') },
    { label: t('最小容量'), prop: 'min_capacity', hide: true, search: true, type: 'number' },
    { label: t('仅可排座'), prop: 'seatable', hide: true, search: true, type: 'switch' },
    { label: t('空间编码'), prop: 'space_code', width: 130 },
    { label: t('空间名称'), prop: 'space_name', minWidth: 160, overHidden: true },
    { label: t('所属楼栋'), prop: 'building_name', width: 130 },
    { label: t('楼层'), prop: 'floor_name', width: 100 },
    { label: t('类型'), prop: 'space_type', width: 110, search: true, dicData: spaceTypeDic },
    { label: t('容量'), prop: 'capacity', width: 90, align: 'right' },
    { label: t('面积'), prop: 'area', width: 100, align: 'right' },
    { label: t('可排座'), prop: 'is_seatable', width: 90 },
  ],
}
</script>

<template>
  <section class="space-y-4">
    <div>
      <h2 class="text-lg font-medium text-nf-text">{{ t('教室分布') }}</h2>
      <p class="mt-1 text-xs text-nf-text-muted">
        {{ t('按楼栋、楼层、类型与容量检索校园空间，左侧树可快速定位') }}
      </p>
    </div>

    <div class="grid gap-4 lg:grid-cols-[260px_1fr]">
      <aside class="rounded-xl bg-nf-card p-3">
        <p class="mb-2 px-1 text-xs font-medium text-nf-text-muted">{{ t('空间结构') }}</p>
        <el-tree
          :data="tree"
          :props="treeProps"
          node-key="id"
          default-expand-all
          highlight-current
          class="text-sm"
          @node-click="onTreeClick"
        />
      </aside>

      <div class="space-y-3">
        <div class="rounded-xl bg-nf-card" v-loading="loading">
          <tvue-crud
            :option="distributionOption"
            :data="rows"
            v-model:search="search"
            @on-load="onLoad"
            @search-change="onSearchChange"
            @search-reset="onSearchReset"
          >
            <template #is_seatable="{ row }">
              <el-tag v-if="row.is_seatable" size="small" type="success" effect="plain">
                {{ t('是') }}
              </el-tag>
              <span v-else class="text-xs text-nf-text-muted">{{ t('否') }}</span>
            </template>
          </tvue-crud>
        </div>
      </div>
    </div>
  </section>
</template>
