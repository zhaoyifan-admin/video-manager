<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElMessage } from 'element-plus'
import SchoolResourcePage from '@/components/SchoolResourcePage.vue'
import { fetchMyEcardAccount, fetchMySubsidies, topupEcard } from '@/api'

const { t } = useI18n()

const account = ref<Record<string, unknown> | null>(null)
const subsidies = ref<Array<Record<string, unknown>>>([])
const topupVisible = ref(false)
const amount = ref(100)
const giftAmount = ref(0)
const payMethod = ref('CASH')
const submitting = ref(false)

/** 充值方式：取值与后端 ecard_topup.pay_method 枚举一致。 */
const PAY_METHODS = [
  { value: 'CASH', label: '现金' },
  { value: 'WECHAT', label: '微信' },
  { value: 'ALIPAY', label: '支付宝' },
  { value: 'BANK', label: '网银' },
  { value: 'TRANSFER', label: '财务转账' },
]

const load = async (): Promise<void> => {
  try {
    // 后端返回数组：学生可能持有多张卡，此处取首张作为「我的一卡通」
    const list = await fetchMyEcardAccount()
    account.value = (list && list[0]) || null
  } catch {
    account.value = null
  }
  try {
    const list = await fetchMySubsidies()
    subsidies.value = list || []
  } catch {
    subsidies.value = []
  }
}

onMounted(load)

/** 我的补贴：tvue-crud 纯只读。 */
const subsidyOption = {
  addBtn: false,
  editBtn: false,
  delBtn: false,
  searchShow: false,
  refreshBtn: false,
  menu: false,
  column: [
    { label: t('补贴类型'), prop: 'subsidy_type', width: 120 },
    { label: t('金额'), prop: 'amount', width: 110, align: 'right' },
    { label: t('发放日期'), prop: 'grant_date', width: 130 },
  ],
}

const submit = async (): Promise<void> => {
  if (!amount.value || amount.value <= 0) {
    ElMessage.warning(t('请输入充值金额'))
    return
  }
  const cardNo = String(account.value?.card_no || '')
  if (!cardNo) {
    ElMessage.warning(t('暂未绑定一卡通，无法充值'))
    return
  }
  submitting.value = true
  try {
    await topupEcard({
      card_no: cardNo,
      amount: amount.value,
      gift_amount: giftAmount.value || 0,
      pay_method: payMethod.value,
    })
    ElMessage.success(t('充值成功'))
    topupVisible.value = false
    await load()
  } catch (error) {
    ElMessage.error((error as Error).message)
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <SchoolResourcePage resource="ecard_account">
    <template #actions="{ reload }">
      <el-button @click="topupVisible = true">{{ t('充值') }}</el-button>
    </template>

    <template #extra>
      <div class="grid gap-4 lg:grid-cols-2">
        <article class="rounded-xl bg-nf-card p-4">
          <h3 class="mb-3 text-sm font-medium text-nf-text">{{ t('我的一卡通') }}</h3>
          <div v-if="account" class="space-y-2 text-sm">
            <div class="flex justify-between">
              <span class="text-nf-text-muted">{{ t('卡号') }}</span>
              <span class="text-nf-text">{{ account.card_no }}</span>
            </div>
            <div class="flex justify-between">
              <span class="text-nf-text-muted">{{ t('账户余额') }}</span>
              <span class="text-lg font-medium tabular-nums text-nf-text">¥{{ account.balance ?? 0 }}</span>
            </div>
            <div class="flex justify-between">
              <span class="text-nf-text-muted">{{ t('补贴余额') }}</span>
              <span class="tabular-nums text-nf-text">¥{{ account.subsidy_balance ?? 0 }}</span>
            </div>
          </div>
          <el-empty v-else :description="t('暂未绑定一卡通')" :image-size="60" />
        </article>

        <article class="rounded-xl bg-nf-card p-4">
          <h3 class="mb-3 text-sm font-medium text-nf-text">{{ t('我的补贴') }}</h3>
          <tvue-crud :option="subsidyOption" :data="subsidies" />
        </article>
      </div>
    </template>
  </SchoolResourcePage>

  <el-dialog v-model="topupVisible" :title="t('一卡通充值')" width="min(92vw, 400px)">
    <el-form label-position="top">
      <el-form-item :label="t('充值金额（元）')">
        <el-input-number v-model="amount" :min="1" :step="10" class="!w-full" />
      </el-form-item>
      <el-form-item :label="t('赠送金额（元）')">
        <el-input-number v-model="giftAmount" :min="0" :step="1" class="!w-full" />
      </el-form-item>
      <el-form-item :label="t('支付方式')">
        <el-select v-model="payMethod" class="!w-full">
          <el-option
            v-for="method in PAY_METHODS"
            :key="method.value"
            :label="method.label"
            :value="method.value"
          />
        </el-select>
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="topupVisible = false">{{ t('取消') }}</el-button>
      <el-button type="primary" :loading="submitting" @click="submit">{{ t('确认充值') }}</el-button>
    </template>
  </el-dialog>
</template>
