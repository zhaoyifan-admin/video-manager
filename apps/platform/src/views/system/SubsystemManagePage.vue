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
      <div class="flex items-center gap-3">
        <el-select v-model="mainCaptchaType" :placeholder="t('请选择验证码题型')">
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

      <!-- 名称/简称译文：中文源在上面的「系统名称/简称」录入；译文为「语言下拉 + 输入框」形态，
           候选由「国际化管理」的语言注册表驱动，两处共用同一语言选中值（联动切换） -->
      <template #nameI18n-form="{ value }">
        <div v-if="locale.translateOptions.length" class="flex w-full items-center gap-2">
          <el-select class="w-40 shrink-0" :model-value="currentI18nLang"
                     @update:model-value="i18nLang = $event" style="width: 30%">
            <el-option v-for="lang in locale.translateOptions" :key="lang.code"
                       :label="lang.label" :value="lang.code"/>
          </el-select>
          <el-input class="flex-1" :model-value="String(value?.[currentI18nLang] || '')"
                    :placeholder="t('选填，留空则显示中文')"
                    @update:model-value="setI18nField(value, currentI18nLang, $event)"/>
        </div>
        <div v-else class="text-xs text-[var(--el-text-color-placeholder)]">
          {{ t('请先在「国际化管理」中启用一种非中文语言') }}
        </div>
      </template>
      <template #shortNameI18n-form="{ value }">
        <div v-if="locale.translateOptions.length" class="flex w-full items-center gap-2">
          <el-select class="w-40 shrink-0" :model-value="currentI18nLang"
                     @update:model-value="i18nLang = $event" style="width: 30%">
            <el-option v-for="lang in locale.translateOptions" :key="lang.code"
                       :label="lang.label" :value="lang.code"/>
          </el-select>
          <el-input class="flex-1" :model-value="String(value?.[currentI18nLang] || '')"
                    :placeholder="t('选填，留空则显示中文')"
                    @update:model-value="setI18nField(value, currentI18nLang, $event)"/>
        </div>
        <div v-else class="text-xs text-[var(--el-text-color-placeholder)]">
          {{ t('请先在「国际化管理」中启用一种非中文语言') }}
        </div>
      </template>
      <template #enabled="{ row }">
        <el-tag :type="row.enabled ? 'success' : 'danger'" size="small">
          {{ row.enabled ? t('启用') : t('停用') }}
        </el-tag>
      </template>
    </tvue-crud>
  </div>
</template>

<script setup lang="ts">
import { t } from '@/locales'
import { crudPermission } from '../../utils/permission'
import { queryValue, useCrudSearch } from '@/utils/crud'
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import AppIcon from '../../components/AppIcon.vue'
import { useLocaleStore } from '../../stores/locale'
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

const locale = useLocaleStore()

/** 词条对象按语言写值（i18n 表单插槽通用，与菜单管理同口径）。 */
const setI18nField = (value: Record<string, string> | undefined, lang: string, text: unknown): void => {
  if (!value) return
  value[lang] = String(text ?? '')
}

/** 弹窗译文「下拉 + 输入框」形态：名称/简称词条共用同一语言选中值（空值回落首个语言）。 */
const i18nLang = ref('')
const currentI18nLang = computed(() => i18nLang.value || locale.translateOptions[0]?.code || '')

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
    { label: t('系统编码'), prop: 'code', search: true, width: 140, order: 1, rules: [{ required: true, message: t('请输入子系统编码'), trigger: 'blur' }] },
    { label: t('系统名称'), prop: 'name', search: true, rules: [{ required: true, message: t('请输入系统名称'), trigger: 'blur' }] },
    { label: t('名称词条'), prop: 'nameI18n', hide: true, value: {} },
    { label: t('简称'), prop: 'shortName', width: 80 },
    { label: t('简称词条'), prop: 'shortNameI18n', hide: true, value: {} },
    { label: t('跳转地址'), prop: 'path', order: 2, placeholder: t('例如 /main/workbench 或 https://example.com'),},
    { label: t('图标'), prop: 'icon', width: 100, span: 12, type: 'icon', iconList, clearable: true, placeholder: t('请选择图标'),},
    { label: t('分组'), prop: 'group', type: 'select', dicData: groupOptions, span: 12, width: 100, value: '接入系统' },
    { label: t('主色'), prop: 'accent', type: 'color', span: 12, hide: true, placeholder: '#7c5cff' },
    { label: t('副色'), prop: 'accent2', type: 'color', span: 12, hide: true, placeholder: '#38bdf8' },
    { label: t('角标'), prop: 'badge', span: 12, hide: true },
    { label: t('排序'), prop: 'sortNo', type: 'number', span: 12, width: 90, value: 0 },
    { label: t('启用'), prop: 'enabled', type: 'switch', span: 12, width: 90, value: true },
    { label: t('验证码方式'), prop: 'captchaType', type: 'select', dicData: captchaTypeOptions, span: 12, width: 110, value: 'clickWord' },
    { label: t('描述'), prop: 'description', type: 'textarea', span: 24 },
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
    // 表格行内平铺词条对象：名称/简称译文各占一个表单字段，保存时再合并回 i18n
    data.value = result.items.map((it) => ({
      ...it,
      nameI18n: { ...(it.i18n?.name || {}) },
      shortNameI18n: { ...(it.i18n?.shortName || {}) },
    }))
    page.total = result.total
  } finally {
    done?.()
  }
}

const { onLoad, onSearchChange, onSearchReset } = useCrudSearch(fetchRows, page, search)

/** 词条平铺字段 → 后端 i18n 结构；未录入语言不传，留空语言按删除处理（同菜单口径）。 */
const extractI18n = (form: Record<string, unknown>): Record<string, unknown> => ({
  name: (form.nameI18n as Record<string, string>) || {},
  shortName: (form.shortNameI18n as Record<string, string>) || {},
})

const onSave = async (
  form: Record<string, unknown>,
  done: () => void,
  loading?: () => void,
): Promise<void> => {
  try {
    form.icon = normalizeIcon(form.icon) || String(form.icon ?? '')
    const payload = { ...form, i18n: extractI18n(form) }
    delete (payload as Record<string, unknown>).nameI18n
    delete (payload as Record<string, unknown>).shortNameI18n
    await createSubsystem(payload)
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
    const { id, ...rest } = form
    rest.icon = normalizeIcon(rest.icon) || String(rest.icon ?? '')
    const payload: Record<string, unknown> = { ...rest, i18n: extractI18n(form) }
    delete payload.nameI18n
    delete payload.shortNameI18n
    await updateSubsystem(id, payload)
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
    ElMessage.success(t('子系统已删除'))
    done?.()
    await onLoad(page, search)
  } catch (error) {
    if ((error as Error).message !== 'cancel') ElMessage.error((error as Error).message)
  }
}
</script>
