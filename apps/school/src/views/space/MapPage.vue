<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElMessage } from 'element-plus'
import { fetchFloorPlan, fetchSpaceTree } from '@/api'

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
const floorId = ref<number | null>(null)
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
    if (floorId.value) params.floorId = floorId.value
    const data = await fetchFloorPlan(params)
    plan.value = (data.plan as Record<string, unknown>) || data
    spaces.value = (Array.isArray(data) ? data : (data.spaces as PlanSpace[]) || []) as PlanSpace[]
  } catch (error) {
    ElMessage.error((error as Error).message)
  } finally {
    loading.value = false
  }
}

onMounted(async () => {
  await loadTree()
  await load()
})

const onFloorChange = (value: number | null): void => {
  floorId.value = value
  void load()
}
</script>

<template>
  <section class="space-y-4">
    <div class="flex flex-wrap items-end justify-between gap-3">
      <div>
        <h2 class="text-lg font-medium text-nf-text">{{ t('楼层平面图') }}</h2>
        <p class="mt-1 text-xs text-nf-text-muted">
          {{ t('按楼层查看空间分布、容量与平面图配置') }}
        </p>
      </div>
      <div class="flex items-center gap-2">
        <el-select
          :model-value="floorId"
          class="w-48"
          clearable
          :placeholder="t('选择楼层')"
          @change="onFloorChange"
        >
          <el-option
            v-for="floor in floors"
            :key="floor.id"
            :value="floor.rawId"
            :label="floor.label"
          />
        </el-select>
        <el-button :loading="loading" @click="load">{{ t('刷新') }}</el-button>
      </div>
    </div>

    <div class="grid gap-4 lg:grid-cols-2">
      <article class="rounded-xl border border-nf-border bg-nf-card p-4">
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

      <article class="rounded-xl border border-nf-border bg-nf-card p-4">
        <h3 class="mb-3 text-sm font-medium text-nf-text">{{ t('空间清单') }}</h3>
        <div
          v-if="plan && Object.keys(plan).length"
          class="mb-3 rounded-lg bg-nf-bg-subtle px-3 py-2 text-xs text-nf-text-muted"
        >
          <pre class="whitespace-pre-wrap break-all">{{ JSON.stringify(plan, null, 2) }}</pre>
        </div>
        <el-table :data="spaces" v-loading="loading" empty-text="该楼层暂无空间">
          <el-table-column prop="space_code" :label="t('编码')" width="120" />
          <el-table-column prop="space_name" :label="t('名称')" min-width="140" />
          <el-table-column prop="space_type" :label="t('类型')" width="110" />
          <el-table-column prop="capacity" :label="t('容量')" width="90" align="right" />
          <el-table-column prop="area" :label="t('面积')" width="100" align="right" />
        </el-table>
      </article>
    </div>
  </section>
</template>
