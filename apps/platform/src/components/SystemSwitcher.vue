<template>
  <!-- 触发按钮：九宫格启动器图标（div+CSS，与顶部工具按钮统一） -->
  <div
    class="launcher-trigger"
    role="button"
    tabindex="0"
    :title="t('系统切换')"
    :aria-label="t('系统切换')"
    @click="open"
    @keydown.enter="open"
    @keydown.space.prevent="open"
  >
    <svg class="launcher-grid" viewBox="0 0 24 24" aria-hidden="true">
      <circle cx="6" cy="6" r="2.1" />
      <circle cx="12" cy="6" r="2.1" />
      <circle cx="18" cy="6" r="2.1" />
      <circle cx="6" cy="12" r="2.1" />
      <circle cx="12" cy="12" r="2.1" />
      <circle cx="18" cy="12" r="2.1" />
      <circle cx="6" cy="18" r="2.1" />
      <circle cx="12" cy="18" r="2.1" />
      <circle cx="18" cy="18" r="2.1" />
    </svg>
  </div>

  <Teleport to="body">
    <Transition name="launch" :duration="{ enter: 460, leave: 300 }">
      <div v-if="visible" class="launcher-overlay" @click.self="close">
        <!-- 背景：漂浮光球 + 网格 -->
        <div class="launcher-bg" aria-hidden="true">
          <span class="orb orb-1"></span>
          <span class="orb orb-2"></span>
          <span class="orb orb-3"></span>
          <span class="grid-mesh"></span>
        </div>

        <div class="launcher-panel" role="dialog" aria-modal="true" :aria-label="t('系统切换')">
          <header class="launcher-head">
            <div class="launcher-title">
              <span class="title-mark"></span>
              <h2>{{ t("切换系统") }}</h2>
            </div>
            <p class="launcher-sub">{{ t("选择要进入的工作空间") }}</p>
            <button class="launcher-close" :title="t('关闭')" :aria-label="t('关闭')" @click="close">
              <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6 6 18" /></svg>
            </button>
          </header>

          <p v-if="!systems.length" class="px-1 py-10 text-center text-sm text-[var(--nf-text-muted)]">
            {{ t('暂无可用的子系统，请联系管理员在子系统管理中登记') }}
          </p>

          <section v-for="group in groups" :key="group" class="launcher-section">
            <div class="section-label">{{ t(group) }}</div>
            <div class="launcher-grid-cards">
              <button
                v-for="sys in grouped(group)"
                :key="sys.id"
                class="sys-card"
                :class="{
                  'is-current': isCurrent(sys),
                  'is-disabled': !sys.enabled,
                  'is-leaving': leavingId === sys.id,
                }"
                :style="{ '--i': orderOf(sys), '--accent': sys.accent, '--accent2': sys.accent2 }"
                :disabled="!sys.enabled"
                @mousemove="onCardMove"
                @mouseleave="onCardLeave"
                @click="onSelect(sys)"
              >
                <span class="card-glow"></span>
                <span class="card-top-line"></span>
                <span class="card-icon-wrap">
                  <span class="card-icon-ring"></span>
                  <AppIcon :name="sys.icon" :size="28" />
                </span>
                <span class="card-name">{{ t(sys.name) }}</span>
                <span class="card-desc">{{ t(sys.description) }}</span>
                <span v-if="sys.badge" class="card-badge">{{ t(sys.badge) }}</span>
                <span v-if="isCurrent(sys)" class="card-current"><i></i>{{ t("当前系统") }}</span>
              </button>
            </div>
          </section>

          <footer class="launcher-foot">
            <span><kbd>ESC</kbd>{{ t("关闭") }}</span>
            <span>{{ t("点击空白处退出") }}</span>
          </footer>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<script setup lang="ts">
import { t } from '@/locales'
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { openSubsystemInNewTab } from '@/utils/subsystem'
import AppIcon from './AppIcon.vue'
import type { SubsystemItem } from '../api'
import { useRegistryStore } from '../stores/registry'

const GROUP_ORDER = ['接入系统', '规划中'] as const

/** 主系统是平台底座，不登记在 sys_subsystem 里；切换器内置入口，供子系统返回控制台。 */
const MAIN_SYSTEM: SubsystemItem = {
  id: -1,
  code: 'main',
  name: '管理控制台',
  shortName: '控',
  description: '统一权限、组织、字典与运营管理中台',
  path: '/main/workbench',
  icon: 'house',
  accent: '#e50914',
  accent2: '#ff6a3d',
  enabled: true,
  group: '接入系统',
  badge: '主系统',
  sortNo: 0,
  captchaType: 'clickWord',
  subscribed: true,
}

const visible = ref(false)
const leavingId = ref<number | null>(null)
const systems = ref<SubsystemItem[]>([])
const cards = computed<SubsystemItem[]>(() => [MAIN_SYSTEM, ...systems.value])
const groups = computed(() => GROUP_ORDER.filter((g) => cards.value.some((s) => s.group === g)))

const grouped = (g: string): SubsystemItem[] => cards.value.filter((s) => s.group === g)
const orderOf = (s: SubsystemItem): number => cards.value.indexOf(s)

/** 用跳转地址首段判断当前系统：/main/* 属控制台，/video/* 属视频；外链不算当前。 */
const pathPrefix = (path: string): string => {
  if (!path || /^https?:\/\//i.test(path)) return ''
  return `/${path.split('/').filter(Boolean)[0] || ''}`
}
const isCurrent = (s: SubsystemItem): boolean => {
  const prefix = pathPrefix(s.path)
  return !!prefix && window.location.pathname.startsWith(prefix)
}

/** 走会话级缓存：子系统管理页写操作后已定向失效，打开切换器无需重复请求。 */
const load = async (): Promise<void> => {
  try {
    const result = await useRegistryStore().ensureActiveSubsystems()
    systems.value = result.items.filter((s) => s.enabled && !!s.path)
  } catch {
    systems.value = []
  }
}

const onKeydown = (e: KeyboardEvent): void => {
  if (e.key === 'Escape' && visible.value) close()
}
/** 平台页若从 bfcache 恢复（例如切回历史快照），组件不重新挂载，
 *  leavingId 仍是上次点击的 id，该卡片会因 .is-leaving 动画 forwards 停在 opacity:0。 */
const onPageShow = (e: PageTransitionEvent): void => {
  if (!e.persisted) return
  leavingId.value = null
  visible.value = false
  document.body.style.overflow = ''
}
onMounted(() => {
  window.addEventListener('keydown', onKeydown)
  window.addEventListener('pageshow', onPageShow)
})
onBeforeUnmount(() => {
  window.removeEventListener('keydown', onKeydown)
  window.removeEventListener('pageshow', onPageShow)
  document.body.style.overflow = ''
})

const open = (): void => {
  visible.value = true
  leavingId.value = null
  document.body.style.overflow = 'hidden'
  void load()
}
const close = (): void => {
  visible.value = false
  document.body.style.overflow = ''
}

const onCardMove = (e: MouseEvent): void => {
  const el = e.currentTarget as HTMLElement
  const rect = el.getBoundingClientRect()
  const px = (e.clientX - rect.left) / rect.width
  const py = (e.clientY - rect.top) / rect.height
  el.style.setProperty('--mx', `${px * 100}%`)
  el.style.setProperty('--my', `${py * 100}%`)
  el.style.setProperty('--rx', `${(0.5 - py) * 10}deg`)
  el.style.setProperty('--ry', `${(px - 0.5) * 10}deg`)
}
const onCardLeave = (e: MouseEvent): void => {
  const el = e.currentTarget as HTMLElement
  el.style.setProperty('--rx', '0deg')
  el.style.setProperty('--ry', '0deg')
}

const onSelect = (s: SubsystemItem): void => {
  if (!s.enabled || !s.path) return
  if (isCurrent(s)) {
    close()
    return
  }
  // 新标签打开子系统，平台页保持不变；短暂脉冲后收起浮层。
  if (!openSubsystemInNewTab(s.path)) return
  leavingId.value = s.id
  window.setTimeout(() => {
    close()
    leavingId.value = null
  }, 300)
}
</script>

<style scoped>
/* ============ 触发按钮 ============ */
.launcher-trigger {
  position: relative;
  flex: 0 0 auto;
  width: 30px;
  height: 30px;
  border-radius: 8px;
  color: var(--nf-text-secondary);
  cursor: pointer;
  user-select: none;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  transition: color 0.22s ease, background 0.22s ease, transform 0.18s ease;
}
.launcher-trigger:hover { color: var(--el-color-primary); background: var(--nf-overlay); }
.launcher-trigger:active { transform: scale(0.86); }
.launcher-trigger:focus-visible { outline: 2px solid var(--el-color-primary); outline-offset: 1px; }
.launcher-grid {
  width: 17px;
  height: 17px;
  fill: currentColor;
  transition: transform 0.5s cubic-bezier(0.34, 1.56, 0.64, 1);
}
.launcher-trigger:hover .launcher-grid { transform: rotate(90deg) scale(1.08); }

/* ============ 浮层 ============ */
.launcher-overlay {
  position: fixed;
  inset: 0;
  z-index: 4000;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px;
  overflow: hidden;
}
.launcher-overlay::before {
  content: '';
  position: absolute;
  inset: 0;
  background: color-mix(in srgb, var(--nf-bg-page) 74%, transparent);
  backdrop-filter: blur(16px) saturate(1.2);
  -webkit-backdrop-filter: blur(16px) saturate(1.2);
}

/* 背景装饰 */
.launcher-bg { position: absolute; inset: 0; overflow: hidden; pointer-events: none; }
.orb {
  position: absolute;
  border-radius: 50%;
  filter: blur(80px);
  opacity: 0.26;
}
.orb-1 { width: 440px; height: 440px; background: #e50914; top: -140px; left: 6%; animation: drift-1 15s ease-in-out infinite; }
.orb-2 { width: 380px; height: 380px; background: #7c5cff; bottom: -120px; right: 8%; animation: drift-2 18s ease-in-out infinite; }
.orb-3 { width: 300px; height: 300px; background: #10b981; top: 40%; left: 45%; animation: drift-3 20s ease-in-out infinite; }
.grid-mesh {
  position: absolute;
  inset: 0;
  background-image:
    linear-gradient(color-mix(in srgb, var(--nf-text-primary) 8%, transparent) 1px, transparent 1px),
    linear-gradient(90deg, color-mix(in srgb, var(--nf-text-primary) 8%, transparent) 1px, transparent 1px);
  background-size: 46px 46px;
  -webkit-mask-image: radial-gradient(ellipse at center, #000 15%, transparent 72%);
  mask-image: radial-gradient(ellipse at center, #000 15%, transparent 72%);
  opacity: 0.5;
}
@keyframes drift-1 { 0%, 100% { transform: translate(0, 0); } 50% { transform: translate(70px, 50px); } }
@keyframes drift-2 { 0%, 100% { transform: translate(0, 0); } 50% { transform: translate(-60px, -40px); } }
@keyframes drift-3 { 0%, 100% { transform: translate(0, 0) scale(1); } 50% { transform: translate(40px, -50px) scale(1.15); } }

/* ============ 面板 ============ */
.launcher-panel {
  position: relative;
  z-index: 1;
  width: min(780px, 100%);
  max-height: min(660px, 90vh);
  overflow: auto;
  padding: 28px 30px 20px;
  border-radius: 22px;
  border: 1px solid var(--nf-line-soft);
  background: color-mix(in srgb, var(--nf-bg-elevated) 90%, transparent);
  box-shadow: 0 40px 120px -20px var(--nf-shadow), inset 0 1px 0 rgba(255, 255, 255, 0.07);
}
.launcher-head { position: relative; margin-bottom: 24px; }
.launcher-title { display: flex; align-items: center; gap: 12px; }
.launcher-title h2 {
  margin: 0;
  font-size: var(--nf-font-2xl);
  font-weight: 700;
  letter-spacing: -0.5px;
  background: linear-gradient(100deg, var(--el-color-primary), #ff6a3d 70%);
  -webkit-background-clip: text;
  background-clip: text;
  color: transparent;
}
.title-mark {
  width: 22px;
  height: 22px;
  border-radius: 6px;
  background: linear-gradient(135deg, var(--el-color-primary), #ff6a3d);
  box-shadow: 0 0 18px -3px var(--el-color-primary);
  transform: rotate(45deg);
  animation: mark-spin 6s ease-in-out infinite;
}
@keyframes mark-spin { 0%, 100% { transform: rotate(45deg); } 50% { transform: rotate(135deg); } }
.launcher-sub { margin: 8px 0 0; color: var(--nf-text-muted); font-size: var(--nf-font-sm); }
.launcher-close {
  position: absolute;
  right: 0;
  top: 0;
  width: 30px;
  height: 30px;
  border-radius: 8px;
  border: 1px solid transparent;
  background: var(--nf-overlay-soft);
  color: var(--nf-text-secondary);
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  transition: all 0.2s ease;
}
.launcher-close:hover { color: var(--el-color-primary); border-color: var(--nf-line-soft); transform: rotate(90deg); }
.launcher-close svg { width: 15px; height: 15px; fill: none; stroke: currentColor; stroke-width: 1.8; stroke-linecap: round; }

/* ============ 分组与卡片 ============ */
.launcher-section { margin-bottom: 22px; }
.section-label {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 12px;
  font-size: var(--nf-font-xs);
  letter-spacing: 2px;
  color: var(--nf-text-muted);
}
.section-label::after { content: ''; flex: 1; height: 1px; background: var(--nf-line-soft); }
.launcher-grid-cards {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(210px, 1fr));
  gap: 14px;
}

.sys-card {
  position: relative;
  isolation: isolate;
  min-height: 156px;
  padding: 18px 16px 16px;
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 6px;
  text-align: left;
  border-radius: 15px;
  cursor: pointer;
  border: 1px solid var(--nf-line-soft);
  background: color-mix(in srgb, var(--nf-bg-card) 94%, transparent);
  overflow: hidden;
  transform: perspective(700px) rotateX(var(--rx, 0deg)) rotateY(var(--ry, 0deg)) translateY(0);
  transition: transform 0.25s ease, border-color 0.25s ease, box-shadow 0.25s ease;
  animation: card-in 0.6s cubic-bezier(0.2, 0.9, 0.25, 1.12) both;
  animation-delay: calc(var(--i) * 75ms + 90ms);
}
@keyframes card-in {
  from { opacity: 0; transform: translateY(26px) scale(0.9); filter: blur(4px); }
  to { opacity: 1; transform: translateY(0) scale(1); filter: blur(0); }
}
.sys-card:hover {
  transform: perspective(700px) rotateX(var(--rx, 0deg)) rotateY(var(--ry, 0deg)) translateY(-6px);
  border-color: color-mix(in srgb, var(--accent) 55%, transparent);
  box-shadow: 0 18px 42px -12px color-mix(in srgb, var(--accent) 45%, transparent);
}
.card-glow {
  position: absolute;
  inset: -45%;
  z-index: -1;
  background: radial-gradient(280px circle at var(--mx, 50%) var(--my, 0%), color-mix(in srgb, var(--accent) 32%, transparent), transparent 62%);
  opacity: 0;
  transition: opacity 0.3s ease;
}
.sys-card:hover .card-glow { opacity: 1; }
.card-top-line {
  position: absolute;
  top: 0;
  left: 16px;
  right: 16px;
  height: 2px;
  background: linear-gradient(90deg, var(--accent), var(--accent2), transparent);
  transform: scaleX(0);
  transform-origin: left;
  transition: transform 0.4s ease;
}
.sys-card:hover .card-top-line { transform: scaleX(1); }
.card-icon-wrap {
  position: relative;
  width: 52px;
  height: 52px;
  border-radius: 14px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  color: #fff;
  margin-bottom: 6px;
  background: linear-gradient(135deg, var(--accent), var(--accent2));
  box-shadow: 0 8px 20px -6px color-mix(in srgb, var(--accent) 70%, transparent);
}
.card-icon-ring {
  position: absolute;
  inset: -5px;
  border-radius: 18px;
  border: 1px solid color-mix(in srgb, var(--accent) 45%, transparent);
  animation: icon-breathe 3s ease-in-out infinite;
}
@keyframes icon-breathe { 0%, 100% { transform: scale(1); opacity: 0.7; } 50% { transform: scale(1.08); opacity: 0.2; } }
.sys-card:hover .card-icon-wrap svg { animation: icon-pop 0.55s cubic-bezier(0.34, 1.56, 0.64, 1); }
@keyframes icon-pop { 0% { transform: scale(1) rotate(0); } 50% { transform: scale(1.22) rotate(-8deg); } 100% { transform: scale(1) rotate(0); } }
.card-name { font-size: var(--nf-font-lg); font-weight: 600; color: var(--nf-text-primary); }
.card-desc { font-size: var(--nf-font-xs); color: var(--nf-text-muted); line-height: 1.5; }
.card-badge {
  position: absolute;
  top: 12px;
  right: 12px;
  font-size: 10px;
  padding: 2px 8px;
  border-radius: 20px;
  background: color-mix(in srgb, var(--accent) 16%, transparent);
  color: var(--accent);
  border: 1px solid color-mix(in srgb, var(--accent) 32%, transparent);
}
.card-current {
  position: absolute;
  bottom: 14px;
  right: 14px;
  font-size: 10px;
  color: var(--nf-text-muted);
  display: inline-flex;
  align-items: center;
  gap: 5px;
}
.card-current i {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--nf-green);
  box-shadow: 0 0 8px var(--nf-green);
  animation: dot-pulse 1.8s ease-in-out infinite;
}
@keyframes dot-pulse { 0%, 100% { opacity: 1; } 50% { opacity: 0.35; } }
.sys-card.is-current { border-color: color-mix(in srgb, var(--accent) 45%, transparent); }
.sys-card.is-disabled { opacity: 0.48; cursor: not-allowed; filter: grayscale(0.5); }
.sys-card.is-disabled:hover {
  transform: perspective(700px) rotateX(0) rotateY(0) translateY(0);
  box-shadow: none;
  border-color: var(--nf-line-soft);
}
.sys-card.is-disabled .card-icon-wrap { background: linear-gradient(135deg, #6b7280, #4b5563); box-shadow: none; }
.sys-card.is-disabled .card-icon-ring { display: none; }
.sys-card.is-leaving { animation: card-launch 0.3s ease forwards; }
@keyframes card-launch { to { transform: scale(1.14); opacity: 0; filter: brightness(2.2); } }

/* ============ 底部 ============ */
.launcher-foot {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-top: 6px;
  padding-top: 14px;
  border-top: 1px solid var(--nf-line-soft);
  font-size: var(--nf-font-xs);
  color: var(--nf-text-muted);
}
.launcher-foot kbd {
  padding: 2px 6px;
  border-radius: 5px;
  font-family: inherit;
  background: var(--nf-overlay);
  border: 1px solid var(--nf-line-soft);
}

/* ============ 浮层进出动画 ============ */
.launch-enter-active, .launch-leave-active { transition: opacity 0.28s ease; }
.launch-enter-from, .launch-leave-to { opacity: 0; }
.launch-enter-active .launcher-panel { animation: panel-in 0.42s cubic-bezier(0.2, 0.9, 0.25, 1.1) both; }
.launch-leave-active .launcher-panel { animation: panel-out 0.2s ease both; }
@keyframes panel-in {
  from { opacity: 0; transform: translateY(20px) scale(0.94); filter: blur(6px); }
  to { opacity: 1; transform: translateY(0) scale(1); filter: blur(0); }
}
@keyframes panel-out { from { opacity: 1; transform: scale(1); } to { opacity: 0; transform: scale(0.96); } }

@media (prefers-reduced-motion: reduce) {
  .title-mark, .orb, .card-icon-ring, .card-current i { animation: none; }
  .sys-card, .launch-enter-active .launcher-panel, .launch-leave-active .launcher-panel { animation: none; }
  .launcher-grid, .sys-card { transition: none; }
}
</style>
