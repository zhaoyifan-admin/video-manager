<template>
  <div v-loading="loading" class="console-page workbench">
    <!-- 欢迎横幅 -->
    <section class="wb-hero">
      <div class="wb-hero-glow" />
      <div class="wb-hero-content">
        <div class="wb-hero-text">
          <span class="wb-eyebrow">VIDEO MANAGER · CONSOLE</span>
          <h1>{{ greeting }}，{{ user?.username || t('用户') }}</h1>
          <p>{{ today }} · {{ weekday }} · 今天也把内容打理得井井有条</p>
          <div class="wb-hero-actions flex flex-wrap">
            <el-button v-for="sys in heroSystems" :key="sys.code" type="primary" @click="openSubsystem(sys)">
              <el-icon><AppIcon :name="sys.icon" :size="15" /></el-icon><span>{{ localizedMenu(sys.name, sys.i18n?.name, locale.locale) }}</span>
            </el-button>
            <el-button @click="go('/main/notices')">
              <el-icon><Bell /></el-icon><span>{{ t("查看通知") }}</span></el-button>
          </div>
        </div>
        <div class="wb-hero-badge">
          <div class="wb-hero-badge-ring" />
          <el-icon><DataAnalysis /></el-icon>
        </div>
      </div>
    </section>

    <!-- 核心指标 -->
    <div class="wb-stats">
      <div v-for="s in stats" :key="s.label" class="wb-stat">
        <span class="wb-stat-icon" :style="{ color: s.color, background: s.tint }">
          <AppIcon :name="s.icon" :size="18" />
        </span>
        <div class="wb-stat-body">
          <span class="wb-stat-label">{{ s.label }}</span>
          <strong class="wb-stat-value">{{ s.value }}</strong>
          <span v-if="s.sub" class="wb-stat-sub">{{ s.sub }}</span>
        </div>
      </div>
    </div>

    <!-- 趋势与快捷入口 -->
    <div class="wb-grid" :style="hasVideo ? undefined : { gridTemplateColumns: 'minmax(0, 1fr)' }">
      <section v-if="hasVideo" class="wb-panel wb-trend">
        <div class="wb-panel-head">
          <div>
            <h2>{{ t("运营概览") }}</h2>
            <span class="wb-panel-desc">{{ chartHint }}</span>
          </div>
          <el-radio-group v-model="chart" size="small">
            <el-radio-button value="views">{{ t("观看趋势") }}</el-radio-button>
            <el-radio-button value="tags">{{ t("热门标签") }}</el-radio-button>
            <el-radio-button value="storage">{{ t("存储增长") }}</el-radio-button>
          </el-radio-group>
        </div>

        <div v-if="!overview" class="wb-empty">
          <el-icon><DataAnalysis /></el-icon>
          <span>{{ t("暂无数据看板权限，联系我们开通「站点管理」即可查看") }}</span>
        </div>
        <template v-else>
          <!-- 观看趋势 -->
          <div v-if="chart === 'views'" class="wb-bars">
            <div v-for="p in overview.viewTrend" :key="p.fullDate" class="wb-bar-col"
                 :title="`${p.fullDate}：${p.views}${t(' 次观看')}`">
              <div class="wb-bar-track">
                <div class="wb-bar-fill" :style="{ height: Math.max(3, (p.views / viewMax) * 100) + '%' }" />
              </div>
              <span>{{ p.date }}</span>
            </div>
          </div>
          <!-- 热门标签 -->
          <div v-else-if="chart === 'tags'" class="wb-tags">
            <div v-if="!overview.hotTags.length" class="wb-empty-inline">{{ t("暂无已发布标签的关联数据") }}</div>
            <div v-for="(t, i) in overview.hotTags" :key="t.id" class="wb-tag-row">
              <span class="wb-tag-rank">{{ i + 1 }}</span>
              <span class="wb-tag-name" :title="t.name">{{ t.name }}</span>
              <div class="wb-tag-track"><div class="wb-tag-fill" :style="{ width: (t.videoCount / tagMax) * 100 + '%' }" /></div>
              <span class="wb-tag-count">{{ t.videoCount }} 部 · {{ t.totalViews }} 播放</span>
            </div>
          </div>
          <!-- 存储增长 -->
          <div v-else class="wb-storage">
            <svg viewBox="0 0 600 130" preserveAspectRatio="none" role="img" :aria-label="t('近 30 天累计存储占用曲线')">
              <defs>
                <linearGradient id="wbStorageFill" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stop-color="var(--el-color-primary)" stop-opacity="0.32" />
                  <stop offset="100%" stop-color="var(--el-color-primary)" stop-opacity="0.02" />
                </linearGradient>
              </defs>
              <line v-for="y in [15, 65, 115]" :key="y" x1="0" :y1="y" x2="600" :y2="y"
                    stroke="var(--el-border-color-lighter)" stroke-width="1" />
              <polygon v-if="storageArea" :points="storageArea" fill="url(#wbStorageFill)" />
              <polyline v-if="storageLine" :points="storageLine" fill="none" stroke="var(--el-color-primary)"
                        stroke-width="2" vector-effect="non-scaling-stroke" />
            </svg>
            <div class="wb-storage-foot">
              <span>当前 {{ formatBytes(overview.storageGrowth.totalBytes) }} · {{ overview.storageGrowth.totalVideos }} 部影片</span>
              <span>{{ storageFirst }} — {{ storageLast }}</span>
            </div>
          </div>
        </template>
      </section>

      <div class="wb-side">
        <section class="wb-panel">
          <div class="wb-panel-head"><div><h2>{{ t("快捷入口") }}</h2><span class="wb-panel-desc">{{ t("常用功能，一键直达") }}</span></div></div>
          <div class="grid grid-cols-3 gap-2.5">
            <button
              v-for="(s, i) in shortcutItems"
              :key="s.code"
              class="group relative isolate flex min-h-[102px] cursor-pointer flex-col items-center justify-center gap-2.5 overflow-hidden rounded-xl border-0 bg-[var(--nf-bg-subtle)] px-2 py-3 text-[var(--nf-text-secondary)] transition-[transform,box-shadow,color] duration-300 [transform:perspective(700px)_rotateX(var(--rx,0deg))_rotateY(var(--ry,0deg))] hover:[transform:perspective(700px)_rotateX(var(--rx,0deg))_rotateY(var(--ry,0deg))_translateY(-6px)] hover:text-[var(--el-color-primary)]"
              :style="{
                '--accent': s.accent[0],
                '--accent2': s.accent[1],
                animation: `wb-shortcut-in .58s cubic-bezier(.2,.9,.25,1.12) ${i * 55 + 80}ms both`,
              }"
              @mousemove="onShortcutMove"
              @mouseleave="onShortcutLeave"
              @click="s.run"
            >
              <span
                class="pointer-events-none absolute -inset-[45%] -z-10 opacity-0 transition-opacity duration-300 group-hover:opacity-100"
                :style="{ background: 'radial-gradient(180px circle at var(--mx,50%) var(--my,0%), color-mix(in srgb, var(--accent) 32%, transparent), transparent 62%)' }"
              />
              <span
                class="absolute inset-x-4 top-0 h-0.5 origin-left scale-x-0 bg-gradient-to-r from-[var(--accent)] to-[var(--accent2)] transition-transform duration-500 group-hover:scale-x-100"
              />
              <span
                class="relative grid h-10 w-10 place-items-center rounded-xl text-white transition-transform duration-500 group-hover:scale-110"
                :style="{
                  background: 'linear-gradient(135deg, var(--accent), var(--accent2))',
                  boxShadow: '0 8px 20px -6px color-mix(in srgb, var(--accent) 70%, transparent)',
                }"
              >
                <AppIcon :name="s.icon" :size="20" />
              </span>
              <span class="max-w-full truncate text-xs">{{ s.title }}</span>
            </button>
          </div>
        </section>

        <section class="wb-panel">
          <div class="wb-panel-head"><div><h2>{{ t("待办事项") }}</h2><span class="wb-panel-desc">{{ t("需要处理的工作") }}</span></div></div>
          <div class="wb-todos">
            <button v-for="t in todos" :key="t.label" class="wb-todo" :disabled="!t.count" @click="go(t.path)">
              <span class="wb-todo-dot" :style="{ background: t.color }" />
              <span class="wb-todo-label">{{ t.label }}</span>
              <strong :style="{ color: t.count ? t.color : 'var(--nf-text-muted)' }">{{ t.count ?? '—' }}</strong>
              <el-icon><ArrowRight /></el-icon>
            </button>
          </div>
          <p class="wb-todo-tip">{{ t("计数来自当前账号权限范围，点击可进入对应模块处理。") }}</p>
        </section>
      </div>
    </div>

    <!-- 公告与热门内容 -->
    <div class="wb-bottom" :style="hasVideo ? undefined : { gridTemplateColumns: 'minmax(0, 1fr)' }">
      <section class="wb-panel">
        <div class="wb-panel-head">
          <div><h2>{{ t("通知公告") }}</h2><span class="wb-panel-desc">{{ t("最新 5 条，点击查看全部") }}</span></div>
          <el-button link type="primary" @click="go('/main/notices')">{{ t("查看全部") }}<el-icon><ArrowRight /></el-icon></el-button>
        </div>
        <div v-if="!notices.length" class="wb-empty-inline">{{ t("暂无通知公告") }}</div>
        <button v-for="n in notices" :key="n.id" class="wb-notice" @click="go('/main/notices')">
          <span class="wb-notice-tag" :class="{ announcement: n.noticeType === 'ANNOUNCEMENT' }">
            {{ n.noticeType === 'ANNOUNCEMENT' ? t('公告') : t('通知') }}
          </span>
          <span class="wb-notice-title">{{ n.title }}</span>
          <span v-if="!n.read" class="wb-notice-unread" />
          <span class="wb-notice-time">{{ shortDate(n.publishAt) }}</span>
        </button>
      </section>

      <section v-if="hasVideo" class="wb-panel">
        <div class="wb-panel-head"><div><h2>{{ t("热门影片") }}</h2><span class="wb-panel-desc">{{ t("按播放与收藏综合排序") }}</span></div></div>
        <div v-if="!overview?.hot.length" class="wb-empty-inline">{{ t("暂无影片数据") }}</div>
        <button v-for="(v, i) in overview?.hot || []" :key="v.id" class="wb-hot" @click="go('/main/video-mgmt/site')">
          <span class="wb-hot-rank" :class="{ top: i < 3 }">{{ i + 1 }}</span>
          <span class="wb-hot-title" :title="v.title">{{ v.title }}</span>
          <span class="wb-hot-meta">{{ v.viewCount }} 播放 · {{ v.favoriteCount }} 收藏</span>
        </button>
      </section>
    </div>
  </div>
</template>

<script setup lang="ts">
import { localizedMenu, t } from '@/locales'
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ArrowRight, Bell, DataAnalysis } from '@element-plus/icons-vue'
import type { MenuNode } from '@video-manager/shared'
import AppIcon from '../../components/AppIcon.vue'
import {
  getSiteOverview, getStorageIntegrity, getUnreadNoticeCount,
  listActiveSubsystems, listAuditVideos, listMyNotices,
  type MyNoticeItem, type SiteOverview, type SubsystemItem,
} from '../../api'
import { useAuthStore } from '../../stores/auth'
import { useLocaleStore } from '../../stores/locale'
import { can } from '../../utils/permission'
import { openSubsystemInNewTab } from '@/utils/subsystem'

const router = useRouter()
const auth = useAuthStore()
const locale = useLocaleStore()
const user = computed(() => auth.user)
const loading = ref(true)
const overview = ref<SiteOverview | null>(null)
const notices = ref<MyNoticeItem[]>([])
const unread = ref(0)
const pendingAudit = ref<number | null>(null)
const missingFiles = ref<number | null>(null)
const chart = ref<'views' | 'tags' | 'storage'>('views')

// 子系统入口与运营信息统一由登记表驱动：未启用的系统不展示入口，也不展示其运营数据。
const subsystems = ref<SubsystemItem[]>([])
console.log(subsystems)
const activeSystems = computed(() => subsystems.value.filter((s) => s.enabled && !!s.path))
const hasVideo = computed(() => activeSystems.value.some((s) => s.code === 'video'))

const pathPrefix = (path: string): string => {
  if (!path || /^https?:\/\//i.test(path)) return ''
  return `/${path.split('/').filter(Boolean)[0] || ''}`
}
const isCurrentSubsystem = (s: SubsystemItem): boolean => {
  const prefix = pathPrefix(s.path)
  return !!prefix && window.location.pathname.startsWith(prefix)
}
const heroSystems = computed(() => activeSystems.value.filter((s) => !isCurrentSubsystem(s)))

const loadActiveSystems = async (): Promise<void> => {
  try {
    const result = await listActiveSubsystems()
    subsystems.value = result.items.filter((s) => s.enabled && !!s.path)
  } catch {
    subsystems.value = []
  }
}

const now = new Date()
const today = new Intl.DateTimeFormat('zh-CN', { year: 'numeric', month: 'long', day: 'numeric' }).format(now)
const weekday = new Intl.DateTimeFormat('zh-CN', { weekday: 'long' }).format(now)
const hour = now.getHours()
const greeting = computed(() => hour < 6 ? '夜深了' : hour < 11 ? '早上好' : hour < 14 ? '中午好' : hour < 18 ? '下午好' : t("晚上好"))

const go = (path: string): void => { void router.push(path) }
const openSubsystem = (s: SubsystemItem): void => { openSubsystemInNewTab(s.path) }
const shortDate = (value: string | null): string => value ? value.slice(5, 10) : '—'
const formatBytes = (bytes: number): string => {
  if (!bytes) return '0 B'
  const units = ['B', 'KB', 'MB', 'GB', 'TB']
  const i = Math.min(Math.floor(Math.log(bytes) / Math.log(1024)), units.length - 1)
  return (bytes / 1024 ** i).toFixed(i ? 1 : 0) + ' ' + units[i]
}

// 统计卡：无对应权限时显示 —，不伪造数据；视频指标在 video 子系统停用时隐藏
const stats = computed(() => {
  const v = overview.value?.videos
  const dash = '—'
  return [
    { label: t("影片总数"), value: v?.total ?? dash, icon: 'VideoCamera', color: 'var(--el-color-primary)', tint: 'var(--el-color-primary-light-9)', sub: overview.value ? `${t('近 7 日 +')}${overview.value.addedLast7Days}` : '', video: true },
    { label: t("系统用户"), value: overview.value?.users ?? dash, icon: 'User', color: '#409eff', tint: 'rgba(64,158,255,.12)', sub: '', video: false },
    { label: t("待审核"), value: pendingAudit.value ?? v?.pending ?? dash, icon: 'Clock', color: 'var(--el-color-warning)', tint: 'rgba(230,162,30,.14)', sub: '', video: true },
    { label: t("累计播放"), value: v?.views ?? dash, icon: 'TrendCharts', color: '#67c23a', tint: 'rgba(103,194,58,.12)', sub: '', video: true },
    { label: t("收藏总数"), value: overview.value?.favorites ?? dash, icon: 'Star', color: '#e6a23c', tint: 'rgba(230,162,60,.12)', sub: '', video: true },
    { label: t("未读通知"), value: can('system:notice:read') ? unread.value : dash, icon: 'Bell', color: '#f56c6c', tint: 'rgba(245,108,108,.12)', sub: '', video: false },
  ].filter((item) => !item.video || hasVideo.value)
})

// 快捷入口直接取后端下发的可见菜单，天然跟着权限走
const shortcutCodes = ['system-user', 'system-role', 'system-menu', 'notice-center', 'video-audit', 'video-taxonomy', 'video-site', 'system-notice']
const shortcuts = computed(() => {
  const map = new Map<string, MenuNode>()
  const walk = (nodes: MenuNode[]): void => {
    for (const n of nodes) { map.set(n.code, n); if (n.children?.length) walk(n.children) }
  }
  walk(auth.menus)
  return shortcutCodes.map((code) => map.get(code)).filter((n): n is MenuNode => Boolean(n)).slice(0, 8)
})

// Launchpad 风格：菜单入口分配一组渐变主色，子系统入口沿用登记表里的主/副色
const ACCENTS: [string, string][] = [
  ['#e50914', '#ff6a3d'], ['#3b82f6', '#7dd3fc'], ['#8b5cf6', '#c4b5fd'],
  ['#10b981', '#6ee7b7'], ['#f59e0b', '#fcd34d'], ['#ec4899', '#f9a8d4'],
  ['#06b6d4', '#67e8f9'], ['#6366f1', '#a5b4fc'],
]
interface ShortcutItem {
  code: string
  title: string
  icon: string
  accent: [string, string]
  run: () => void
}
const subsystemShortcuts = computed<ShortcutItem[]>(() => activeSystems.value
  .filter((s) => !isCurrentSubsystem(s))
  .map((s, i) => ({
    code: `subsystem-${s.code}`,
    // 简称译文走 sys_i18n 词条（module=subsystem），缺失显中文源，与侧栏菜单同口径
    title: localizedMenu(s.shortName || s.name, s.i18n?.shortName, locale.locale),
    icon: s.icon || 'Menu',
    accent: [
      s.accent || ACCENTS[i % ACCENTS.length][0],
      s.accent2 || ACCENTS[i % ACCENTS.length][1],
    ] as [string, string],
    run: () => openSubsystem(s),
  })))
const shortcutItems = computed<ShortcutItem[]>(() => [
  ...subsystemShortcuts.value,
  ...shortcuts.value.map((n, i) => ({
    code: n.code,
    // 菜单卡标题走 sys_i18n_<lang>_menu 词条，与侧栏/页签同一份译文
    title: localizedMenu(n.title, n.i18n, locale.locale),
    icon: n.icon || 'Menu',
    accent: ACCENTS[i % ACCENTS.length],
    run: () => go(n.path),
  })),
].slice(0, 8))

// 卡片跟随鼠标做轻微 3D 倾斜，光晕跟随指针；移出复位
const onShortcutMove = (e: MouseEvent): void => {
  const el = e.currentTarget as HTMLElement
  const rect = el.getBoundingClientRect()
  const px = (e.clientX - rect.left) / rect.width
  const py = (e.clientY - rect.top) / rect.height
  el.style.setProperty('--mx', `${px * 100}%`)
  el.style.setProperty('--my', `${py * 100}%`)
  el.style.setProperty('--rx', `${(0.5 - py) * 9}deg`)
  el.style.setProperty('--ry', `${(px - 0.5) * 9}deg`)
}
const onShortcutLeave = (e: MouseEvent): void => {
  const el = e.currentTarget as HTMLElement
  el.style.setProperty('--rx', '0deg')
  el.style.setProperty('--ry', '0deg')
}

const todos = computed(() => [
  { label: t("待审核影片"), count: pendingAudit.value, path: '/main/video-mgmt/audit', color: 'var(--el-color-warning)', video: true },
  { label: t("未读通知"), count: can('system:notice:read') ? unread.value : null, path: '/main/notices', color: '#f56c6c', video: false },
  { label: t("存储异常文件"), count: missingFiles.value, path: '/main/video-mgmt/site', color: 'var(--el-color-danger)', video: true },
].filter((item) => !item.video || hasVideo.value))

const viewMax = computed(() => Math.max(1, ...(overview.value?.viewTrend.map((p) => p.views) || [0])))
const tagMax = computed(() => Math.max(1, ...(overview.value?.hotTags.map((t) => t.videoCount) || [0])))
const chartHint = computed(() => ({
  views: t("近 14 天观看次数 · 按用户 / 影片 / 天去重"),
  tags: t("按已发布标签的关联影片数"),
  storage: t("近 30 天累计存储占用"),
}[chart.value]))
const storageFirst = computed(() => overview.value?.storageGrowth.points[0]?.date || '—')
const storageLast = computed(() => overview.value?.storageGrowth.points.at(-1)?.date || '—')
const storageLine = computed(() => {
  const pts = overview.value?.storageGrowth.points || []
  if (!pts.length) return ''
  const max = Math.max(1, ...pts.map((p) => p.cumulativeBytes))
  return pts.map((p, i) => `${(i / Math.max(1, pts.length - 1)) * 600},${115 - (p.cumulativeBytes / max) * 100}`).join(' ')
})
const storageArea = computed(() => storageLine.value ? `0,130 ${storageLine.value} 600,130` : '')

onMounted(async () => {
  await loadActiveSystems()
  const jobs: Promise<unknown>[] = []
  if (hasVideo.value) {
    if (can('video:admin:view')) {
      jobs.push(getSiteOverview().then((r) => { overview.value = r }).catch(() => {}))
      jobs.push(getStorageIntegrity().then((r) => { missingFiles.value = r.missing.length }).catch(() => {}))
    }
    if (can('video:audit:list')) {
      jobs.push(listAuditVideos({ page: 1, pageSize: 1, auditStatus: 0 })
        .then((r) => { pendingAudit.value = r.total }).catch(() => {}))
    }
  }
  if (can('system:notice:read')) {
    jobs.push(getUnreadNoticeCount().then((r) => { unread.value = r.count }).catch(() => {}))
    jobs.push(listMyNotices({ page: 1, pageSize: 5 })
      .then((r) => { notices.value = r.items }).catch(() => {}))
  }
  await Promise.allSettled(jobs)
  loading.value = false
})
</script>

<style scoped>
.workbench { overflow-y: auto; }
.wb-hero {
  position: relative; overflow: hidden; border-radius: 12px; margin-bottom: 12px;
  background: linear-gradient(115deg, var(--el-color-primary) 0%, var(--el-color-primary-light-3) 58%, var(--el-color-primary-light-5) 100%);
  color: #fff;
}
.wb-hero-glow { position: absolute; inset: 0; background: radial-gradient(circle at 82% 20%, rgba(255,255,255,.32), transparent 42%); pointer-events: none; }
.wb-hero-content { position: relative; display: flex; align-items: center; justify-content: space-between; gap: 16px; padding: 22px 26px; }
.wb-eyebrow { font-size: 11px; letter-spacing: .16em; opacity: .8; }
.wb-hero h1 { margin: 6px 0 4px; font-size: 22px; font-weight: 650; }
.wb-hero p { margin: 0 0 14px; font-size: var(--nf-font-sm); opacity: .86; }
.wb-hero-actions { display: flex; gap: 8px; }
.wb-hero-actions :deep(.el-button) { --el-button-bg-color: rgba(255,255,255,.2); --el-button-border-color: rgba(255,255,255,.38); --el-button-hover-bg-color: rgba(255,255,255,.3); --el-button-hover-border-color: rgba(255,255,255,.6); color: #fff; }
.wb-hero-actions :deep(.el-button--primary) { --el-button-bg-color: #fff; --el-button-border-color: #fff; --el-button-hover-bg-color: rgba(255,255,255,.9); --el-button-hover-border-color: #fff; color: var(--el-color-primary); }
.wb-hero-badge { position: relative; display: grid; place-items: center; width: 88px; height: 88px; flex: 0 0 88px; opacity: .92; }
.wb-hero-badge > .el-icon { font-size: 40px; }
.wb-hero-badge-ring { position: absolute; inset: 0; border: 1px solid rgba(255,255,255,.5); border-radius: 50%; box-shadow: 0 0 0 12px rgba(255,255,255,.08), 0 0 0 26px rgba(255,255,255,.05); }

.wb-stats { display: grid; grid-template-columns: repeat(auto-fit, minmax(168px, 1fr)); gap: 10px; margin-bottom: 12px; }
.wb-stat { display: flex; align-items: center; gap: 10px; min-width: 0; padding: 14px; border-radius: 10px; background: var(--nf-bg-card); }
.wb-stat-icon { display: grid; place-items: center; width: 38px; height: 38px; flex: 0 0 38px; border-radius: 9px; }
.wb-stat-body { display: flex; flex-direction: column; min-width: 0; }
.wb-stat-label { font-size: var(--nf-font-xs); color: var(--nf-text-muted); }
.wb-stat-value { font-size: 20px; line-height: 1.35; color: var(--nf-text-primary); font-variant-numeric: tabular-nums; }
.wb-stat-sub { font-size: var(--nf-font-xs); color: var(--nf-text-muted); }

.wb-grid { display: grid; grid-template-columns: minmax(0, 1.65fr) minmax(280px, 1fr); gap: 12px; margin-bottom: 12px; }
.wb-side, .wb-bottom { display: grid; gap: 12px; align-content: start; }
.wb-bottom { grid-template-columns: repeat(2, minmax(0, 1fr)); }
.wb-panel { min-width: 0; padding: 16px; border-radius: 10px; background: var(--nf-bg-card); }
.wb-panel-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 10px; margin-bottom: 14px; }
.wb-panel-head h2 { margin: 0; font-size: var(--nf-font-md); font-weight: 600; color: var(--nf-text-primary); }
.wb-panel-desc { display: block; margin-top: 3px; font-size: var(--nf-font-xs); color: var(--nf-text-muted); }
.wb-empty { display: flex; flex-direction: column; align-items: center; gap: 8px; padding: 54px 12px; color: var(--nf-text-muted); font-size: var(--nf-font-sm); }
.wb-empty-inline { padding: 26px 0; text-align: center; color: var(--nf-text-muted); font-size: var(--nf-font-sm); }

.wb-bars { display: flex; align-items: flex-end; gap: 6px; height: 200px; padding-top: 8px; }
.wb-bar-col { flex: 1; min-width: 0; height: 100%; display: flex; flex-direction: column; align-items: center; gap: 6px; }
.wb-bar-track { flex: 1; width: 100%; display: flex; align-items: flex-end; }
.wb-bar-fill { width: 100%; border-radius: 4px 4px 0 0; background: linear-gradient(180deg, var(--el-color-primary), var(--el-color-primary-light-5)); transition: height .3s ease; }
.wb-bar-col > span { font-size: 10px; color: var(--nf-text-muted); white-space: nowrap; }
.wb-tags { display: grid; gap: 12px; padding: 6px 0; }
.wb-tag-row { display: flex; align-items: center; gap: 10px; }
.wb-tag-rank { width: 16px; color: var(--nf-text-muted); font-size: var(--nf-font-xs); }
.wb-tag-name { width: 92px; flex: 0 0 92px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-size: var(--nf-font-sm); color: var(--nf-text-secondary); }
.wb-tag-track { flex: 1; height: 7px; border-radius: 99px; background: var(--nf-bg-sunken); overflow: hidden; }
.wb-tag-fill { height: 100%; border-radius: 99px; background: var(--el-color-primary); }
.wb-tag-count { width: 118px; flex: 0 0 118px; text-align: right; font-size: var(--nf-font-xs); color: var(--nf-text-muted); }
.wb-storage svg { width: 100%; height: 190px; display: block; }
.wb-storage-foot { display: flex; justify-content: space-between; gap: 8px; font-size: var(--nf-font-xs); color: var(--nf-text-muted); }

@keyframes wb-shortcut-in {
  from { opacity: 0; transform: translateY(22px) scale(.9); filter: blur(4px); }
  to { opacity: 1; transform: translateY(0) scale(1); filter: blur(0); }
}
.wb-todos { display: grid; gap: 4px; }
.wb-todo { display: flex; align-items: center; gap: 9px; width: 100%; padding: 9px 8px; border: 0; border-radius: 7px; background: transparent; color: var(--nf-text-secondary); cursor: pointer; text-align: left; }
.wb-todo:hover:not(:disabled) { background: var(--nf-bg-hover); }
.wb-todo:disabled { cursor: default; opacity: .7; }
.wb-todo-dot { width: 7px; height: 7px; border-radius: 50%; flex: 0 0 7px; }
.wb-todo-label { flex: 1; font-size: var(--nf-font-sm); }
.wb-todo strong { font-variant-numeric: tabular-nums; font-size: var(--nf-font-md); }
.wb-todo-tip { margin: 10px 2px 0; font-size: var(--nf-font-xs); color: var(--nf-text-muted); }

.wb-notice, .wb-hot { display: flex; align-items: center; gap: 9px; width: 100%; padding: 9px 2px; border: 0; background: transparent; color: var(--nf-text-secondary); cursor: pointer; text-align: left; }
.wb-notice:hover, .wb-hot:hover { color: var(--el-color-primary); }
.wb-notice-tag { flex: 0 0 auto; padding: 2px 6px; border-radius: 4px; background: var(--nf-bg-sunken); font-size: 10px; color: var(--nf-text-muted); }
.wb-notice-tag.announcement { background: var(--el-color-primary-light-9); color: var(--el-color-primary); }
.wb-notice-title, .wb-hot-title { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-size: var(--nf-font-sm); }
.wb-notice-unread { width: 6px; height: 6px; flex: 0 0 6px; border-radius: 50%; background: var(--el-color-danger); }
.wb-notice-time, .wb-hot-meta { flex: 0 0 auto; font-size: var(--nf-font-xs); color: var(--nf-text-muted); }
.wb-hot-rank { display: grid; place-items: center; width: 20px; height: 20px; flex: 0 0 20px; border-radius: 5px; background: var(--nf-bg-sunken); font-size: 11px; color: var(--nf-text-muted); }
.wb-hot-rank.top { background: var(--el-color-primary-light-9); color: var(--el-color-primary); }

@media (max-width: 1100px) {
  .wb-grid, .wb-bottom { grid-template-columns: minmax(0, 1fr); }
  .wb-hero-badge { display: none; }
}
</style>
