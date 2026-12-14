<script setup lang="ts">
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElMessage } from 'element-plus'
import { fetchMerchantStatistics, fetchMyTransactions } from '@/api'
import { useCrudSearch } from '@/utils/crud'

const { t } = useI18n()

interface TxnRow {
  id: number
  txn_time: string
  amount: number
  txn_type: string
  merchant_name: string
  balance: number
  direction: string
}

const rows = ref<TxnRow[]>([])
const merchants = ref<Array<Record<string, unknown>>>([])
const loading = ref(false)

const load = async (): Promise<void> => {
  loading.value = true
  try {
    const data = await fetchMyTransactions({})
    rows.value = (Array.isArray(data) ? data : []) as unknown as TxnRow[]
  } catch (error) {
    ElMessage.error((error as Error).message)
  } finally {
    loading.value = false
  }
  try {
    const stats = await fetchMerchantStatistics()
    merchants.value = ((stats.items as Array<Record<string, unknown>>) || (stats as unknown as Array<Record<string, unknown>>) || [])
  } catch {
    merchants.value = []
  }
}

// 首载/刷新统一走 crud 内置链路：@on-load 首载（流水+商户排行一次拉取），内置 refreshBtn 触发 @refresh-change 重拉。
const { onLoad, onSearchChange, onSearchReset } = useCrudSearch(load, undefined)

/** 商户排行字段兜底映射（接口字段 merchant_name/name 与 total_amount/amount 存在别名）。 */
const merchantRows = computed(() =>
  merchants.value.map((merchant) => {
    const row = merchant as Record<string, unknown>
    return {
      ...row,
      merchant_name: String(row.merchant_name || row.name || ''),
      total_amount: Number(row.total_amount ?? row.amount ?? 0),
    }
  }),
)

/** 消费流水：tvue-crud 只读 + 金额收支柱状着色。 */
const txnOption = {
  addBtn: false,
  editBtn: false,
  delBtn: false,
  menu: false,
  column: [
    { label: t('交易时间'), prop: 'txn_time', width: 170 },
    { label: t('商户'), prop: 'merchant_name', minWidth: 150 },
    { label: t('类型'), prop: 'txn_type', width: 110 },
    { label: t('金额'), prop: 'amount', width: 110, align: 'right' },
    { label: t('交易后余额'), prop: 'balance', width: 130, align: 'right' },
  ],
}

/** 商户排行：tvue 数据表格铁律，禁手写 ul 榜单 → tvue-crud 只读（窄面板紧凑配置，数据由流水 on-load 一并拉取，不绑 @on-load 防双首载）。 */
const merchantOption = {
  card: false,
  addBtn: false,
  editBtn: false,
  delBtn: false,
  menu: false,
  searchShow: false,
  refreshBtn: false,
  columnBtn: false,
  gridBtn: false,
  queryViewBtn: false,
  dataToolsBtn: false,
  index: true,
  column: [
    { label: t('商户'), prop: 'merchant_name', minWidth: 110, overHidden: true },
    { label: t('消费额'), prop: 'total_amount', width: 90, align: 'right' },
  ],
}
</script>

<template>
  <section class="space-y-4">
    <div>
      <h2 class="text-lg font-medium text-nf-text">{{ t('消费流水') }}</h2>
      <p class="mt-1 text-xs text-nf-text-muted">{{ t('本人一卡通交易明细与商户排行') }}</p>
    </div>

    <div class="grid gap-4 lg:grid-cols-[1fr_320px]">
      <article class="rounded-xl bg-nf-card" v-loading="loading">
        <tvue-crud
          :option="txnOption"
          :data="rows"
          @on-load="onLoad"
          @search-change="onSearchChange"
          @search-reset="onSearchReset"
          @refresh-change="onLoad"
        >
          <template #amount="{ row }">
            <span :class="row.direction === 'IN' ? 'text-emerald-600' : 'text-[var(--nf-danger-text)]'">
              {{ row.direction === 'IN' ? '+' : '-' }}¥{{ row.amount ?? 0 }}
            </span>
          </template>
        </tvue-crud>
      </article>

      <article class="rounded-xl bg-nf-card p-4">
        <h3 class="mb-3 text-sm font-medium text-nf-text">{{ t('商户排行') }}</h3>
        <!-- 数据由流水 on-load 一并拉取；此处 crud 不绑 @on-load，避免双首载 -->
        <tvue-crud :option="merchantOption" :data="merchantRows.slice(0, 10)" />
      </article>
    </div>
  </section>
</template>
