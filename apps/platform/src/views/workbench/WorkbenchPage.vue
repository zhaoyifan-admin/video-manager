<template>
  <div v-loading="loading" class="console-page workbench">
    <!-- 欢迎横幅（固定展示，不参与组件自定义） -->
    <section class="wb-hero">
      <div class="wb-hero-glow" />
      <div class="wb-hero-content">
        <div class="wb-hero-text">
          <span class="wb-eyebrow">VIDEO MANAGER · CONSOLE</span>
          <h1>{{ greeting }}，{{ user?.username || t('用户') }}</h1>
          <p>{{ today }} · {{ weekday }} · 今天也把内容打理得井井有条</p>
          <div class="wb-hero-actions flex flex-wrap">
            <el-dropdown trigger="click" @command="addWidget">
              <el-button type="primary">
                <el-icon><Plus /></el-icon><span>{{ t("添加组件") }}</span>
              </el-button>
              <template #dropdown>
                <el-dropdown-menu>
                  <el-dropdown-item v-if="!hiddenWidgets.length" disabled>{{ t('所有组件均已展示') }}</el-dropdown-item>
                  <el-dropdown-item v-for="w in hiddenWidgets" :key="w.key" :command="w.key">
                    {{ widgetMeta(w.key)?.title || w.key }}
                  </el-dropdown-item>
                  <el-dropdown-item divided command="__customizer">{{ t('自定义面板…') }}</el-dropdown-item>
                </el-dropdown-menu>
              </template>
            </el-dropdown>
            <el-button @click="openCustomizer">
              <el-icon><Setting /></el-icon><span>{{ t("自定义面板") }}</span></el-button>
          </div>
        </div>
        <div class="wb-hero-badge">
          <div class="wb-hero-badge-ring" />
          <el-icon><DataAnalysis /></el-icon>
        </div>
      </div>
    </section>

    <!-- 组件流：显隐与顺序由用户布局驱动（按账号持久化），视频类组件在子系统停用时自动隐藏 -->
    <div class="wb-stream">
      <!-- 数据速览 -->
      <div v-if="widgetOn('statCards')" :ref="(el) => setWidgetEl('statCards', el)"
           class="wb-stats" :style="widgetStyle('statCards')"
           :draggable="dragKey === 'statCards'"
           @dragstart="onDragStart('statCards', $event)" @dragover.prevent @drop="onDrop('statCards', $event)" @dragend="dragKey = ''">
        <div class="wb-stats-head">
          <h2>{{ t('数据速览') }}</h2>
          <div class="wb-panel-ops" @mousedown.stop>
            <span class="wb-drag" :title="t('拖拽调整顺序')" @mousedown="dragKey = 'statCards'"><el-icon><Rank /></el-icon></span>
            <span class="wb-op" :title="t('刷新')" @click="refreshWidget('statCards')">
              <el-icon :class="{ spinning: refreshing['statCards'] }"><Refresh /></el-icon>
            </span>
            <el-dropdown trigger="click" popper-class="wb-widget-popper">
              <span class="wb-op" :title="t('配置组件')"><el-icon><MoreFilled /></el-icon></span>
              <template #dropdown>
                <div class="wb-menu">
                  <div class="wb-menu-label">{{ t('占位') }}</div>
                  <div class="wb-menu-seg">
                    <span :class="{ on: effectiveSpan('statCards') === 1 }" @click="setSpan('statCards', 1)">{{ t('半宽') }}</span>
                    <span :class="{ on: effectiveSpan('statCards') === 2 }" @click="setSpan('statCards', 2)">{{ t('整行') }}</span>
                  </div>
                  <div class="wb-menu-label">{{ t('组件颜色') }}</div>
                  <div class="wb-menu-colors">
                    <span v-for="c in WIDGET_COLORS" :key="c" class="wb-color-dot" :class="{ on: colorOf('statCards') === c }" :style="{ background: c || 'var(--nf-bg-card)' }" @click="setColor('statCards', c)" />
                  </div>
                  <div class="wb-menu-remove" @click="removeWidget('statCards')">{{ t('移除组件') }}</div>
                </div>
              </template>
            </el-dropdown>
          </div>
        </div>
        <div class="wb-stats-grid">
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
      </div>

      <!-- 运营概览（视频子系统） -->
      <section v-if="widgetOn('trendOverview')" :ref="(el) => setWidgetEl('trendOverview', el)"
               class="wb-panel" :style="widgetStyle('trendOverview')"
               :draggable="dragKey === 'trendOverview'"
               @dragstart="onDragStart('trendOverview', $event)" @dragover.prevent @drop="onDrop('trendOverview', $event)" @dragend="dragKey = ''">
        <div class="wb-panel-head">
          <div>
            <h2>{{ t("运营概览") }}</h2>
            <span class="wb-panel-desc">{{ chartHint }}</span>
          </div>
          <div class="wb-panel-side">
            <el-radio-group v-model="chart" size="small">
              <el-radio-button value="views">{{ t("观看趋势") }}</el-radio-button>
              <el-radio-button value="tags">{{ t("热门标签") }}</el-radio-button>
              <el-radio-button value="storage">{{ t("存储增长") }}</el-radio-button>
            </el-radio-group>
            <div class="wb-panel-ops" @mousedown.stop>
              <span class="wb-drag" :title="t('拖拽调整顺序')" @mousedown="dragKey = 'trendOverview'"><el-icon><Rank /></el-icon></span>
              <span class="wb-op" :title="t('刷新')" @click="refreshWidget('trendOverview')">
                <el-icon :class="{ spinning: refreshing['trendOverview'] }"><Refresh /></el-icon>
              </span>
              <el-dropdown trigger="click" popper-class="wb-widget-popper">
                <span class="wb-op" :title="t('配置组件')"><el-icon><MoreFilled /></el-icon></span>
                <template #dropdown>
                  <div class="wb-menu">
                    <div class="wb-menu-label">{{ t('占位') }}</div>
                    <div class="wb-menu-seg">
                      <span :class="{ on: effectiveSpan('trendOverview') === 1 }" @click="setSpan('trendOverview', 1)">{{ t('半宽') }}</span>
                      <span :class="{ on: effectiveSpan('trendOverview') === 2 }" @click="setSpan('trendOverview', 2)">{{ t('整行') }}</span>
                    </div>
                    <div class="wb-menu-label">{{ t('组件颜色') }}</div>
                    <div class="wb-menu-colors">
                      <span v-for="c in WIDGET_COLORS" :key="c" class="wb-color-dot" :class="{ on: colorOf('trendOverview') === c }" :style="{ background: c || 'var(--nf-bg-card)' }" @click="setColor('trendOverview', c)" />
                    </div>
                    <div class="wb-menu-remove" @click="removeWidget('trendOverview')">{{ t('移除组件') }}</div>
                  </div>
                </template>
              </el-dropdown>
            </div>
          </div>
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

      <!-- 系统入口（公用组件：按登记表展示已启用子系统） -->
      <section v-if="widgetOn('systemEntries')" :ref="(el) => setWidgetEl('systemEntries', el)"
               class="wb-panel" :style="widgetStyle('systemEntries')"
               :draggable="dragKey === 'systemEntries'"
               @dragstart="onDragStart('systemEntries', $event)" @dragover.prevent @drop="onDrop('systemEntries', $event)" @dragend="dragKey = ''">
        <div class="wb-panel-head">
          <div><h2>{{ t("系统入口") }}</h2><span class="wb-panel-desc">{{ t("按登记表展示已启用的子系统，点击进入") }}</span></div>
          <div class="wb-panel-ops" @mousedown.stop>
            <span class="wb-drag" :title="t('拖拽调整顺序')" @mousedown="dragKey = 'systemEntries'"><el-icon><Rank /></el-icon></span>
            <span class="wb-op" :title="t('刷新')" @click="refreshWidget('systemEntries')">
              <el-icon :class="{ spinning: refreshing['systemEntries'] }"><Refresh /></el-icon>
            </span>
            <el-dropdown trigger="click" popper-class="wb-widget-popper">
              <span class="wb-op" :title="t('配置组件')"><el-icon><MoreFilled /></el-icon></span>
              <template #dropdown>
                <div class="wb-menu">
                  <div class="wb-menu-label">{{ t('占位') }}</div>
                  <div class="wb-menu-seg">
                    <span :class="{ on: effectiveSpan('systemEntries') === 1 }" @click="setSpan('systemEntries', 1)">{{ t('半宽') }}</span>
                    <span :class="{ on: effectiveSpan('systemEntries') === 2 }" @click="setSpan('systemEntries', 2)">{{ t('整行') }}</span>
                  </div>
                  <div class="wb-menu-label">{{ t('组件颜色') }}</div>
                  <div class="wb-menu-colors">
                    <span v-for="c in WIDGET_COLORS" :key="c" class="wb-color-dot" :class="{ on: colorOf('systemEntries') === c }" :style="{ background: c || 'var(--nf-bg-card)' }" @click="setColor('systemEntries', c)" />
                  </div>
                  <div class="wb-menu-remove" @click="removeWidget('systemEntries')">{{ t('移除组件') }}</div>
                </div>
              </template>
            </el-dropdown>
          </div>
        </div>
        <div class="wb-system-grid">
          <button v-for="s in activeSystems" :key="s.code" class="wb-system-card" @click="openSubsystem(s)">
            <span v-if="isCurrentSubsystem(s)" class="wb-system-tag">{{ t('当前系统') }}</span>
            <span class="wb-system-icon" :style="{ background: `linear-gradient(135deg, ${s.accent || '#6366f1'}, ${s.accent2 || '#a5b4fc'})` }">
              <AppIcon :name="s.icon || 'Menu'" :size="20" />
            </span>
            <span class="wb-system-name">{{ localizedMenu(s.shortName || s.name, s.i18n?.shortName, locale.locale) }}</span>
            <span class="wb-system-full">{{ s.name }}</span>
            <span class="wb-system-enter">{{ t('点击进入') }}<el-icon><ArrowRight /></el-icon></span>
          </button>
        </div>
      </section>

      <!-- 快捷入口 -->
      <section v-if="widgetOn('quickEntries')" :ref="(el) => setWidgetEl('quickEntries', el)"
               class="wb-panel" :style="widgetStyle('quickEntries')"
               :draggable="dragKey === 'quickEntries'"
               @dragstart="onDragStart('quickEntries', $event)" @dragover.prevent @drop="onDrop('quickEntries', $event)" @dragend="dragKey = ''">
        <div class="wb-panel-head">
          <div><h2>{{ t("快捷入口") }}</h2><span class="wb-panel-desc">{{ t("常用功能，一键直达") }}</span></div>
          <div class="wb-panel-ops" @mousedown.stop>
            <span class="wb-drag" :title="t('拖拽调整顺序')" @mousedown="dragKey = 'quickEntries'"><el-icon><Rank /></el-icon></span>
            <span class="wb-op" :title="t('刷新')" @click="refreshWidget('quickEntries')">
              <el-icon :class="{ spinning: refreshing['quickEntries'] }"><Refresh /></el-icon>
            </span>
            <el-dropdown trigger="click" popper-class="wb-widget-popper">
              <span class="wb-op" :title="t('配置组件')"><el-icon><MoreFilled /></el-icon></span>
              <template #dropdown>
                <div class="wb-menu">
                  <div class="wb-menu-label">{{ t('占位') }}</div>
                  <div class="wb-menu-seg">
                    <span :class="{ on: effectiveSpan('quickEntries') === 1 }" @click="setSpan('quickEntries', 1)">{{ t('半宽') }}</span>
                    <span :class="{ on: effectiveSpan('quickEntries') === 2 }" @click="setSpan('quickEntries', 2)">{{ t('整行') }}</span>
                  </div>
                  <div class="wb-menu-label">{{ t('组件颜色') }}</div>
                  <div class="wb-menu-colors">
                    <span v-for="c in WIDGET_COLORS" :key="c" class="wb-color-dot" :class="{ on: colorOf('quickEntries') === c }" :style="{ background: c || 'var(--nf-bg-card)' }" @click="setColor('quickEntries', c)" />
                  </div>
                  <div class="wb-menu-remove" @click="removeWidget('quickEntries')">{{ t('移除组件') }}</div>
                </div>
              </template>
            </el-dropdown>
          </div>
        </div>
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

      <!-- 待办事项 -->
      <section v-if="widgetOn('todoItems')" :ref="(el) => setWidgetEl('todoItems', el)"
               class="wb-panel" :style="widgetStyle('todoItems')"
               :draggable="dragKey === 'todoItems'"
               @dragstart="onDragStart('todoItems', $event)" @dragover.prevent @drop="onDrop('todoItems', $event)" @dragend="dragKey = ''">
        <div class="wb-panel-head">
          <div><h2>{{ t("待办事项") }}</h2><span class="wb-panel-desc">{{ t("需要处理的工作") }}</span></div>
          <div class="wb-panel-ops" @mousedown.stop>
            <span class="wb-drag" :title="t('拖拽调整顺序')" @mousedown="dragKey = 'todoItems'"><el-icon><Rank /></el-icon></span>
            <span class="wb-op" :title="t('刷新')" @click="refreshWidget('todoItems')">
              <el-icon :class="{ spinning: refreshing['todoItems'] }"><Refresh /></el-icon>
            </span>
            <el-dropdown trigger="click" popper-class="wb-widget-popper">
              <span class="wb-op" :title="t('配置组件')"><el-icon><MoreFilled /></el-icon></span>
              <template #dropdown>
                <div class="wb-menu">
                  <div class="wb-menu-label">{{ t('占位') }}</div>
                  <div class="wb-menu-seg">
                    <span :class="{ on: effectiveSpan('todoItems') === 1 }" @click="setSpan('todoItems', 1)">{{ t('半宽') }}</span>
                    <span :class="{ on: effectiveSpan('todoItems') === 2 }" @click="setSpan('todoItems', 2)">{{ t('整行') }}</span>
                  </div>
                  <div class="wb-menu-label">{{ t('组件颜色') }}</div>
                  <div class="wb-menu-colors">
                    <span v-for="c in WIDGET_COLORS" :key="c" class="wb-color-dot" :class="{ on: colorOf('todoItems') === c }" :style="{ background: c || 'var(--nf-bg-card)' }" @click="setColor('todoItems', c)" />
                  </div>
                  <div class="wb-menu-remove" @click="removeWidget('todoItems')">{{ t('移除组件') }}</div>
                </div>
              </template>
            </el-dropdown>
          </div>
        </div>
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

      <!-- 通知公告 -->
      <section v-if="widgetOn('noticeBoard')" :ref="(el) => setWidgetEl('noticeBoard', el)"
               class="wb-panel" :style="widgetStyle('noticeBoard')"
               :draggable="dragKey === 'noticeBoard'"
               @dragstart="onDragStart('noticeBoard', $event)" @dragover.prevent @drop="onDrop('noticeBoard', $event)" @dragend="dragKey = ''">
        <div class="wb-panel-head">
          <div><h2>{{ t("通知公告") }}</h2><span class="wb-panel-desc">{{ t("最新 5 条，点击查看全部") }}</span></div>
          <div class="wb-panel-side">
            <el-button link type="primary" @click="go('/main/notices')">{{ t("查看全部") }}<el-icon><ArrowRight /></el-icon></el-button>
            <div class="wb-panel-ops" @mousedown.stop>
              <span class="wb-drag" :title="t('拖拽调整顺序')" @mousedown="dragKey = 'noticeBoard'"><el-icon><Rank /></el-icon></span>
              <span class="wb-op" :title="t('刷新')" @click="refreshWidget('noticeBoard')">
                <el-icon :class="{ spinning: refreshing['noticeBoard'] }"><Refresh /></el-icon>
              </span>
              <el-dropdown trigger="click" popper-class="wb-widget-popper">
                <span class="wb-op" :title="t('配置组件')"><el-icon><MoreFilled /></el-icon></span>
                <template #dropdown>
                  <div class="wb-menu">
                    <div class="wb-menu-label">{{ t('占位') }}</div>
                    <div class="wb-menu-seg">
                      <span :class="{ on: effectiveSpan('noticeBoard') === 1 }" @click="setSpan('noticeBoard', 1)">{{ t('半宽') }}</span>
                      <span :class="{ on: effectiveSpan('noticeBoard') === 2 }" @click="setSpan('noticeBoard', 2)">{{ t('整行') }}</span>
                    </div>
                    <div class="wb-menu-label">{{ t('组件颜色') }}</div>
                    <div class="wb-menu-colors">
                      <span v-for="c in WIDGET_COLORS" :key="c" class="wb-color-dot" :class="{ on: colorOf('noticeBoard') === c }" :style="{ background: c || 'var(--nf-bg-card)' }" @click="setColor('noticeBoard', c)" />
                    </div>
                    <div class="wb-menu-remove" @click="removeWidget('noticeBoard')">{{ t('移除组件') }}</div>
                  </div>
                </template>
              </el-dropdown>
            </div>
          </div>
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

      <!-- 热门影片（视频子系统） -->
      <section v-if="widgetOn('hotVideos')" :ref="(el) => setWidgetEl('hotVideos', el)"
               class="wb-panel" :style="widgetStyle('hotVideos')"
               :draggable="dragKey === 'hotVideos'"
               @dragstart="onDragStart('hotVideos', $event)" @dragover.prevent @drop="onDrop('hotVideos', $event)" @dragend="dragKey = ''">
        <div class="wb-panel-head">
          <div><h2>{{ t("热门影片") }}</h2><span class="wb-panel-desc">{{ t("按播放与收藏综合排序") }}</span></div>
          <div class="wb-panel-ops" @mousedown.stop>
            <span class="wb-drag" :title="t('拖拽调整顺序')" @mousedown="dragKey = 'hotVideos'"><el-icon><Rank /></el-icon></span>
            <span class="wb-op" :title="t('刷新')" @click="refreshWidget('hotVideos')">
              <el-icon :class="{ spinning: refreshing['hotVideos'] }"><Refresh /></el-icon>
            </span>
            <el-dropdown trigger="click" popper-class="wb-widget-popper">
              <span class="wb-op" :title="t('配置组件')"><el-icon><MoreFilled /></el-icon></span>
              <template #dropdown>
                <div class="wb-menu">
                  <div class="wb-menu-label">{{ t('占位') }}</div>
                  <div class="wb-menu-seg">
                    <span :class="{ on: effectiveSpan('hotVideos') === 1 }" @click="setSpan('hotVideos', 1)">{{ t('半宽') }}</span>
                    <span :class="{ on: effectiveSpan('hotVideos') === 2 }" @click="setSpan('hotVideos', 2)">{{ t('整行') }}</span>
                  </div>
                  <div class="wb-menu-label">{{ t('组件颜色') }}</div>
                  <div class="wb-menu-colors">
                    <span v-for="c in WIDGET_COLORS" :key="c" class="wb-color-dot" :class="{ on: colorOf('hotVideos') === c }" :style="{ background: c || 'var(--nf-bg-card)' }" @click="setColor('hotVideos', c)" />
                  </div>
                  <div class="wb-menu-remove" @click="removeWidget('hotVideos')">{{ t('移除组件') }}</div>
                </div>
              </template>
            </el-dropdown>
          </div>
        </div>
        <div v-if="!overview?.hot.length" class="wb-empty-inline">{{ t("暂无影片数据") }}</div>
        <button v-for="(v, i) in overview?.hot || []" :key="v.id" class="wb-hot" @click="go('/main/video-mgmt/site')">
          <span class="wb-hot-rank" :class="{ top: i < 3 }">{{ i + 1 }}</span>
          <span class="wb-hot-title" :title="v.title">{{ v.title }}</span>
          <span class="wb-hot-meta">{{ v.viewCount }} 播放 · {{ v.favoriteCount }} 收藏</span>
        </button>
      </section>
    </div>

    <!-- 自定义面板：组件显隐 + 顺序，按账号持久化到后端 -->
    <el-drawer v-model="customizerOpen" :title="t('自定义面板')" size="440px">
      <p class="wb-cust-tip">{{ t('开关控制组件显隐，箭头调整顺序，「占位」切换半宽 / 整行；保存后按账号持久化，下次登录仍然生效。视频子系统停用时，相关组件自动隐藏。') }}</p>
      <div v-for="(w, i) in draftWidgets" :key="w.key" class="wb-cust-row">
        <div class="wb-cust-info">
          <div class="wb-cust-name">
            {{ widgetMeta(w.key)?.title || w.key }}
            <el-tag v-if="widgetMeta(w.key)?.requiresVideo && !hasVideo" size="small" type="info">
              {{ t('视频停用时自动隐藏') }}
            </el-tag>
          </div>
          <div class="wb-cust-desc">{{ widgetMeta(w.key)?.desc }}</div>
        </div>
        <div class="wb-cust-ops">
          <el-radio-group v-model="w.span" size="small" class="wb-cust-span">
            <el-radio-button :value="1">{{ t('半宽') }}</el-radio-button>
            <el-radio-button :value="2">{{ t('整行') }}</el-radio-button>
          </el-radio-group>
          <el-button-group>
            <el-button size="small" :disabled="i === 0" @click="moveWidget(i, -1)">
              <el-icon><ArrowUp /></el-icon>
            </el-button>
            <el-button size="small" :disabled="i === draftWidgets.length - 1" @click="moveWidget(i, 1)">
              <el-icon><ArrowDown /></el-icon>
            </el-button>
          </el-button-group>
          <el-switch v-model="w.enabled" />
        </div>
      </div>
      <template #footer>
        <el-button @click="resetLayout">{{ t("重置默认") }}</el-button>
        <el-button type="primary" :loading="savingLayout" @click="saveLayout">{{ t("保存") }}</el-button>
      </template>
    </el-drawer>
  </div>
</template>

<script setup lang="ts">
import { localizedMenu, t } from '@/locales'
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { ArrowDown, ArrowRight, ArrowUp, DataAnalysis, MoreFilled, Plus, Rank, Refresh, Setting } from '@element-plus/icons-vue'
import type { MenuNode } from '@video-manager/shared'
import AppIcon from '../../components/AppIcon.vue'
import {
  getMyPreferences, getSiteOverview, getStorageIntegrity,
  listActiveSubsystems, listAuditVideos, listMyNotices, saveMyPreferences,
  type MyNoticeItem, type SiteOverview, type SubsystemItem, type WorkbenchWidgetState,
} from '../../api'
import { useAuthStore } from '../../stores/auth'
import { useLocaleStore } from '../../stores/locale'
import { useNoticeStore } from '../../stores/notices'
import { can } from '../../utils/permission'
import { openSubsystemInNewTab } from '@/utils/subsystem'

const router = useRouter()
const auth = useAuthStore()
const locale = useLocaleStore()
// 未读数统一走全局 notice store：顶栏角标/通知中心/工作台三处共用一次拉取
const noticeStore = useNoticeStore()
const user = computed(() => auth.user)
const loading = ref(true)
const overview = ref<SiteOverview | null>(null)
const notices = ref<MyNoticeItem[]>([])
const unread = computed(() => noticeStore.unread)
const pendingAudit = ref<number | null>(null)
const missingFiles = ref<number | null>(null)
const chart = ref<'views' | 'tags' | 'storage'>('views')

// 子系统入口与运营信息统一由登记表驱动：未启用的系统不展示入口，也不展示其运营数据。
const subsystems = ref<SubsystemItem[]>([])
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

// ===== 工作台组件布局：注册表驱动，显隐与顺序按账号持久化 =====

type WidgetKey =
  | 'statCards' | 'trendOverview' | 'quickEntries' | 'todoItems'
  | 'systemEntries' | 'noticeBoard' | 'hotVideos'

interface WidgetDef {
  key: WidgetKey
  title: string
  desc: string
  /** 流内栅格跨度：2 = 整行，1 = 半行 */
  span: 1 | 2
  /** 视频子系统停用时自动隐藏 */
  requiresVideo?: boolean
}

const WIDGET_DEFS: WidgetDef[] = [
  { key: 'statCards', title: t('数据速览'), desc: t('影片 / 用户 / 待审核等核心指标'), span: 2 },
  { key: 'trendOverview', title: t('运营概览'), desc: t('观看趋势 / 热门标签 / 存储增长'), span: 2, requiresVideo: true },
  { key: 'quickEntries', title: t('快捷入口'), desc: t('常用功能，一键直达'), span: 1 },
  { key: 'todoItems', title: t('待办事项'), desc: t('按权限范围统计待处理量'), span: 1 },
  { key: 'systemEntries', title: t('系统入口'), desc: t('已登记子系统的统一入口卡片'), span: 2 },
  { key: 'noticeBoard', title: t('通知公告'), desc: t('最新 5 条通知与公告'), span: 1 },
  { key: 'hotVideos', title: t('热门影片'), desc: t('按播放与收藏综合排序'), span: 1, requiresVideo: true },
]

const DEFAULT_WIDGET_LAYOUT: WorkbenchWidgetState[] =
  WIDGET_DEFS.map((d) => ({ key: d.key, enabled: true, span: d.span, color: '' }))

const widgetLayout = ref<WorkbenchWidgetState[]>([...DEFAULT_WIDGET_LAYOUT])

const widgetMeta = (key: string): WidgetDef | undefined =>
  WIDGET_DEFS.find((d) => d.key === key)

/** 组件是否渲染：开关开启且满足依赖（视频类组件随子系统停用自动隐藏） */
const widgetOn = (key: WidgetKey): boolean => {
  const state = widgetLayout.value.find((w) => w.key === key)
  const meta = widgetMeta(key)
  if (!state?.enabled || !meta) return false
  return !(meta.requiresVideo && !hasVideo.value)
}

/** 有效占位：用户设置优先（1=半宽 / 2=整行），未设置回落注册表默认 */
const effectiveSpan = (key: WidgetKey): 1 | 2 => {
  const span = widgetLayout.value.find((w) => w.key === key)?.span
  if (span === 1 || span === 2) return span
  return widgetMeta(key)?.span ?? 1
}

// ===== 伪瀑布流布局：grid-auto-rows 细粒度行 + 实测高度换算行跨度 =====
// 常规 grid 行轨道取整行最高项，矮组件下方留大片空白（masonry 缺口）；
// 这里把行轨道切成 8px 细行，按每个组件实测高度换算 grid-row: span N，
// 配合 dense 回填让后续组件补进空隙，占位（半宽/整行）仍由用户数据驱动。
// 间距一致性：ceil 取整的余量（0~20px）默认落在格子内部下方，叠加 12px 间距
// 会让模块间距在 12~32px 浮动；用 min-height 撑满跨度区域把余量收进卡片，
// 模块外间距即恒等于网格 gap。min-height 不影响内容增长（RO 可重算），
// 且 rows*20-12 是 span 公式的不动点，不会触发观测循环。
const GRID_ROW_PX = 8
const GRID_GAP_PX = 12

const rowSpans = ref<Record<string, number>>({})

const widgetStyle = (key: WidgetKey): Record<string, string> => {
  const order = widgetLayout.value.findIndex((w) => w.key === key) + 1
  const rows = rowSpans.value[key]
  const style: Record<string, string> = {
    order: String(order || 99),
    gridColumn: effectiveSpan(key) === 2 ? '1 / -1' : 'span 1',
    gridRow: rows ? `span ${rows}` : 'span 8',
  }
  if (rows) style.minHeight = `${rows * (GRID_ROW_PX + GRID_GAP_PX) - GRID_GAP_PX}px`
  const color = colorOf(key)
  if (color) style.borderTop = `3px solid ${color}`
  return style
}

/** Gitee 式组件色板：'' = 默认（无色条） */
const WIDGET_COLORS = ['', '#f25d5d', '#e6832c', '#d9b414', '#22a06b', '#3b82f6', '#8b5cf6', '#9ca3af']

const colorOf = (key: WidgetKey): string =>
  widgetLayout.value.find((w) => w.key === key)?.color || ''

const widgetEls = new Map<string, HTMLElement>()
let resizeObserver: ResizeObserver | null = null

const ensureResizeObserver = (): ResizeObserver => {
  if (!resizeObserver) {
    resizeObserver = new ResizeObserver((entries) => {
      const next = { ...rowSpans.value }
      let changed = false
      for (const entry of entries) {
        const el = entry.target as HTMLElement
        const key = el.dataset.widgetKey
        if (!key) continue
        const rows = Math.max(1, Math.ceil((el.offsetHeight + GRID_GAP_PX) / (GRID_ROW_PX + GRID_GAP_PX)))
        if (next[key] !== rows) { next[key] = rows; changed = true }
      }
      if (changed) rowSpans.value = next
    })
  }
  return resizeObserver
}

/** 模板函数式 ref：挂载时开始观测、卸载时停止，高度变化自动重算行跨度 */
const setWidgetEl = (key: string, el: unknown): void => {
  const current = widgetEls.get(key)
  if (current && current !== el) resizeObserver?.unobserve(current)
  if (el instanceof HTMLElement) {
    el.dataset.widgetKey = key
    widgetEls.set(key, el)
    ensureResizeObserver().observe(el)
  } else {
    widgetEls.delete(key)
    rowSpans.value = { ...rowSpans.value, [key]: 0 }
  }
}

onBeforeUnmount(() => {
  resizeObserver?.disconnect()
  resizeObserver = null
})

const customizerOpen = ref(false)
const draftWidgets = ref<WorkbenchWidgetState[]>([])
const savingLayout = ref(false)

const openCustomizer = (): void => {
  draftWidgets.value = widgetLayout.value.map((w) => ({ ...w }))
  customizerOpen.value = true
}

const moveWidget = (index: number, delta: number): void => {
  const target = index + delta
  const list = draftWidgets.value
  if (target < 0 || target >= list.length) return
  ;[list[index], list[target]] = [list[target], list[index]]
}

/** 后端数据归一化：未知 key 丢弃、非法占位回落注册表默认，缺失的新组件默认开启补齐 */
const normalizeLayout = (raw: unknown): WorkbenchWidgetState[] => {
  const list = Array.isArray(raw) ? raw : []
  const known = list
    .filter((w): w is WorkbenchWidgetState =>
      Boolean(w && typeof w.key === 'string' && typeof w.enabled === 'boolean' && widgetMeta(w.key)))
    .map((w) => ({
      key: w.key,
      enabled: w.enabled,
      span: w.span === 1 || w.span === 2 ? w.span : widgetMeta(w.key)!.span,
      color: typeof w.color === 'string' ? w.color : '',
    }))
  for (const d of WIDGET_DEFS) {
    if (!known.some((w) => w.key === d.key)) known.push({ key: d.key, enabled: true, span: d.span, color: '' })
  }
  return known
}

const loadLayout = async (): Promise<void> => {
  try {
    const res = await getMyPreferences()
    const widgets = (res.preferences?.workbench as { widgets?: unknown } | undefined)?.widgets
    if (Array.isArray(widgets) && widgets.length) {
      widgetLayout.value = normalizeLayout(widgets)
    }
  } catch {
    // 拉取失败按默认布局渲染，不阻塞工作台
  }
}

const saveLayout = async (): Promise<void> => {
  savingLayout.value = true
  try {
    await saveMyPreferences({ workbench: { widgets: draftWidgets.value } })
    widgetLayout.value = draftWidgets.value.map((w) => ({ ...w }))
    customizerOpen.value = false
    ElMessage.success(t('面板布局已保存'))
  } catch (error) {
    ElMessage.error((error as Error).message)
  } finally {
    savingLayout.value = false
  }
}

/** 重置只还原草稿，点「保存」后才写入服务端 */
const resetLayout = (): void => {
  draftWidgets.value = DEFAULT_WIDGET_LAYOUT.map((w) => ({ ...w }))
}

// ===== 组件级即时操作（Gitee 式）：拖拽排序 / 占位 / 颜色 / 移除 / 刷新 =====
// 即时操作直接改 widgetLayout 并静默持久化；抽屉仍走「草稿 + 保存」双阶段。

const persistLayout = async (): Promise<void> => {
  try {
    await saveMyPreferences({ workbench: { widgets: widgetLayout.value.map((w) => ({ ...w })) } })
  } catch {
    // 静默失败：布局仍在本会话生效，下次保存兜底补写
  }
}

const layoutItem = (key: WidgetKey): WorkbenchWidgetState | undefined =>
  widgetLayout.value.find((w) => w.key === key)

const setSpan = (key: WidgetKey, span: 1 | 2): void => {
  const item = layoutItem(key)
  if (item && item.span !== span) { item.span = span; void persistLayout() }
}

const setColor = (key: WidgetKey, color: string): void => {
  const item = layoutItem(key)
  if (item && item.color !== color) { item.color = color; void persistLayout() }
}

const removeWidget = (key: WidgetKey): void => {
  const item = layoutItem(key)
  if (item?.enabled) { item.enabled = false; void persistLayout() }
}

// 拖拽：按住头部手柄才允许拖动（draggable 由 dragKey 控制），落到目标组件位置即重排
const dragKey = ref('')

const onDragStart = (key: string, e: DragEvent): void => {
  if (dragKey.value !== key) { e.preventDefault(); return }
  e.dataTransfer?.setData('text/plain', key)
  if (e.dataTransfer) e.dataTransfer.effectAllowed = 'move'
}

const onDrop = (key: string, e: DragEvent): void => {
  e.preventDefault()
  const fromKey = e.dataTransfer?.getData('text/plain') || dragKey.value
  const from = widgetLayout.value.findIndex((w) => w.key === fromKey)
  const to = widgetLayout.value.findIndex((w) => w.key === key)
  if (from < 0 || to < 0 || from === to) return
  const [moved] = widgetLayout.value.splice(from, 1)
  widgetLayout.value.splice(to, 0, moved)
  dragKey.value = ''
  void persistLayout()
}

/** 隐藏组件清单（添加组件下拉用） */
const hiddenWidgets = computed(() =>
  widgetLayout.value.filter((w) => !w.enabled && widgetMeta(w.key)))

const addWidget = (command: string | number | object): void => {
  if (command === '__customizer') { openCustomizer(); return }
  const item = layoutItem(String(command) as WidgetKey)
  if (item && !item.enabled) { item.enabled = true; void persistLayout() }
}

// 数据加载抽取：onMounted 首拉与组件级「刷新」共用
const loadOverviewData = async (): Promise<void> => {
  if (!hasVideo.value) return
  if (can('video:admin:view')) {
    await Promise.allSettled([
      getSiteOverview().then((r) => { overview.value = r }),
      getStorageIntegrity().then((r) => { missingFiles.value = r.missing.length }),
    ])
  }
  if (can('video:audit:list')) {
    await listAuditVideos({ page: 1, pageSize: 1, auditStatus: 0 })
      .then((r) => { pendingAudit.value = r.total }).catch(() => {})
  }
}

const loadNotices = async (): Promise<void> => {
  if (!can('system:notice:read')) return
  await Promise.allSettled([
    noticeStore.refresh(),
    listMyNotices({ page: 1, pageSize: 5 }).then((r) => { notices.value = r.items }),
  ])
}

const REFRESH_LOADERS: Partial<Record<WidgetKey, () => Promise<unknown>>> = {
  statCards: loadOverviewData,
  trendOverview: loadOverviewData,
  hotVideos: loadOverviewData,
  todoItems: loadOverviewData,
  noticeBoard: loadNotices,
  systemEntries: loadActiveSystems,
  quickEntries: () => auth.refreshMe(),
}

const refreshing = ref<Record<string, boolean>>({})

const refreshWidget = async (key: WidgetKey): Promise<void> => {
  const loader = REFRESH_LOADERS[key]
  if (!loader) return
  refreshing.value = { ...refreshing.value, [key]: true }
  try { await loader() } finally { refreshing.value = { ...refreshing.value, [key]: false } }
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
  // 布局拉取与业务数据并行；失败按默认布局渲染
  const jobs: Promise<unknown>[] = [loadLayout(), loadOverviewData(), loadNotices()]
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

/* 组件流：伪瀑布流——8px 细行轨道 + 实测高度行跨度（见 setWidgetEl），
   dense 回填让后续半宽组件补进矮组件留下的空隙；占位与顺序由用户布局驱动 */
.wb-stream { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); grid-auto-rows: 8px; grid-auto-flow: dense; gap: 12px; align-items: start; }

/* 数据速览：标准面板容器（与其他组件一致），统计卡网格下沉到内层独立容器，
   避免头部混入 auto-fit 网格被当作格子排版导致错位 */
.wb-stats { min-width: 0; padding: 16px; border-radius: 10px; background: var(--nf-bg-card); }
.wb-stats-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(168px, 1fr)); gap: 10px; }
.wb-stat { display: flex; align-items: center; gap: 10px; min-width: 0; padding: 14px; border-radius: 10px; background: var(--nf-bg-subtle); }
.wb-stat-icon { display: grid; place-items: center; width: 38px; height: 38px; flex: 0 0 38px; border-radius: 9px; }
.wb-stat-body { display: flex; flex-direction: column; min-width: 0; }
.wb-stat-label { font-size: var(--nf-font-xs); color: var(--nf-text-muted); }
.wb-stat-value { font-size: 20px; line-height: 1.35; color: var(--nf-text-primary); font-variant-numeric: tabular-nums; }
.wb-stat-sub { font-size: var(--nf-font-xs); color: var(--nf-text-muted); }

.wb-panel { min-width: 0; padding: 16px; border-radius: 10px; background: var(--nf-bg-card); }
.wb-panel-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 10px; margin-bottom: 14px; }
.wb-panel-side { display: flex; align-items: center; gap: 12px; flex: 0 0 auto; }
.wb-panel-head h2 { margin: 0; font-size: var(--nf-font-md); font-weight: 600; color: var(--nf-text-primary); }

/* 组件头部操作区：拖拽手柄 / 刷新 / 配置（Gitee 式） */
.wb-panel-ops { display: flex; align-items: center; gap: 9px; color: var(--nf-text-muted); flex: 0 0 auto; }
.wb-panel-ops .wb-op, .wb-panel-ops .wb-drag { display: inline-flex; align-items: center; font-size: 15px; line-height: 1; cursor: pointer; transition: color .2s ease; }
.wb-panel-ops .wb-op:hover, .wb-panel-ops .wb-drag:hover { color: var(--el-color-primary); }
.wb-panel-ops .wb-drag { cursor: grab; }
.wb-panel-ops .wb-drag:active { cursor: grabbing; }
.wb-stats-head { display: flex; align-items: center; justify-content: space-between; gap: 10px; margin-bottom: 12px; }
.wb-stats-head h2 { margin: 0; font-size: var(--nf-font-md); font-weight: 600; color: var(--nf-text-primary); }
@keyframes wb-spin { to { transform: rotate(360deg); } }
.spinning { animation: wb-spin 1s linear infinite; }
.wb-panel-desc { display: block; margin-top: 3px; font-size: var(--nf-font-xs); color: var(--nf-text-muted); }
.wb-empty { display: flex; flex-direction: column; align-items: center; gap: 8px; padding: 54px 12px; color: var(--nf-text-muted); font-size: var(--nf-font-sm); }
.wb-empty-inline { padding: 26px 0; text-align: center; color: var(--nf-text-muted); font-size: var(--nf-font-sm); }

/* 系统入口卡片 */
.wb-system-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(210px, 1fr)); gap: 10px; }
.wb-system-card {
  position: relative; display: flex; flex-direction: column; align-items: flex-start; gap: 6px;
  padding: 14px; border: 1px solid var(--el-border-color-lighter); border-radius: 10px;
  background: var(--nf-bg-subtle); cursor: pointer; text-align: left;
  transition: transform .25s ease, border-color .25s ease, box-shadow .25s ease;
}
.wb-system-card:hover { transform: translateY(-3px); border-color: var(--el-color-primary-light-5); box-shadow: 0 10px 24px -14px var(--el-color-primary-light-5); }
.wb-system-icon { display: grid; place-items: center; width: 38px; height: 38px; flex: 0 0 38px; border-radius: 9px; color: #fff; margin-bottom: 2px; }
.wb-system-name { font-size: var(--nf-font-md); font-weight: 600; color: var(--nf-text-primary); }
.wb-system-full { font-size: var(--nf-font-xs); color: var(--nf-text-muted); }
.wb-system-enter { display: inline-flex; align-items: center; gap: 3px; margin-top: 4px; font-size: var(--nf-font-xs); color: var(--el-color-primary); }
.wb-system-tag { position: absolute; top: 10px; right: 10px; padding: 2px 7px; border-radius: 4px; background: var(--el-color-primary-light-9); font-size: 10px; color: var(--el-color-primary); }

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

/* 自定义面板抽屉 */
.wb-cust-tip { margin: 0 0 12px; font-size: var(--nf-font-xs); color: var(--nf-text-muted); }
.wb-cust-row { display: flex; align-items: center; gap: 12px; padding: 11px 4px; border-bottom: 1px solid var(--el-border-color-lighter); }
.wb-cust-info { flex: 1; min-width: 0; }
.wb-cust-name { display: flex; align-items: center; gap: 6px; font-size: var(--nf-font-sm); font-weight: 500; color: var(--nf-text-primary); }
.wb-cust-desc { margin-top: 2px; font-size: var(--nf-font-xs); color: var(--nf-text-muted); }
.wb-cust-ops { display: flex; align-items: center; gap: 10px; flex: 0 0 auto; }
.wb-cust-span { flex: 0 0 auto; }

@media (max-width: 1100px) {
  .wb-stream { grid-template-columns: minmax(0, 1fr); }
  .wb-hero-badge { display: none; }
}
</style>

<style>
/* 组件配置菜单：el-dropdown 弹层 teleport 到 body，需全局样式（popper-class: wb-widget-popper） */
.wb-widget-popper .wb-menu { min-width: 200px; padding: 8px 4px 6px; }
.wb-widget-popper .wb-menu-label { padding: 4px 12px 2px; font-size: 11px; color: var(--el-text-color-secondary); }
.wb-widget-popper .wb-menu-seg { display: flex; gap: 6px; padding: 4px 12px; }
.wb-widget-popper .wb-menu-seg span {
  flex: 1; padding: 4px 10px; text-align: center; font-size: 12px; cursor: pointer;
  border: 1px solid var(--el-border-color); border-radius: 6px; color: var(--el-text-color-regular);
}
.wb-widget-popper .wb-menu-seg span.on {
  color: var(--el-color-primary); border-color: var(--el-color-primary);
  background: var(--el-color-primary-light-9);
}
.wb-widget-popper .wb-menu-colors { display: flex; gap: 8px; padding: 6px 12px; }
.wb-widget-popper .wb-color-dot {
  width: 18px; height: 18px; border-radius: 50%; cursor: pointer;
  border: 1px solid var(--el-border-color);
}
.wb-widget-popper .wb-color-dot.on { outline: 2px solid var(--el-color-primary); outline-offset: 1px; }
.wb-widget-popper .wb-menu-remove {
  margin-top: 6px; padding: 8px 12px 2px; border-top: 1px solid var(--el-border-color-lighter);
  font-size: 12px; color: var(--el-color-danger); cursor: pointer;
}
.wb-widget-popper .wb-menu-remove:hover { opacity: .85; }
</style>
