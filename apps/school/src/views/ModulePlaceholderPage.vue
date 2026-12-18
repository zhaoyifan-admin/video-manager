<script setup lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { useI18n } from 'vue-i18n'

const { t } = useI18n()
const route = useRoute()
const title = computed(() => t((route.meta.title as string) || '智慧校园'))
</script>

<template>
  <!-- 占位页形态对齐主系统 SystemPlaceholder：console-page 外壳 + el-card + 主题变量 -->
  <div class="console-page">
    <el-card>
      <template #header>
        <div class="flex items-center justify-between">
          <span class="text-sm font-medium">{{ title }}</span>
          <el-tag size="small" type="warning" effect="plain">{{ t('骨架页') }}</el-tag>
        </div>
      </template>
      <div class="py-10 text-center text-sm">
        <p>{{ t('该业务模块正在接入中，请稍后再试') }}</p>
        <p class="mt-2 text-xs" :style="{ color: 'var(--nf-text-muted)' }">
          {{ t('路由标识') }}：{{ route.name }}
        </p>
      </div>
    </el-card>
  </div>
</template>
