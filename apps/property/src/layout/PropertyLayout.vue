<script setup lang="ts">
import { computed, onMounted, ref, type Component } from 'vue'
import { RouterView, useRoute, useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import {
  ArrowDown, Bell, DataLine, Expand, Fold, HomeFilled, House, Money,
  Monitor, OfficeBuilding, SwitchButton, Ticket, Tools, User, UserFilled,
} from '@element-plus/icons-vue'
import { fetchPropertyMenus, logoutCurrentUser, type PropertyMenuNode } from '../api'
import { useAuthStore } from '../stores/auth'
import { useLocaleStore } from '../stores/locale'
import { can } from '../utils/permission'
import { gotoPropertyLogin } from '../utils/navigation'
import PropertyLogo from '../components/PropertyLogo.vue'

interface MenuDefinition {
  path: string
  label: string
  permission: string
  icon: Component
  children?: MenuDefinition[]
}

const menuDefinitions: MenuDefinition[] = [
  { path: '/', label: '经营看板', permission: 'property:dashboard:view', icon: DataLine },
  {
    path: '/assets', label: '空间档案', permission: 'property:asset:list', icon: OfficeBuilding,
    children: [
      { path: '/assets/communities', label: '项目管理', permission: 'property:asset:list', icon: OfficeBuilding },
      { path: '/assets/buildings', label: '楼栋管理', permission: 'property:asset:list', icon: OfficeBuilding },
      { path: '/assets/units', label: '单元管理', permission: 'property:asset:list', icon: HomeFilled },
      { path: '/assets/rooms', label: '房屋管理', permission: 'property:asset:list', icon: HomeFilled },
    ],
  },
  {
    path: '/customers', label: '客户档案', permission: 'property:customer:list', icon: User,
    children: [
      { path: '/customers/owners', label: '业主/住户', permission: 'property:customer:list', icon: UserFilled },
    ],
  },
  {
    path: '/billing', label: '收费管理', permission: 'property:billing:list', icon: Money,
    children: [
      { path: '/billing/items', label: '收费项目', permission: 'property:billing:list', icon: Money },
      { path: '/billing/bills', label: '账单管理', permission: 'property:billing:list', icon: Money },
      { path: '/billing/payments', label: '收费记录', permission: 'property:billing:list', icon: Money },
      { path: '/billing/overdue', label: '欠费统计', permission: 'property:billing:list', icon: Money },
    ],
  },
  { path: '/repairs', label: '报修服务', permission: 'property:repair:list', icon: Tools },
  { path: '/equipment', label: '设备巡检', permission: 'property:equipment:list', icon: Monitor },
  { path: '/passes', label: '通行管理', permission: 'property:pass:list', icon: Ticket },
  { path: '/notices', label: '通知与投诉', permission: 'property:notice:list', icon: Bell },
]

interface MenuItem {
  path: string
  label: string
  permission: string
  icon: Component
  children: MenuItem[]
}

/** 后端 icon_key -> Element Plus 图标；未知键回退到数据看板图标。 */
const ICON_MAP: Record<string, Component> = {
  house: House,
  'data-analysis': DataLine,
  'office-building': OfficeBuilding,
  user: User,
  money: Money,
  tools: Tools,
  monitor: Monitor,
  ticket: Ticket,
  bell: Bell,
}

/** sys_menu 存带子系统前缀的完整路径；前端路由在 /property/ base 下用相对路径。 */
const localPath = (raw: string): string => {
  if (!raw || raw === '/property' || raw === '/property/' || raw === '/property/dashboard') return '/'
  return raw.replace(/^\/property/, '') || '/'
}

const fromMenuNode = (node: PropertyMenuNode): MenuItem => ({
  path: localPath(node.path),
  label: node.i18n?.[locale.locale] || node.title,
  permission: node.permission || '',
  icon: ICON_MAP[node.icon] || DataLine,
  children: (node.children || [])
    .filter((child) => !child.permission || can(child.permission))
    .map(fromMenuNode),
})

const { t } = useI18n()
const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const locale = useLocaleStore()
const collapsed = ref(false)

const remoteMenus = ref<PropertyMenuNode[]>([])

const menuItems = computed<MenuItem[]>(() => {
  // 接口不可用时退回本地定义，保证只交付子系统时侧栏仍可用。
  if (!remoteMenus.value.length) {
    return menuDefinitions
      .filter(({ permission }) => can(permission))
      .map(({ path, label, permission, icon, children }) => ({
        path, permission, icon, label: t(label),
        children: (children || [])
          .filter((child) => can(child.permission))
          .map((child) => ({
            path: child.path, label: t(child.label), icon: child.icon,
            permission: child.permission, children: [],
          })),
      }))
  }
  const roots = remoteMenus.value
  // 物业根节点只用于分组：仅一个 DIR 时提升其子节点，保持原有扁平侧栏。
  const nodes = roots.length === 1 && roots[0].type === 'DIR' ? (roots[0].children || []) : roots
  return nodes
    .filter((node) => !node.permission || can(node.permission))
    .map(fromMenuNode)
})

onMounted(async () => {
  try {
    remoteMenus.value = await fetchPropertyMenus()
  } catch {
    remoteMenus.value = []
  }
})

const breadcrumbs = computed(() => {
  for (const item of menuItems.value) {
    if (item.path === route.path) return [item.label]
    const child = item.children.find((entry) => entry.path === route.path)
    if (child) return [item.label, child.label]
  }
  return []
})

const currentTitle = computed(() => {
  const title = route.meta.title as string | undefined
  return title ? t(title) : t('物业管理')
})

const onMenuSelect = (index: string): void => {
  if (index && index !== route.path) void router.push(index)
}

const handleLogout = async (): Promise<void> => {
  await logoutCurrentUser()
  auth.resetAuth()
  gotoPropertyLogin()
}

const onUserCommand = (command: string): void => {
  if (command === 'logout') void handleLogout()
}
</script>

<template>
  <div class="flex h-screen overflow-hidden bg-[#0b0b0d] text-[#f5f5f5]">
    <aside
      class="flex shrink-0 flex-col border-r border-[#26262b] bg-[#121215] transition-[width] duration-200"
      :class="collapsed ? 'w-16' : 'w-56'"
    >
      <div
        class="flex h-14 shrink-0 items-center border-b border-[#26262b] px-3"
        :class="collapsed ? 'justify-center' : 'gap-3'"
      >
        <PropertyLogo :mark-size="30" />
        <p v-if="!collapsed" class="truncate text-sm font-medium">{{ t('物业管理') }}</p>
      </div>

      <el-menu
        class="min-h-0 flex-1 border-r-0"
        :default-active="route.path"
        :collapse="collapsed"
        :unique-opened="true"
        style="--el-menu-bg-color: #121215; --el-menu-text-color: #b3b3b3; --el-menu-hover-bg-color: #1f1f23; --el-menu-active-color: #ffffff; --el-menu-border-color: transparent;"
        @select="onMenuSelect"
      >
        <template v-for="item in menuItems" :key="item.path">
          <el-sub-menu v-if="item.children.length" :index="item.path">
            <template #title>
              <el-icon><component :is="item.icon" /></el-icon>
              <span>{{ item.label }}</span>
            </template>
            <el-menu-item v-for="child in item.children" :key="child.path" :index="child.path">
              <el-icon><component :is="child.icon" /></el-icon>
              <span>{{ child.label }}</span>
            </el-menu-item>
          </el-sub-menu>
          <el-menu-item v-else :index="item.path">
            <el-icon><component :is="item.icon" /></el-icon>
            <span>{{ item.label }}</span>
          </el-menu-item>
        </template>
      </el-menu>

      <button
        type="button"
        class="flex h-10 shrink-0 items-center justify-center border-t border-[#26262b] text-[#757575] transition-colors hover:text-white"
        :title="collapsed ? '展开侧栏' : '收起侧栏'"
        @click="collapsed = !collapsed"
      >
        <el-icon><component :is="collapsed ? Expand : Fold" /></el-icon>
      </button>
    </aside>

    <div class="flex min-w-0 flex-1 flex-col">
      <header class="flex h-14 shrink-0 items-center justify-between border-b border-[#26262b] bg-[#121215] px-6">
        <div class="flex min-w-0 items-center gap-2 text-sm">
          <template v-for="(crumb, index) in breadcrumbs" :key="`${crumb}-${index}`">
            <span v-if="index > 0" class="text-[#4d4d55]">/</span>
            <span :class="index === breadcrumbs.length - 1 ? 'text-[#f5f5f5]' : 'text-[#8e8e94]'">{{ crumb }}</span>
          </template>
          <span v-if="!breadcrumbs.length" class="text-[#f5f5f5]">{{ currentTitle }}</span>
        </div>
        <div class="flex items-center gap-3">
          <button
            type="button"
            class="rounded border border-[#333338] px-2 py-1 text-xs text-[#b3b3b3] transition-colors hover:text-white"
            @click="locale.toggle()"
          >
            {{ locale.locale === 'zh-CN' ? 'EN' : '中' }}
          </button>
          <el-dropdown @command="onUserCommand">
            <span class="flex cursor-pointer items-center gap-2 text-sm text-[#b3b3b3]">
              {{ auth.user?.username || '—' }}
              <el-icon><ArrowDown /></el-icon>
            </span>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item command="logout">
                  <el-icon><SwitchButton /></el-icon>{{ t('退出登录') }}
                </el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </div>
      </header>

      <main class="min-h-0 flex-1 overflow-y-auto p-6">
        <RouterView :key="route.fullPath" />
      </main>

      <footer class="flex h-9 shrink-0 items-center justify-center border-t border-[#26262b] text-xs text-[#757575]">
        {{ t('物业管理系统') }} · PROPERTY OPERATIONS
      </footer>
    </div>
  </div>
</template>
