<script setup lang="ts">
import { computed, reactive, ref } from 'vue'
import { useRoute } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  collectPayment, createBilling, deleteBilling, generateBills, listBilling,
  updateBilling,
} from '../api'
import { queryValue, useCrudSearch } from '../utils/crud'
import { can, crudPermission } from '../utils/permission'
import { useRegistryStore } from '../stores/registry'
import type { BillingResource } from '../api'
import type { DictOptionSet, OptionItem } from '../types'

// 字典与收费候选走会话级缓存：收费写操作后定向失效。
const registryStore = useRegistryStore()

const route = useRoute()
const { t } = useI18n()
const resource = computed<BillingResource>(() => (route.meta.resource as BillingResource) || 'feeItems')

const data = ref<Record<string, unknown>[]>([])
const search = reactive<Record<string, unknown>>({})
const page = reactive({ currentPage: 1, pageSize: 10, total: 0 })
const dicts = reactive<Record<string, Array<{ value: string; label: string }>>>({})
const communities = ref<OptionItem[]>([])
const feeItems = ref<OptionItem[]>([])
const bills = ref<OptionItem[]>([])
const rooms = ref<OptionItem[]>([])
const owners = ref<OptionItem[]>([])
const permission = crudPermission({
  addBtn: 'property:billing:create',
  editBtn: 'property:billing:update',
  delBtn: 'property:billing:delete',
})

const generateVisible = ref(false)
const generating = ref(false)
const generateForm = reactive({ feeItemId: 0, billingPeriod: '', dueDate: '', roomIds: [] as number[] })

const collectVisible = ref(false)
const collecting = ref(false)
const collectForm = reactive({ billId: 0, amount: 0, payMethod: 'CASH', payee: '', paidAt: '' })

type Column = Record<string, unknown>
const dict = (code: string): Column[] => dicts[code] || []
const select = (prop: string, label: string, values: () => Column[], extra: Column = {}): Column => ({
  label: t(label), prop, type: 'select', dicData: values(),
  props: { label: 'label', value: 'value' }, span: 12, ...extra,
})

const columns = (): Column[] => {
  const base: Column[] = []
  const add = (column: Column): void => { base.push(column) }
  add(select('communityId', '所属项目', () => communities.value, { search: true, width: 140 }))
  if (resource.value === 'feeItems') {
    add({ label: t('项目编码'), prop: 'feeCode', search: true, width: 130 })
    add({ label: t('项目名称'), prop: 'feeName', search: true, minWidth: 150 })
    add(select('feeType', '费用类型', () => dict('prop_fee_type'), { search: true, width: 110 }))
    add(select('chargeMode', '计费方式', () => dict('prop_charge_mode'), { span: 12, width: 110 }))
    add({ label: t('单价'), prop: 'unitPrice', type: 'number', span: 12, width: 100 })
    add({ label: t('单价单位'), prop: 'priceUnit', span: 12, width: 110 })
    add({ label: t('按面积计费'), prop: 'areaBased', type: 'switch', span: 12, value: false, width: 110 })
    add({ label: t('状态'), prop: 'status', type: 'switch', span: 12, value: true, width: 90 })
  } else if (resource.value === 'bills') {
    add({ label: t('账单号'), prop: 'billNo', search: true, width: 160 })
    add({ label: t('账期'), prop: 'billingPeriod', search: true, width: 100 })
    add(select('roomId', '房屋', () => rooms.value, { width: 100 }))
    add(select('feeItemId', '收费项目', () => feeItems.value, { width: 130 }))
    add({ label: t('应收金额'), prop: 'receivableAmount', type: 'number', width: 120 })
    add({ label: t('已收金额'), prop: 'receivedAmount', type: 'number', width: 120 })
    add(select('billStatus', '账单状态', () => dict('prop_bill_status'), { search: true, width: 110 }))
    add({ label: t('应收日期'), prop: 'dueDate', type: 'date', width: 120 })
  } else {
    add({ label: t('流水号'), prop: 'paymentNo', search: true, width: 160 })
    add(select('billId', '账单', () => bills.value, { span: 12, width: 150 }))
    add({ label: t('收款金额'), prop: 'amount', type: 'number', width: 120 })
    add(select('payMethod', '收款方式', () => dict('prop_pay_method'), { search: true, width: 110 }))
    add({ label: t('收款时间'), prop: 'paidAt', width: 170 })
    add({ label: t('收款人'), prop: 'payee', search: true, width: 110 })
  }
  add({ label: t('备注'), prop: 'remark', span: 24, hide: true })
  return base
}

const option = reactive<Record<string, unknown>>({
  card: true, border: false, stripe: true, index: true, menuWidth: 200,
  searchSpan: 6, searchMenuSpan: 6,  column: columns(),
})
const refreshColumns = (): void => { option.column = columns() }

const loadOptions = async (): Promise<void> => {
  try {
    const [dictResult, communityRows, feeRows] = await Promise.all([
      registryStore.ensureDictOptions(),
      registryStore.ensureBillingOptions('communities'),
      registryStore.ensureBillingOptions('feeItems'),
    ])
    dictResult.items.forEach((group: DictOptionSet) => {
      if (group.code.startsWith('prop_')) {
        dicts[group.code] = group.items.map((item) => ({ value: item.value, label: item.label }))
      }
    })
    communities.value = communityRows
    feeItems.value = feeRows
  } catch { /* 候选失败不阻塞表格 */ }
}

const loadCascades = async (): Promise<void> => {
  if (resource.value === 'feeItems') return
  try {
    const [feeRows, billRows, roomRows, ownerRows] = await Promise.all([
      registryStore.ensureBillingOptions('feeItems'),
      resource.value === 'payments' ? registryStore.ensureBillingOptions('bills') : Promise.resolve([]),
      registryStore.ensureBillingOptions('rooms'), registryStore.ensureBillingOptions('owners'),
    ])
    feeItems.value = feeRows
    bills.value = billRows
    rooms.value = roomRows
    owners.value = ownerRows
  } catch { /* 保留旧候选 */ }
}

const TEXT_FIELDS: Record<BillingResource, string[]> = {
  feeItems: ['feeCode', 'feeName'], bills: ['billNo', 'billingPeriod'], payments: ['paymentNo', 'payee'],
}
const SEARCH_PARAMS = [
  'communityId', 'roomId', 'feeItemId', 'billId',
  'feeType', 'chargeMode', 'billStatus', 'payMethod', 'billingPeriod',
]
const buildParams = (params: Record<string, unknown>): Record<string, unknown> => {
  const result: Record<string, unknown> = {}
  const keyword = queryValue(params, 'keyword', ...TEXT_FIELDS[resource.value])
  if (keyword) result.keyword = keyword
  SEARCH_PARAMS.forEach((key) => {
    const value = queryValue(params, key)
    if (value) result[key] = value
  })
  return result
}

const fetchRows = async (
  paged: { currentPage: number; pageSize: number },
  params: Record<string, unknown>,
  done?: () => void,
): Promise<void> => {
  if (paged) {
    page.currentPage = paged.currentPage
    page.pageSize = paged.pageSize
  }
  try {
    const result = await listBilling(resource.value, {
      page: page.currentPage, pageSize: page.pageSize, ...buildParams(params || {}),
    })
    data.value = result.items as unknown as Record<string, unknown>[]
    page.total = result.total
    await loadCascades()
    refreshColumns()
  } finally {
    done?.()
  }
}

const { onLoad, onSearchChange, onSearchReset } = useCrudSearch(fetchRows, page, search)
const removeId = (form: Record<string, unknown>): Record<string, unknown> => {
  const payload = { ...form }
  delete payload.id
  return payload
}

const onSave = async (form: Record<string, unknown>, done: () => void, loading?: () => void): Promise<void> => {
  try {
    await createBilling(resource.value, removeId(form))
    registryStore.invalidatePrefix('billing-options')
    ElMessage.success(t('已新增'))
    done()
    await onLoad(page, search)
  } catch (error) {
    ElMessage.error((error as Error).message)
    loading?.()
  }
}

const onUpdate = async (
  form: Record<string, unknown> & { id: number }, _index: number, done: () => void, loading?: () => void,
): Promise<void> => {
  try {
    await updateBilling(resource.value, form.id, removeId(form))
    registryStore.invalidatePrefix('billing-options')
    ElMessage.success(t('已更新'))
    done?.()
    await onLoad(page, search)
  } catch (error) {
    ElMessage.error((error as Error).message)
    loading?.()
  }
}

const onDelete = async (row: Record<string, unknown> & { id: number }, done: () => void): Promise<void> => {
  try {
    await ElMessageBox.confirm(`${t('确认删除「')}${row.billNo || row.feeName || row.paymentNo || row.id}${t('」？')}`, t('提示'), { type: 'warning' })
    await deleteBilling(resource.value, row.id)
    registryStore.invalidatePrefix('billing-options')
    ElMessage.success(t('已删除'))
    done()
    await onLoad(page, search)
  } catch (error) {
    if ((error as Error).message !== 'cancel') ElMessage.error((error as Error).message)
  }
}

const openGenerate = (): void => {
  generateForm.feeItemId = 0
  generateForm.billingPeriod = ''
  generateForm.dueDate = ''
  generateForm.roomIds = []
  generateVisible.value = true
}
const submitGenerate = async (): Promise<void> => {
  generating.value = true
  try {
    const result = await generateBills({ ...generateForm })
    registryStore.invalidatePrefix('billing-options')
    ElMessage.success(`${t('已生成账单')} ${result.created} ${t('条')}`)
    generateVisible.value = false
    await onLoad(page, search)
  } catch (error) {
    ElMessage.error((error as Error).message)
  } finally {
    generating.value = false
  }
}

const openCollect = (row: Record<string, unknown>): void => {
  collectForm.billId = Number(row.id)
  collectForm.amount = Number(row.receivableAmount) - Number(row.receivedAmount)
  collectForm.payMethod = 'CASH'
  collectForm.payee = ''
  collectForm.paidAt = ''
  collectVisible.value = true
}
const submitCollect = async (): Promise<void> => {
  collecting.value = true
  try {
    await collectPayment({ ...collectForm })
    registryStore.invalidatePrefix('billing-options')
    ElMessage.success(t('收费成功'))
    collectVisible.value = false
    await onLoad(page, search)
  } catch (error) {
    ElMessage.error((error as Error).message)
  } finally {
    collecting.value = false
  }
}

const canCollect = (): boolean => resource.value === 'bills' && can('property:billing:collect')
const canGenerate = (): boolean => can('property:billing:create')

loadOptions()
</script>

<template>
  <section class="space-y-4">
    <div class="flex items-center justify-between">
      <div>
        <h2 class="text-lg font-medium">{{ t((route.meta.title as string) || '收费管理') }}</h2>
        <p class="mt-1 text-xs text-[#757575]">{{ t('数据范围按项目所属部门自动过滤') }}</p>
      </div>
    </div>

    <tvue-crud
      :permission="permission"
      :option="option"
      :data="data"
      :page="page"
      v-model:search="search"
      @on-load="onLoad"
      @search-change="onSearchChange"
      @search-reset="onSearchReset"
      @row-save="onSave"
      @row-update="onUpdate"
      @row-del="onDelete"
    >
      <template #menu-left="{ size }">
        <el-button v-if="resource === 'feeItems' && canGenerate()" type="primary" plain :size="size" @click="openGenerate">
          {{ t('批量生成账单') }}
        </el-button>
      </template>
      <template #menu-before="{ row, size }">
        <el-button v-if="canCollect()" link type="primary" :size="size" @click="openCollect(row)">
          {{ t('收费') }}
        </el-button>
      </template>
    </tvue-crud>

    <el-dialog v-model="generateVisible" :title="t('批量生成账单')" width="min(90vw, 520px)" destroy-on-close>
      <el-form :model="generateForm" label-width="100px">
        <el-form-item :label="t('收费项目')">
          <el-select v-model="generateForm.feeItemId" filterable :placeholder="t('请选择收费项目')" class="w-full">
            <el-option v-for="item in feeItems" :key="item.value" :label="item.label" :value="item.value" />
          </el-select>
        </el-form-item>
        <el-form-item :label="t('账期')">
          <el-date-picker v-model="generateForm.billingPeriod" type="month" value-format="YYYY-MM" :placeholder="t('请选择账期')" class="w-full" />
        </el-form-item>
        <el-form-item :label="t('应收日期')">
          <el-date-picker v-model="generateForm.dueDate" type="date" value-format="YYYY-MM-DD" class="w-full" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="generateVisible = false">{{ t('取消') }}</el-button>
        <el-button type="primary" :loading="generating" @click="submitGenerate">{{ t('确认生成') }}</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="collectVisible" :title="t('账单收费')" width="min(90vw, 460px)" destroy-on-close>
      <el-form :model="collectForm" label-width="100px">
        <el-form-item :label="t('收款金额')">
          <el-input-number v-model="collectForm.amount" :min="0.01" :precision="2" class="w-full" />
        </el-form-item>
        <el-form-item :label="t('收款方式')">
          <el-select v-model="collectForm.payMethod" class="w-full">
            <el-option v-for="item in dict('prop_pay_method')" :key="String(item.value)" :label="String(item.label)" :value="String(item.value)" />
          </el-select>
        </el-form-item>
        <el-form-item :label="t('收款人')">
          <el-input v-model="collectForm.payee" :placeholder="t('请输入收款人')" />
        </el-form-item>
        <el-form-item :label="t('收款时间')">
          <el-date-picker v-model="collectForm.paidAt" type="datetime" value-format="YYYY-MM-DD HH:mm:ss" class="w-full" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="collectVisible = false">{{ t('取消') }}</el-button>
        <el-button type="primary" :loading="collecting" @click="submitCollect">{{ t('确认收费') }}</el-button>
      </template>
    </el-dialog>
  </section>
</template>
