<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElMessage } from 'element-plus'
import { fetchSpaceDistribution, fetchSpaceTree } from '@/api'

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
const keyword = ref('')
const spaceType = ref('')
const minCapacity = ref<number | undefined>(undefined)
const buildingId = ref<number | undefined>(undefined)
const floorId = ref<number | undefined>(undefined)
const seatableOnly = ref(false)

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
    if (keyword.value) params.keyword = keyword.value
    if (spaceType.value) params.spaceType = spaceType.value
    if (minCapacity.value) params.minCapacity = minCapacity.value
    if (buildingId.value) params.buildingId = buildingId.value
    if (floorId.value) params.floorId = floorId.value
    if (seatableOnly.value) params.seatable = '1'
    const data = await fetchSpaceDistribution(params)
    rows.value = (Array.isArray(data) ? data : (data.items as SpaceRow[]) || []) as SpaceRow[]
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
  void load()
}

const reset = (): void => {
  keyword.value = ''
  spaceType.value = ''
  minCapacity.value = undefined
  buildingId.value = undefined
  floorId.value = undefined
  seatableOnly.value = false
  void load()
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
      <aside class="rounded-xl border border-nf-border bg-nf-card p-3">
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
        <div class="flex flex-wrap items-center gap-2 rounded-xl border border-nf-border bg-nf-card p-3">
          <el-input
            v-model="keyword"
            class="w-52"
            clearable
            :placeholder="t('名称 / 编码')"
            @keyup.enter="load"
            @clear="load"
          />
          <el-select v-model="spaceType" class="w-32" clearable :placeholder="t('空间类型')">
            <el-option value="CLASSROOM" :label="t('教室')" />
            <el-option value="LAB" :label="t('实验室')" />
            <el-option value="OFFICE" :label="t('办公室')" />
            <el-option value="MEETING" :label="t('会议室')" />
            <el-option value="GYM" :label="t('场馆')" />
          </el-select>
          <el-input-number
            v-model="minCapacity"
            :min="0"
            :controls="false"
            class="!w-28"
            :placeholder="t('最小容量')"
          />
          <el-checkbox v-model="seatableOnly">{{ t('仅可排座') }}</el-checkbox>
          <div class="ml-auto flex gap-2">
            <el-button @click="reset">{{ t('重置') }}</el-button>
            <el-button type="primary" :loading="loading" @click="load">{{ t('查询') }}</el-button>
          </div>
        </div>

        <div class="rounded-xl border border-nf-border bg-nf-card">
          <el-table :data="rows" v-loading="loading" empty-text="未找到符合条件的空间">
            <el-table-column prop="space_code" :label="t('空间编码')" width="130" />
            <el-table-column prop="space_name" :label="t('空间名称')" min-width="160" show-overflow-tooltip />
            <el-table-column prop="building_name" :label="t('所属楼栋')" width="130" />
            <el-table-column prop="floor_name" :label="t('楼层')" width="100" />
            <el-table-column prop="space_type" :label="t('类型')" width="110" />
            <el-table-column prop="capacity" :label="t('容量')" width="90" align="right" />
            <el-table-column prop="area" :label="t('面积')" width="100" align="right" />
            <el-table-column :label="t('可排座')" width="90">
              <template #default="{ row }">
                <el-tag v-if="row.is_seatable" size="small" type="success" effect="plain">
                  {{ t('是') }}
                </el-tag>
                <span v-else class="text-xs text-nf-text-muted">{{ t('否') }}</span>
              </template>
            </el-table-column>
          </el-table>
        </div>
      </div>
    </div>
  </section>
</template>
