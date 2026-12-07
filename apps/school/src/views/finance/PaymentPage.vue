<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElMessage } from 'element-plus'
import SchoolResourcePage from '@/components/SchoolResourcePage.vue'
import { collectPayment, fetchPendingBills } from '@/api'

const { t } = useI18n()

/** 待缴费账单行。 */
interface PendingBill {
  id: number
  bill_no: string
  student_name: string
  student_no: string
  amount: number
  discount: number
  actual_amount: number
  outstanding: number
  status: string
}

const dialogVisible = ref(false)
const submitting = ref(false)
const bills = ref<PendingBill[]>([])
const form = ref({ billId: 0, amount: 0, payMethod: 'CASH', receiptNo: '' })

/** 支付方式：取值与后端 fin_payment.pay_method 枚举一致。 */
const PAY_METHODS = [
  { value: 'CASH', label: '现金' },
  { value: 'BANK', label: '银行转账' },
  { value: 'ECARD', label: '一卡通' },
  { value: 'WECHAT', label: '微信' },
  { value: 'ALIPAY', label: '支付宝' },
  { value: 'ONLINE', label: '网银' },
]

const loadBills = async (): Promise<void> => {
  try {
    bills.value = await fetchPendingBills()
  } catch {
    bills.value = []
  }
}

const openCollect = async (): Promise<void> => {
  form.value = { billId: 0, amount: 0, payMethod: 'CASH', receiptNo: '' }
  await loadBills()
  dialogVisible.value = true
}

/** 选定账单后自动带出未缴金额，可按实收金额调整。 */
const onBillChange = (billId: number): void => {
  const bill = bills.value.find((item) => item.id === billId)
  form.value.amount = bill ? Number(bill.outstanding || 0) : 0
}

const submit = async (reload: () => void): Promise<void> => {
  if (!form.value.billId) {
    ElMessage.warning(t('请选择账单'))
    return
  }
  if (!form.value.amount || form.value.amount <= 0) {
    ElMessage.warning(t('请输入收款金额'))
    return
  }
  submitting.value = true
  try {
    await collectPayment({
      bill_id: form.value.billId,
      amount: form.value.amount,
      pay_method: form.value.payMethod,
      receipt_no: form.value.receiptNo,
    })
    ElMessage.success(t('收费成功'))
    dialogVisible.value = false
    reload()
  } catch (error) {
    ElMessage.error((error as Error).message)
  } finally {
    submitting.value = false
  }
}

onMounted(loadBills)
</script>

<template>
  <SchoolResourcePage resource="fin_payment">
    <template #actions="{ reload }">
      <el-button type="primary" @click="openCollect">{{ t('收费登记') }}</el-button>
    </template>
  </SchoolResourcePage>

  <el-dialog v-model="dialogVisible" :title="t('收费登记')" width="min(92vw, 460px)">
    <el-form label-position="top">
      <el-form-item :label="t('待缴费账单')" required>
        <el-select
          v-model="form.billId"
          filterable
          :placeholder="t('请选择账单')"
          class="!w-full"
          @change="onBillChange"
        >
          <el-option
            v-for="bill in bills"
            :key="bill.id"
            :label="`${bill.bill_no} · ${bill.student_name}（未缴 ¥${bill.outstanding}）`"
            :value="bill.id"
          />
        </el-select>
      </el-form-item>
      <el-form-item :label="t('收款金额（元）')">
        <el-input-number v-model="form.amount" :min="0" :precision="2" class="!w-full" />
      </el-form-item>
      <el-form-item :label="t('支付方式')">
        <el-select v-model="form.payMethod" class="!w-full">
          <el-option
            v-for="method in PAY_METHODS"
            :key="method.value"
            :label="method.label"
            :value="method.value"
          />
        </el-select>
      </el-form-item>
      <el-form-item :label="t('收据号')">
        <el-input v-model="form.receiptNo" :placeholder="t('选填')" />
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="dialogVisible = false">{{ t('取消') }}</el-button>
      <el-button type="primary" :loading="submitting" @click="submit(() => {})">{{ t('确认收款') }}</el-button>
    </template>
  </el-dialog>
</template>
