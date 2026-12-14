<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElMessage } from 'element-plus'
import { fetchFloorPlan, fetchSpaceTree } from '@/api'
import { useCrudSearch } from '@/utils/crud'

const { t } = useI18n()

interface TreeNode {
  id: string
  label: string
  type: string
  rawId: number
  floorNo?: number
  children?: TreeNode[]
}

interface PlanSpace {
  id: number
  space_code: string
  space_name: string
  space_type: string
  capacity: number
  area: number
  floor_id: number
}

const tree = ref<TreeNode[]>([])
const spaces = ref<PlanSpace[]>([])
// 楼层查询条件单一真源：v-model:search 绑 crud 内置搜索区（floor_id 为 hide:true 虚拟搜索列，候选来自空间树）；
// 左树点击与搜索区共用同一真源，树点击写入 search 后触发 onLoad。
const search = reactive<Record<string, unknown>>({})
const loading = ref(false)
const plan = ref<Record<string, unknown> | null>(null)

const treeProps = { children: 'children', label: 'label' }

const floors = computed<TreeNode[]>(() => {
  const result: TreeNode[] = []
  tree.value.forEach((campus) => {
    campus.children?.forEach((building) => {
      building.children?.forEach((floor) => result.push(floor))
    })
  })
  return result
})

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
    if (search.floor_id) params.floorId = search.floor_id
    const data = await fetchFloorPlan(params)
    plan.value = (data.plan as Record<string, unknown>) || data
    spaces.value = (Array.isArray(data) ? data : (data.spaces as PlanSpace[]) || []) as PlanSpace[]
  } catch (error) {
    ElMessage.error((error as Error).message)
  } finally {
    loading.value = false
  }
}

onMounted(loadTree)

// 首载/楼层查询/刷新统一走 crud 内置链路：@on-load 首载，楼层搜索区/树点击触发重拉，
// 内置 refreshBtn 触发 @refresh-change 重拉；done 由 useCrudSearch 内部必调。
const { onLoad, onSearchChange, onSearchReset } = useCrudSearch(load, undefined, search)

/** 楼层切换：树点击与搜索区共用 search.floor_id 真源。 */
const onFloorChange = (value: number | null): void => {
  search.floor_id = value ?? undefined
  void onLoad(undefined)
}

/** 楼层字典：搜索下拉候选来自空间树的楼层节点。 */
const floorDic = computed(() =>
  floors.value.map((floor) => ({ value: floor.rawId, label: floor.label })),
)

/** 楼层空间清单：tvue-crud 纯只读。楼层候选来自空间树（异步加载），option 用 computed 保持响应式。 */
const spaceOption = computed(() => ({
  addBtn: false,
  editBtn: false,
  delBtn: false,
  menu: false,
  searchMenuSpan: 6,
  column: [
    { label: t('楼层'), prop: 'floor_id', hide: true, search: true, type: 'select', dicData: floorDic.value, clearable: true },
    { label: t('编码'), prop: 'space_code', width: 120 },
    { label: t('名称'), prop: 'space_name', minWidth: 140 },
    { label: t('类型'), prop: 'space_type', width: 110 },
    { label: t('容量'), prop: 'capacity', width: 90, align: 'right' },
    { label: t('面积'), prop: 'area', width: 100, align: 'right' },
  ],
}))
</script>

<template>
  <section class="space-y-4">
    <div>
      <h2 class="text-lg font-medium text-nf-text">{{ t('楼层平面图') }}</h2>
      <p class="mt-1 text-xs text-nf-text-muted">
        {{ t('按楼层查看空间分布、容量与平面图配置') }}
      </p>
    </div>

    <div class="grid gap-4 lg:grid-cols-2">
      <article class="rounded-xl bg-nf-card p-4">
        <h3 class="mb-3 text-sm font-medium text-nf-text">{{ t('楼层结构') }}</h3>
        <el-tree
          :data="tree"
          :props="treeProps"
          node-key="id"
          default-expand-all
          class="text-sm"
          @node-click="(node: TreeNode) => onFloorChange(node.type === 'floor' ? node.rawId : null)"
        />
      </article>

      <article class="rounded-xl bg-nf-card p-4" v-loading="loading">
        <h3 class="mb-3 text-sm font-medium text-nf-text">{{ t('空间清单') }}</h3>
        <div
          v-if="plan && Object.keys(plan).length"
          class="mb-3 rounded-lg bg-nf-bg-subtle px-3 py-2 text-xs text-nf-text-muted"
        >
          <pre class="whitespace-pre-wrap break-all">{{ JSON.stringify(plan, null, 2) }}</pre>
        </div>
        <tvue-crud
          :option="spaceOption"
          :data="spaces"
          v-model:search="search"
          @on-load="onLoad"
          @search-change="onSearchChange"
          @search-reset="onSearchReset"
          @refresh-change="onLoad"
        />
      </article>
    </div>
  </section>
</template>
