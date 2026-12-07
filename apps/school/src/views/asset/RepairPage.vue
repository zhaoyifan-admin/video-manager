<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElMessage } from 'element-plus'
import SchoolResourcePage from '@/components/SchoolResourcePage.vue'
import {
  confirmRepair,
  dispatchRepair,
  fetchRepairOverview,
  fetchRepairWorkers,
  finishRepair,
  listResource,
  type RepairWorker,
} from '@/api'

const { t } = useI18n()

/** 工单状态流转：PENDING 待受理 → ACCEPTED 已受理 → FINISHED 已完工 → CONFIRMED 已验收。 */
const STATUS_LABELS: Record<string, string> = {
  PENDING: '待受理',
  ACCEPTED: '已受理',
  PROCESSING: '处理中',
  FINISHED: '已完工',
  CONFIRMED: '已验收',
  CANCELED: '已取消',
}

const URGENCY_LABELS: Record<string, string> = {
  LOW: '一般',
  NORMAL: '正常',
  URGENT: '紧急',
  CRITICAL: '特急',
}

/** 工单行：仅取工作台所需的字段。 */
interface RepairOrderRow {
  id: number
  order_no?: string
  title?: string
  urgency?: string
  status?: string
  worker_id?: number
  duration_minutes?: number
  cost?: number
  material_cost?: number
  rating_score?: number
}

const overview = ref<Record<string, unknown> | null>(null)
const orders = ref<RepairOrderRow[]>([])
const workers = ref<RepairWorker[]>([])

const dialogVisible = ref(false)
const current = ref<RepairOrderRow | null>(null)
const action = ref<'dispatch' | 'finish' | 'confirm'>('dispatch')

/** 派单对象（worker_id 指向平台账号 users.id）。 */
const workerId = ref<number | null>(null)
/** 完工登记。 */
const durationMinutes = ref<number | undefined>(undefined)
const cost = ref<number | undefined>(undefined)
const materialCost = ref<number | undefined>(undefined)
/** 验收评价。 */
const ratingScore = ref<number | undefined>(undefined)
const ratingComment = ref('')
/** 处理说明，对应后端 content 字段。 */
const content = ref('')

const submitting = ref(false)

/** 待流转工单：按状态顺序展示已完成的一律进入归档区。 */
const pendingOrders = computed(() =>
  orders.value.filter((row) => ['PENDING', 'ACCEPTED', 'FINISHED'].includes(String(row.status))))
const archivedOrders = computed(() =>
  orders.value.filter((row) => !['PENDING', 'ACCEPTED', 'FINISHED'].includes(String(row.status))))

const loadOverview = async (): Promise<void> => {
  try {
    overview.value = await fetchRepairOverview()
  } catch {
    overview.value = null
  }
}

const loadWorkers = async (): Promise<void> => {
  try {
    workers.value = await fetchRepairWorkers()
  } catch {
    workers.value = []
  }
}

const loadOrders = async (): Promise<void> => {
  try {
    const page = await listResource<RepairOrderRow>('/proc/repairs', { pageSize: 100 })
    orders.value = page.records || []
  } catch {
    orders.value = []
  }
}

/** 报修总览统计卡片（接口返回 byStatus / byUrgency / avgMinutes / avgRating）。 */
interface RepairOverview {
  byStatus?: Array<{ status: string; cnt: number }>
  byUrgency?: Array<{ urgency: string; cnt: number }>
  avgMinutes?: number
  avgRating?: number
}

const overviewCards = computed<Array<{ label: string; value: string }>>(() => {
  if (!overview.value) return []
  const data = overview.value as RepairOverview
  const countOf = (list: Array<{ cnt: number }> | undefined): number =>
    (list || []).reduce((sum, item) => sum + Number(item.cnt || 0), 0)
  return [
    { label: '工单总数', value: String(countOf(data.byStatus)) },
    { label: '紧急工单', value: String(countOf(data.byUrgency)) },
    { label: '平均处理时长', value: `${data.avgMinutes ?? 0} 分钟` },
    { label: '平均评分', value: String(data.avgRating ?? 0) },
  ]
})

onMounted(() => {
  void loadOverview()
  void loadWorkers()
  void loadOrders()
})

const openAction = (row: RepairOrderRow, next: 'dispatch' | 'finish' | 'confirm'): void => {
  current.value = row
  action.value = next
  workerId.value = row.worker_id ? Number(row.worker_id) : null
  durationMinutes.value = row.duration_minutes ? Number(row.duration_minutes) : undefined
  cost.value = row.cost ? Number(row.cost) : undefined
  materialCost.value = row.material_cost ? Number(row.material_cost) : undefined
  ratingScore.value = row.rating_score ? Number(row.rating_score) : undefined
  ratingComment.value = ''
  content.value = ''
  dialogVisible.value = true
}

const submit = async (reload: () => void): Promise<void> => {
  if (!current.value) return
  const id = Number(current.value.id)
  submitting.value = true
  try {
    if (action.value === 'dispatch') {
      if (!workerId.value) {
        ElMessage.warning(t('请选择维修工'))
        return
      }
      await dispatchRepair(id, { worker_id: workerId.value, content: content.value })
    }
    if (action.value === 'finish') {
      await finishRepair(id, {
        duration_minutes: durationMinutes.value,
        cost: cost.value,
        material_cost: materialCost.value,
        content: content.value,
      })
    }
    if (action.value === 'confirm') {
      await confirmRepair(id, {
        rating_score: ratingScore.value,
        rating_comment: ratingComment.value,
      })
    }
    ElMessage.success(t('操作成功'))
    dialogVisible.value = false
    await Promise.all([loadOverview(), loadOrders()])
    reload()
  } catch (error) {
    ElMessage.error((error as Error).message)
  } finally {
    submitting.value = false
  }
}

const actionTitle = computed(() => ({
  dispatch: t('派单'), finish: t('完工'), confirm: t('验收'),
}[action.value]))

/** 按工单当前状态给出可执行的下一步动作。 */
const nextActionOf = (status: string): 'dispatch' | 'finish' | 'confirm' | null => {
  if (status === 'PENDING' || status === 'ACCEPTED' || status === 'PROCESSING') return 'dispatch'
  if (status === 'FINISHED') return 'confirm'
  return null
}

const actionLabel = (status: string): string => {
  const next = nextActionOf(status)
  if (next === 'dispatch') return t('派单')
  if (next === 'confirm') return t('验收')
  return t('处理')
}
</script>

<template>
  <SchoolResourcePage resource="proc_repair_order">
    <template #extra>
      <div class="space-y-4">
        <div v-if="overviewCards.length" class="grid grid-cols-2 gap-3 lg:grid-cols-4">
          <div
            v-for="card in overviewCards"
            :key="card.label"
            class="rounded-xl border border-nf-border bg-nf-card px-4 py-3"
          >
            <p class="text-xs text-nf-text-muted">{{ card.label }}</p>
            <p class="mt-1.5 text-xl font-medium tabular-nums text-nf-text">{{ card.value }}</p>
          </div>
        </div>

        <!-- 工单流转工作台：按状态给出可执行动作 -->
        <article class="rounded-xl border border-nf-border bg-nf-card p-4">
          <h3 class="mb-3 text-sm font-medium text-nf-text">{{ t('待流转工单') }}</h3>
          <el-table :data="pendingOrders" size="small" empty-text="暂无待流转工单">
            <el-table-column prop="order_no" :label="t('工单号')" width="170" />
            <el-table-column prop="title" :label="t('故障标题')" min-width="180" show-overflow-tooltip />
            <el-table-column :label="t('紧急度')" width="90">
              <template #default="{ row }">
                {{ URGENCY_LABELS[String(row.urgency)] || row.urgency || '-' }}
              </template>
            </el-table-column>
            <el-table-column :label="t('状态')" width="90">
              <template #default="{ row }">
                {{ STATUS_LABELS[String(row.status)] || row.status || '-' }}
              </template>
            </el-table-column>
            <el-table-column :label="t('操作')" width="150">
              <template #default="{ row }">
                <el-button
                  v-if="nextActionOf(String(row.status))"
                  size="small"
                  type="primary"
                  @click="openAction(row, nextActionOf(String(row.status))!)"
                >
                  {{ actionLabel(String(row.status)) }}
                </el-button>
                <el-button
                  v-if="String(row.status) === 'ACCEPTED' || String(row.status) === 'PROCESSING'"
                  size="small"
                  @click="openAction(row, 'finish')"
                >
                  {{ t('完工') }}
                </el-button>
              </template>
            </el-table-column>
          </el-table>

          <template v-if="archivedOrders.length">
            <h3 class="mb-2 mt-4 text-sm font-medium text-nf-text">{{ t('已归档工单') }}</h3>
            <el-table :data="archivedOrders" size="small" max-height="220">
              <el-table-column prop="order_no" :label="t('工单号')" width="170" />
              <el-table-column prop="title" :label="t('故障标题')" min-width="180" show-overflow-tooltip />
              <el-table-column :label="t('状态')" width="90">
                <template #default="{ row }">
                  {{ STATUS_LABELS[String(row.status)] || row.status || '-' }}
                </template>
              </el-table-column>
            </el-table>
          </template>
        </article>
      </div>
    </template>
  </SchoolResourcePage>

  <el-dialog v-model="dialogVisible" :title="actionTitle" width="min(92vw, 460px)">
    <el-form label-position="top">
      <template v-if="action === 'dispatch'">
        <el-form-item :label="t('维修工')" required>
          <el-select v-model="workerId" filterable :placeholder="t('请选择维修工')" class="!w-full">
            <el-option
              v-for="worker in workers"
              :key="worker.id"
              :label="`${worker.displayName}（${worker.roleName}）`"
              :value="worker.id"
            />
          </el-select>
        </el-form-item>
        <el-form-item :label="t('派单说明')">
          <el-input v-model="content" type="textarea" :rows="3" />
        </el-form-item>
      </template>

      <template v-else-if="action === 'finish'">
        <el-form-item :label="t('耗时（分钟）')">
          <el-input-number v-model="durationMinutes" :min="0" class="!w-full" />
        </el-form-item>
        <el-form-item :label="t('维修费用（元）')">
          <el-input-number v-model="cost" :min="0" :precision="2" class="!w-full" />
        </el-form-item>
        <el-form-item :label="t('材料费用（元）')">
          <el-input-number v-model="materialCost" :min="0" :precision="2" class="!w-full" />
        </el-form-item>
        <el-form-item :label="t('完工说明')">
          <el-input v-model="content" type="textarea" :rows="3" />
        </el-form-item>
      </template>

      <template v-else>
        <el-form-item :label="t('评价分数')">
          <el-rate v-model="ratingScore" :max="5" />
        </el-form-item>
        <el-form-item :label="t('评价内容')">
          <el-input v-model="ratingComment" type="textarea" :rows="4" />
        </el-form-item>
      </template>
    </el-form>
    <template #footer>
      <el-button @click="dialogVisible = false">{{ t('取消') }}</el-button>
      <el-button type="primary" :loading="submitting" @click="submit(() => {})">
        {{ t('确认') }}
      </el-button>
    </template>
  </el-dialog>
</template>
