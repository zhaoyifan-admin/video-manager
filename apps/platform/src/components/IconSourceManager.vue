<template>
  <el-dialog
    :model-value="visible"
    :title="t('第三方图标源管理')"
    width="640px"
    append-to-body
    @update:model-value="emit('update:visible', $event)"
  >
    <p class="mb-3 text-xs leading-5 text-[var(--el-text-color-secondary)]">
      {{ t('接入阿里 iconfont 等第三方图标库：填入其项目 CSS（font-class）或 Symbol JS 链接，保存后图标选择器的「阿里图标」页签将展示该源内的真实图标，各端菜单渲染同步生效。') }}
    </p>
    <template v-for="(item, idx) in sources" :key="idx">
      <div class="mb-2 flex items-center gap-2">
        <el-input
          v-model="item.name"
          class="flex-1"
          :placeholder="t('源名称，如：阿里图标')"
        />
        <el-input
          v-model="item.url"
          class="flex-2"
          :placeholder="t('https://at.alicdn.com/t/xxx.css 或 xxx.js')"
        />
        <button type="button" class="el-button el-button--danger is-plain" @click="removeSource(idx)">
          <el-icon>
            <Delete/>
          </el-icon>
        </button>
      </div>
    </template>
    <el-button class="w-full" plain @click="addSource">
      <el-icon>
        <Plus/>
      </el-icon>
      <span>{{ t('添加图标源') }}</span>
    </el-button>
    <template #footer>
      <el-button @click="emit('update:visible', false)">{{ t('取消') }}</el-button>
      <el-button type="primary" :loading="saving" @click="persist">{{ t('保存') }}</el-button>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
import { reactive, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { Delete, Plus } from '@element-plus/icons-vue'
import { t } from '@/locales'
import { fetchIconSources, saveIconSources, type IconSource } from '@/api'
import { setIconSources } from '@/utils/icons'

const props = defineProps<{ visible: boolean }>()
const emit = defineEmits<{ (e: 'update:visible', value: boolean): void }>()

const sources = reactive<IconSource[]>([{ name: '', url: '' }])
const saving = ref(false)

const addSource = (): void => {
  sources.push({ name: '', url: '' })
}

const removeSource = (idx: number): void => {
  sources.splice(idx, 1)
}

watch(() => props.visible, async (open) => {
  if (!open) return
  try {
    const items = await fetchIconSources()
    if (items.length) {
      sources.splice(0, sources.length, ...items.map(s => ({ name: s.name, url: s.url })))
    }
  } catch {
    // 读取失败保留当前副本，保存时后端会再校验
  }
})

const persist = async (): Promise<void> => {
  const items = sources
    .map(s => ({ name: (s.name || '').trim(), url: (s.url || '').trim() }))
    .filter(s => s.url)
  saving.value = true
  try {
    await saveIconSources(items)
    // 保存成功后立即热生效：注入样式/脚本并刷新「阿里图标」页签
    await setIconSources(items)
    ElMessage.success(t('图标源已保存并生效'))
    emit('update:visible', false)
  } catch (e) {
    ElMessage.error((e as Error).message || t('保存失败'))
  } finally {
    saving.value = false
  }
}
</script>

