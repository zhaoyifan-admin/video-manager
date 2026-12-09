<template>
  <div class="console-page">
    <!-- 主系统不是 sys_subsystem 记录，验证码题型单独存 sys_config，不进下方子系统表格 -->
    <el-card class="mb-4" shadow="never">
      <template #header>
        <div class="flex flex-wrap items-center justify-between gap-2">
          <span class="font-semibold">{{ t('主系统登录验证码') }}</span>
          <span class="text-xs text-[var(--el-text-color-secondary)]">
            {{ t('管理控制台即主系统，不属于子系统，在此独立配置') }}
          </span>
        </div>
      </template>
      <div class="flex flex-wrap items-center gap-3">
        <el-select v-model="mainCaptchaType" class="w-44" :placeholder="t('请选择验证码题型')">
          <el-option
            v-for="item in captchaTypeOptions"
            :key="item.value"
            :label="item.label"
            :value="item.value"
          />
        </el-select>
        <el-button
          v-permission="'system:config:update'"
          type="primary"
          :loading="savingMainCaptcha"
          @click="saveMainCaptchaType"
        >
          {{ t('保存') }}
        </el-button>
        <span class="text-xs text-[var(--el-text-color-secondary)]">
          {{ t('保存后立即生效，无需重启后端') }}
        </span>
      </div>
    </el-card>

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
      <!-- 图标列：Element Plus / FontAwesome / iconfont / SVG 统一预览 -->
      <template #icon="{ row }">
        <AppIcon
          v-if="resolveIcon((row as SubsystemItem).icon).kind !== 'none'"
          :name="(row as SubsystemItem).icon"
          :size="16"
        />
        <span v-else class="text-[var(--el-text-color-placeholder)]">—</span>
      </template>
    </tvue-crud>
  </div>
</template>

<script setup lang="ts">
import { t } from '@/locales'
import { crudPermission } from '../../utils/permission'
import { queryValue, useCrudSearch } from '@/utils/crud'
import { onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import AppIcon from '../../components/AppIcon.vue'
import { useRegistryStore } from '../../stores/registry'

// 子系统写操作后失效「已启用子系统」缓存（切换器/工作台/菜单管理复用）。
const registryStore = useRegistryStore()
import { iconList, normalizeIcon, resolveIcon } from '../../utils/icons'
import {
  createSubsystem,
  deleteSubsystem,
  getMainCaptchaType,
  listSubsystems,
  updateMainCaptchaType,
  updateSubsystem,
  type SubsystemItem,
} from '../../api'

const groupOptions = [
  { label: t('接入系统'), value: '接入系统' },
  { label: t('规划中'), value: '规划中' },
]

// 登录验证码题型选项：主系统卡片（sys_config）与子系统表格（sys_subsystem）共用
const captchaTypeOptions = [
  { label: t('文字点选'), value: 'clickWord' },
  { label: t('滑块拼图'), value: 'blockPuzzle' },
]

const mainCaptchaType = ref('clickWord')
const savingMainCaptcha = ref(false)

const loadMainCaptchaType = async (): Promise<void> => {
  try {
    mainCaptchaType.value = (await getMainCaptchaType()).captchaType
  } catch {
    // 接口不可用时保留默认题型，不阻断子系统表格加载。
  }
}

const saveMainCaptchaType = async (): Promise<void> => {
  savingMainCaptcha.value = true
  try {
    mainCaptchaType.value = (await updateMainCaptchaType(mainCaptchaType.value)).captchaType
    ElMessage.success(t('主系统验证码题型已保存'))
  } catch (error) {
    ElMessage.error((error as Error).message)
  } finally {
    savingMainCaptcha.value = false
  }
}

onMounted(() => { void loadMainCaptchaType() })

const data = ref<SubsystemItem[]>([])
const search = reactive<Record<string, unknown>>({})
const page = reactive({ currentPage: 1, pageSize: 10, total: 0 })
const permission = crudPermission({
  addBtn: 'system:subsystem:create',
  editBtn: 'system:subsystem:update',
  delBtn: 'system:subsystem:delete',
})

const option = reactive<Record<string, unknown>>({
  card: true, border: false, stripe: true, menuWidth: 160, index: true, searchSpan: 6,
  column: [
    { label: t('子系统编码'), prop: 'code', search: true, width: 140, rules: [{ required: true, message: t('请输入子系统编码'), trigger: 'blur' }] },
    { label: t('系统名称'), prop: 'name', search: true, span: 12, rules: [{ required: true, message: t('请输入系统名称'), trigger: 'blur' }] },
    { label: t('简称'), prop: 'shortName', span: 12, width: 80 },
    { label: t('一句话描述'), prop: 'description', span: 24 },
    { label: t('跳转地址'), prop: 'path', span: 24, placeholder: t('例如 /main/workbench 或 https://example.com'),},
    { label: t('图标'), prop: 'icon', width: 100, span: 12, type: 'icon', iconList, clearable: true, placeholder: t('请选择图标'),},
    { label: t('分组'), prop: 'group', type: 'select', dicData: groupOptions, span: 12, width: 100, value: '接入系统' },
    { label: t('主色'), prop: 'accent', type: 'color', span: 12, hide: true, placeholder: '#7c5cff' },
    { label: t('副色'), prop: 'accent2', type: 'color', span: 12, hide: true, placeholder: '#38bdf8' },
    { label: t('角标'), prop: 'badge', span: 12, hide: true },
    { label: t('排序'), prop: 'sortNo', type: 'number', span: 12, width: 90, value: 0 },
    { label: t('启用'), prop: 'enabled', type: 'switch', span: 12, width: 90, value: true },
    { label: t('子系统登录验证码'), prop: 'captchaType', type: 'select', dicData: captchaTypeOptions, span: 12, width: 110, value: 'clickWord' },
  ],
})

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
    const result = await listSubsystems({
      page: page.currentPage,
      pageSize: page.pageSize,
      keyword: queryValue(params, 'keyword', 'code', 'name'),
    })
    data.value = result.items
    page.total = result.total
  } finally {
    done?.()
  }
}

const { onLoad, onSearchChange, onSearchReset } = useCrudSearch(fetchRows, page, search)

const onSave = async (
  form: Record<string, unknown>,
  done: () => void,
  loading?: () => void,
): Promise<void> => {
  try {
    form.icon = normalizeIcon(form.icon) || String(form.icon ?? '')
    await createSubsystem(form)
    registryStore.invalidate('subsystems-active')
    ElMessage.success(t('子系统已创建'))
    done()
    await onLoad(page, search)
  } catch (error) {
    ElMessage.error((error as Error).message)
    loading?.()
  }
}

const onUpdate = async (
  form: Record<string, unknown> & { id: number },
  _index: number,
  done: () => void,
  loading?: () => void,
): Promise<void> => {
  try {
    const { id, ...payload } = form
    payload.icon = normalizeIcon(payload.icon) || String(payload.icon ?? '')
    await updateSubsystem(id, payload)
    registryStore.invalidate('subsystems-active')
    ElMessage.success(t('子系统已更新'))
    done?.()
    await onLoad(page, search)
  } catch (error) {
    ElMessage.error((error as Error).message)
    loading?.()
  }
}

const onDelete = async (row: SubsystemItem, index: number, done: () => void): Promise<void> => {
  try {
    await ElMessageBox.confirm(`${t('确认删除子系统「')}${row.name}」？`, t('提示'), { type: 'warning' })
    await deleteSubsystem(row.id)
    registryStore.invalidate('subsystems-active')
    ElMessage.success(t('子系统已删除'))
    done?.()
    await onLoad(page, search)
  } catch (error) {
    if ((error as Error).message !== 'cancel') ElMessage.error((error as Error).message)
  }
}
</script>
