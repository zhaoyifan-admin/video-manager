<template>
  <div class="min-h-[70vh] flex items-center justify-center">
    <div class="max-w-md text-center">
      <div class="mx-auto mb-6 flex h-14 w-14 items-center justify-center rounded-full"
        style="background: color-mix(in srgb, var(--nf-red) 14%, transparent)">
        <span class="text-2xl" style="color: var(--nf-red)">!</span>
      </div>
      <h2 class="text-lg font-medium" style="color: var(--nf-text-primary)">{{ t("暂无可访问的管理模块") }}</h2>
      <p class="mt-3 text-sm leading-relaxed" style="color: var(--nf-text-muted)">{{ description }}</p>
      <div class="mt-8 flex flex-wrap justify-center gap-3">
        <el-button @click="handleLogout">{{ t("重新登录") }}</el-button>
        <el-button
          v-for="sys in availableSystems"
          :key="sys.code"
          type="primary"
          @click="openSubsystem(sys)"
        >
          {{ `${t('打开')}${t(sys.shortName || sys.name)}` }}
        </el-button>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { t } from '@/locales'
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { logout, type SubsystemItem } from '../../api'
import { useRegistryStore } from '../../stores/registry'
import { useAuthStore } from '../../stores/auth'
import { resetDynamicRoutes } from '../../router/dynamic'
import { openSubsystemInNewTab } from '@/utils/subsystem'

const router = useRouter()
const auth = useAuthStore()
const systems = ref<SubsystemItem[]>([])

// 与系统切换器共用同一权限接口：只展示当前账号实际有菜单权限且已启用的子系统。
const availableSystems = computed(() => systems.value.filter((s) => s.enabled && !!s.path))
const description = computed(() => availableSystems.value.length
  ? t('当前账号尚未被授予管理平台的菜单权限。你可以进入已授权的子系统，或联系管理员开通访问权限。')
  : t('当前账号尚未被授予管理平台的菜单权限，也没有可进入的子系统。请联系管理员开通访问权限。'))

onMounted(async () => {
  try {
    const result = await useRegistryStore().ensureActiveSubsystems()
    systems.value = result.items
  } catch {
    systems.value = []
  }
})

const openSubsystem = (sys: SubsystemItem): void => {
  openSubsystemInNewTab(sys.path)
}

const handleLogout = async () => {
  await logout().catch(() => {})
  auth.resetAuth()
  resetDynamicRoutes(router)
  router.push({ name: 'login' })
}
</script>
