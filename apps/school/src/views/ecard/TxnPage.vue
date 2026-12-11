<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElMessage } from 'element-plus'
import { fetchMerchantStatistics, fetchMyTransactions } from '@/api'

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

onMounted(load)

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
</script>

<template>
  <section class="space-y-4">
    <div class="flex flex-wrap items-end justify-between gap-3">
      <div>
        <h2 class="text-lg font-medium text-nf-text">{{ t('消费流水') }}</h2>
        <p class="mt-1 text-xs text-nf-text-muted">{{ t('本人一卡通交易明细与商户排行') }}</p>
      </div>
      <el-button :loading="loading" @click="load">{{ t('刷新') }}</el-button>
    </div>

    <div class="grid gap-4 lg:grid-cols-[1fr_320px]">
      <article class="rounded-xl bg-nf-card" v-loading="loading">
        <tvue-crud :option="txnOption" :data="rows">
          <template #amount="{ row }">
            <span :class="row.direction === 'IN' ? 'text-emerald-600' : 'text-[var(--nf-danger-text)]'">
              {{ row.direction === 'IN' ? '+' : '-' }}¥{{ row.amount ?? 0 }}
            </span>
          </template>
        </tvue-crud>
      </article>

      <article class="rounded-xl border border-nf-border bg-nf-card p-4">
        <h3 class="mb-3 text-sm font-medium text-nf-text">{{ t('商户排行') }}</h3>
        <el-empty v-if="!merchants.length" :description="t('暂无统计数据')" :image-size="60" />
        <ul v-else class="space-y-2">
          <li
            v-for="(merchant, index) in merchants.slice(0, 10)"
            :key="index"
            class="flex items-center justify-between rounded-lg bg-nf-bg-subtle px-3 py-2 text-sm"
          >
            <span class="truncate text-nf-text">{{ merchant.merchant_name || merchant.name }}</span>
            <span class="shrink-0 tabular-nums text-nf-text-muted">
              ¥{{ merchant.total_amount ?? merchant.amount ?? 0 }}
            </span>
          </li>
        </ul>
      </article>
    </div>
  </section>
</template>
