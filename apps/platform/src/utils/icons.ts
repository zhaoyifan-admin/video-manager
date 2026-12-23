import * as ElementPlusIconsVue from '@element-plus/icons-vue'
import { reactive } from 'vue'

/**
 * 菜单图标统一走 tvue 原生的 tvue-input-icon。
 * tvue 的 icon-temp 支持三类值：
 * 1. `el-icon-xxx`：Element Plus 组件（tvue 安装时全局注册）
 * 2. `#icon-xxx`：SVG symbol（<use href="#icon-xxx">）
 * 3. 字体图标 class：如 `fa-solid fa-house`、`iconfont icon-home`
 *
 * 设计原则：
 * - Element Plus / FontAwesome 页签为完整内置库，随包可用；
 * - 「阿里图标」页签只收录「已加载样式表 / Symbol 中真实存在的图标名」——
 *   从 CSS 文本或页面 <symbol> 解析得出，杜绝按猜名挑图标导致的空白字形；
 * - 第三方图标源（sys_config icon_sources）删除后，页签随之隐藏、
 *   注入的样式/脚本同步摘除。
 */

export type IconListItem = {
  label: string
  value: string
  size: number
  color?: string
}

export type IconListTab = {
  label: string
  prop: string
  list: IconListItem[]
}

/**
 * 阿里 iconfont 基线样式表（内置项目字体）：保证存量菜单 iconfont 图标可渲染。
 * 它也参与「阿里图标」页签解析——页签里的名字保证在已加载字体中真实存在。
 */
export const ICONFONT_CSS_URLS: string[] = [
  // 'https://at.alicdn.com/t/c/font_5262030_1b2xb7tpcco.css',
]

const iconfontStyleKeys = new Set<string>()

/**
 * 兜底 .iconfont 基类：部分第三方源 CSS 只输出 .icon-xxx:before 规则，
 * 不带 font-family 基类声明，导致 class="iconfont icon-xxx" 不出字形。
 * 源 CSS 自带基类时按级联顺序（后加载者胜出）覆盖本规则，互不影响。
 */
const ensureIconfontBaseStyle = (): void => {
  if (typeof document === 'undefined') return
  if (document.getElementById('iconfont-base-style')) return
  const style = document.createElement('style')
  style.id = 'iconfont-base-style'
  style.textContent = [
    '.iconfont{',
    'font-family:"iconfont" !important;',
    'font-style:normal;font-weight:normal;line-height:1;',
    'display:inline-block;speak:never;',
    '-webkit-font-smoothing:antialiased;-moz-osx-font-smoothing:grayscale;',
    '}',
  ].join('')
  document.head.appendChild(style)
}

/** 在入口调用，把基线与用户配置的 iconfont 样式表注入页面，避免重复插入 */
export const loadIconfontStyles = (urls: string[] = ICONFONT_CSS_URLS): void => {
  if (typeof document === 'undefined') return
  ensureIconfontBaseStyle()
  urls.filter(Boolean).forEach(raw => {
    const href = raw.startsWith('//') ? `${window.location.protocol}${raw}` : raw
    if (iconfontStyleKeys.has(href)) return
    const exists = Array.from(document.querySelectorAll<HTMLLinkElement>('link[data-iconfont-href]'))
      .some(link => link.dataset.iconfontHref === href)
    if (exists) {
      iconfontStyleKeys.add(href)
      return
    }
    const link = document.createElement('link')
    link.rel = 'stylesheet'
    link.href = href
    link.dataset.iconfontHref = href
    document.head.appendChild(link)
    iconfontStyleKeys.add(href)
  })
}

/** 驼峰图标名 → tvue 注册的组件名，如 HomeFilled → el-icon-home-filled */
export const toTvueIconName = (name: string): string =>
  'el-icon' + name.replace(/[A-Z]/g, m => '-' + m.toLowerCase())

/** Element Plus 全部图标名（去掉 default 导出） */
const elementIconNames = Object.keys(ElementPlusIconsVue).filter(k => k !== 'default')

/** Element Plus 常用图标的中文名，仅用于列表展示 */
const elementIconLabels: Record<string, string> = {
  HomeFilled: '首页', Setting: '设置', Tools: '工具', User: '用户', UserFilled: '用户',
  Lock: '锁', Key: '密钥', Avatar: '头像', Menu: '菜单', Grid: '网格',
  Operation: '操作', Management: '管理', Document: '文档', DocumentChecked: '已办文档',
  Tickets: '列表', Files: '文件', Folder: '文件夹', FolderOpened: '文件夹(开)',
  Bell: '通知', Warning: '警告', WarningFilled: '警告', InfoFilled: '信息',
  CircleCheck: '成功', CircleClose: '关闭', VideoCamera: '视频', Camera: '相机',
  PriceTag: '标签', Odometer: '仪表盘', DataAnalysis: '数据分析', Histogram: '柱状图',
  PieChart: '饼图', TrendCharts: '趋势', Calendar: '日历', Clock: '时钟',
  Search: '搜索', Plus: '新增', Delete: '删除', Edit: '编辑', Refresh: '刷新',
  Star: '星标', Collection: '收藏', Monitor: '监控', Box: '盒子', Wallet: '钱包',
  SwitchButton: '退出', OfficeBuilding: '楼宇', School: '校园', House: '房屋',
}

/** FontAwesome Free 常用 solid 图标（7.x class 名） */
const fontAwesomeSolidNames = [
  'house', 'gear', 'user', 'users', 'user-gear', 'shield-halved', 'lock', 'key',
  'gauge-high', 'chart-bar', 'chart-simple', 'chart-pie', 'table', 'list',
  'folder', 'folder-open', 'file-lines', 'file', 'file-image', 'images',
  'video', 'play', 'film', 'camera', 'microphone', 'music',
  'book-open', 'book', 'clipboard-list', 'clipboard-check', 'note-sticky',
  'tags', 'tag', 'bell', 'calendar', 'calendar-check', 'clock', 'hourglass',
  'magnifying-glass', 'plus', 'minus', 'pen', 'trash', 'arrows-rotate',
  'circle-check', 'circle-xmark', 'triangle-exclamation', 'circle-info',
  'star', 'bookmark', 'eye', 'eye-slash', 'sitemap', 'grip', 'layer-group',
  'database', 'server', 'desktop', 'mobile-screen', 'cloud', 'download',
  'upload', 'link', 'paper-plane', 'envelope', 'comment-dots', 'headset',
  'lightbulb', 'flag', 'trophy', 'heart', 'print', 'share-nodes',
  'right-from-bracket', 'bars', 'bars-staggered', 'ellipsis',
  'chevron-down', 'chevron-right', 'arrow-right', 'arrow-left',
  'id-card', 'address-card', 'building', 'store', 'truck',
  'money-bill', 'wallet', 'credit-card', 'gift', 'ticket',
  'wrench', 'screwdriver-wrench', 'microchip', 'palette', 'compass',
]

/** FontAwesome Free 品牌图标 */
const fontAwesomeBrandNames = [
  'github', 'gitlab', 'google', 'microsoft', 'apple', 'android', 'linux',
  'windows', 'chrome', 'firefox', 'vuejs', 'node-js', 'python', 'java',
  'docker', 'react', 'npm', 'js', 'html5', 'css3', 'weixin', 'qq',
]

const fontAwesomeLabels: Record<string, string> = {
  house: '首页', gear: '设置', user: '用户', users: '用户组', 'user-gear': '用户管理',
  'shield-halved': '权限', lock: '锁', key: '密钥', 'gauge-high': '仪表盘',
  'chart-bar': '柱状图', 'chart-simple': '趋势', 'chart-pie': '饼图',
  table: '表格', list: '列表', folder: '文件夹', 'folder-open': '文件夹(开)',
  'file-lines': '文档', file: '文件', 'file-image': '图片文件', images: '图片',
  video: '视频', play: '播放', film: '影片', camera: '相机', microphone: '麦克风',
  music: '音乐', 'book-open': '书本', book: '书本', 'clipboard-list': '待办',
  'clipboard-check': '审核', tags: '标签', tag: '标签', bell: '通知',
  calendar: '日历', 'calendar-check': '日程', clock: '时钟', hourglass: '等待',
  'magnifying-glass': '搜索', plus: '新增', minus: '减少', pen: '编辑',
  trash: '删除', 'arrows-rotate': '刷新', 'circle-check': '成功',
  'circle-xmark': '关闭', 'triangle-exclamation': '警告', 'circle-info': '信息',
  star: '星标', bookmark: '收藏', eye: '查看', 'eye-slash': '隐藏',
  sitemap: '站点', grip: '拖拽', 'layer-group': '图层', database: '数据库',
  server: '服务器', desktop: '桌面', 'mobile-screen': '移动端', cloud: '云',
  download: '下载', upload: '上传', link: '链接', 'paper-plane': '发送',
  envelope: '邮件', 'comment-dots': '评论', headset: '客服', lightbulb: '灵感',
  flag: '标记', trophy: '奖杯', heart: '收藏', print: '打印', 'share-nodes': '分享',
  'right-from-bracket': '退出', bars: '菜单', 'bars-staggered': '菜单',
  ellipsis: '更多', 'chevron-down': '展开', 'chevron-right': '下一级',
  'arrow-right': '右移', 'arrow-left': '左移', 'id-card': '证件',
  'address-card': '名片', building: '建筑', store: '店铺', truck: '物流',
  'money-bill': '金额', wallet: '钱包', 'credit-card': '银行卡', gift: '礼物',
  ticket: '票券', wrench: '工具', 'screwdriver-wrench': '运维',
  microchip: '芯片', palette: '主题', compass: '导航',
  github: 'GitHub', gitlab: 'GitLab', google: 'Google', microsoft: 'Microsoft',
  apple: 'Apple', android: 'Android', linux: 'Linux', windows: 'Windows',
  chrome: 'Chrome', firefox: 'Firefox', vuejs: 'Vue', 'node-js': 'Node.js',
  python: 'Python', java: 'Java', docker: 'Docker', react: 'React',
  npm: 'npm', js: 'JavaScript', html5: 'HTML5', css3: 'CSS3',
  weixin: '微信', qq: 'QQ',
}

const makeItems = (
  names: string[],
  labels: Record<string, string> = {},
  toValue: (name: string) => string = name => name,
): IconListItem[] => names.map(name => ({
  label: labels[name] ? `${labels[name]} · ${name}` : name,
  value: toValue(name),
  size: 20,
}))

const elementItems = makeItems(elementIconNames, elementIconLabels, toTvueIconName)
const fontAwesomeItems = makeItems(fontAwesomeSolidNames, fontAwesomeLabels, name => `fa-solid fa-${name}`)
const fontAwesomeBrandItems = makeItems(fontAwesomeBrandNames, fontAwesomeLabels, name => `fa-brands fa-${name}`)

/**
 * 「常用」页签：精选管理系统高频图标，只保留确定存在的内置字形（EP + FA）。
 * 不混入按猜名生成的 iconfont 条目——猜中的名字在字体项目里未必存在，
 * 选中后渲染为空白，正是「默认图标杂乱/缺字」的根源。
 */
const commonItems: IconListItem[] = [
  ...makeItems(
    ['HomeFilled', 'Setting', 'User', 'Menu', 'Grid', 'Document', 'Tickets',
      'Bell', 'VideoCamera', 'PriceTag', 'Odometer', 'Search', 'DataAnalysis',
      'Lock', 'SwitchButton', 'OfficeBuilding'],
    elementIconLabels, toTvueIconName,
  ),
  ...makeItems(
    ['house', 'users', 'user-gear', 'shield-halved', 'sitemap', 'database',
      'chart-pie', 'magnifying-glass', 'folder-open', 'bell'],
    fontAwesomeLabels, name => `fa-solid fa-${name}`,
  ),
]

/** 「阿里图标」页签列表：初始为空，应用图标源后填充「已加载字体中真实存在」的名字 */
const iconfontTabList = reactive<IconListItem[]>([])

/** 「阿里图标」页签对象：仅在配置了第三方图标源时注入 iconList，删除全部源后页签整体隐藏 */
const iconfontTab: IconListTab = { label: '阿里图标', prop: 'iconfont', list: iconfontTabList }

/** 供 tvue-input-icon 使用的分组图标列表（「阿里图标」页签随图标源配置动态增删） */
export const iconList = reactive<IconListTab[]>([
  { label: '常用', prop: 'common', list: commonItems },
  { label: 'Element Plus', prop: 'element', list: elementItems },
  { label: 'FontAwesome', prop: 'fontawesome', list: fontAwesomeItems },
  { label: 'FA 品牌', prop: 'fontawesome-brands', list: fontAwesomeBrandItems },
])

/** 按图标源配置状态增删「阿里图标」页签：无任何源时页签不出现 */
const syncIconfontTab = (visible: boolean): void => {
  const idx = iconList.findIndex(tab => tab.prop === 'iconfont')
  if (visible && idx === -1) iconList.push(iconfontTab)
  if (!visible && idx !== -1) iconList.splice(idx, 1)
}

/**
 * 存量菜单图标值多为 FontAwesome 风格短名（gear / user / video ...），
 * 未显式带 fa- / iconfont 前缀时仍映射到相近的 Element Plus 图标，保证旧数据可显示。
 */
const legacyIconMap: Record<string, string> = {
  gear: 'Setting', cog: 'Setting', user: 'User', users: 'UserFilled',
  shield: 'Lock', 'shield-halved': 'Lock', 'user-shield': 'Lock',
  bars: 'Menu', 'bars-staggered': 'Menu', sitemap: 'Grid',
  'id-card': 'Postcard', 'address-card': 'Postcard', book: 'Document',
  'book-open': 'Reading', sliders: 'Operation', bell: 'Bell',
  'file-lines': 'Document', file: 'Document', list: 'Tickets',
  'right-to-bracket': 'SwitchButton', 'triangle-exclamation': 'Warning',
  'folder-open': 'FolderOpened', folder: 'Folder', video: 'VideoCamera',
  'clipboard-check': 'DocumentChecked', tags: 'PriceTag', tag: 'PriceTag',
  gauge: 'Odometer', chart: 'DataAnalysis', 'chart-bar': 'Histogram',
}

/**
 * 把任意图标值归一成 tvue icon-temp 可识别的值：
 * - `#icon-xxx` / 含空格的 class 串：规整空白后原样保留
 * - `fa-xxx` 单类：补成 `fa-solid fa-xxx`
 * - `icon-xxx` 单类：补成 `iconfont icon-xxx`
 * - `el-icon-xxx`：原样返回
 * - 存量短名：命中映射后转 Element Plus 组件名
 */
export const normalizeIcon = (value: unknown): string => {
  const raw = String(value ?? '').trim().replace(/\s+/g, ' ')
  if (!raw) return ''
  if (raw.startsWith('#') || raw.startsWith('el-icon-')) return raw
  if (raw.includes(' ')) return raw
  if (raw.startsWith('fa-')) return `fa-solid ${raw}`
  if (raw.startsWith('icon-')) return `iconfont ${raw}`
  const mapped = legacyIconMap[raw] || legacyIconMap[raw.replace(/-/g, '')]
  if (mapped) return toTvueIconName(mapped)
  // 未知短横线小写值不再当成组件名，避免 <component :is> 解析失败
  if (/^[a-z][a-z0-9-]*$/.test(raw)) return ''
  return toTvueIconName(raw)
}

export type ResolvedIcon =
  | { kind: 'el'; value: string }
  | { kind: 'svg'; value: string }
  | { kind: 'font'; value: string }
  | { kind: 'none'; value: '' }

/** 判断图标值应采用哪种渲染方式，供侧边栏和表格预览共用 */
export const resolveIcon = (value: unknown): ResolvedIcon => {
  const normalized = normalizeIcon(value)
  if (!normalized) return { kind: 'none', value: '' }
  if (normalized.startsWith('#')) return { kind: 'svg', value: normalized }
  if (normalized.startsWith('el-icon-')) return { kind: 'el', value: normalized }
  return { kind: 'font', value: normalized }
}

/** 兼容旧调用：仅返回 Element Plus 组件名，非 Element Plus 图标返回空串 */
export const iconComponentName = (value: unknown): string => {
  const icon = resolveIcon(value)
  return icon.kind === 'el' ? icon.value : ''
}

// ---------- 第三方图标源（sys_config key=icon_sources，经 /api/system/icon-sources 下发） ----------

export interface IconSource {
  name: string
  url: string
}

/** 把 //at.alicdn.com 形式的协议相对地址补全为当前协议绝对地址 */
const absoluteUrl = (raw: string): string =>
  raw.startsWith('//') ? `${window.location.protocol}${raw}` : raw

const isSymbolJs = (url: string): boolean => url.split('?')[0].endsWith('.js')

/** 注入 iconfont Symbol 脚本（执行后 <symbol id="icon-xxx"> 注册到页面），加载完成后 resolve */
const loadIconSymbolScript = (raw: string): Promise<void> => new Promise(resolve => {
  if (typeof document === 'undefined') {
    resolve()
    return
  }
  const src = absoluteUrl(raw)
  const exists = Array.from(document.querySelectorAll<HTMLScriptElement>('script[data-iconfont-src]'))
    .some(script => script.dataset.iconfontSrc === src)
  if (exists) {
    resolve()
    return
  }
  const script = document.createElement('script')
  script.src = src
  script.dataset.iconfontSrc = src
  script.onload = () => resolve()
  script.onerror = () => resolve()
  document.head.appendChild(script)
})

/** 从页面已注册的 <symbol> 扫描图标名：fetch 受 CORS 限制时的兜底通道 */
const domSymbolNames = (): string[] => {
  if (typeof document === 'undefined') return []
  return Array.from(document.querySelectorAll('symbol[id]'))
    .map(node => node.id)
    .filter(id => id.startsWith('icon-'))
    .map(id => id.slice('icon-'.length))
}

/** 从源文件文本解析图标名：font-class CSS（.icon-xxx:before/after）与 Symbol JS（id="icon-xxx"）两种形态 */
const parseSourceIconNames = (text: string, url: string): { kind: 'css' | 'symbol'; names: string[] } => {
  const symbol = isSymbolJs(url) || text.includes('<symbol')
  const re = symbol
    ? /id="icon-([a-zA-Z0-9_-]+)"/g
    : /\.icon-([a-zA-Z0-9_-]+):(?:before|after)/g
  const names: string[] = []
  let match: RegExpExecArray | null
  while ((match = re.exec(text)) !== null) {
    if (!names.includes(match[1])) names.push(match[1])
  }
  return { kind: symbol ? 'symbol' : 'css', names }
}

/** 记录当前已生效的图标源 URL：删除源时据此摘除对应注入的样式/脚本 */
let appliedSourceUrls: string[] = []

/** 摘除指定 URL 注入的 iconfont 样式表与 Symbol 脚本 */
const unloadIconSources = (urls: string[]): void => {
  if (typeof document === 'undefined') return
  const stale = new Set(urls.map(absoluteUrl))
  document.querySelectorAll('link[data-iconfont-href]').forEach(node => {
    if (stale.has((node as HTMLLinkElement).dataset.iconfontHref || '')) node.remove()
  })
  document.querySelectorAll('script[data-iconfont-src]').forEach(node => {
    if (stale.has((node as HTMLScriptElement).dataset.iconfontSrc || '')) node.remove()
  })
  stale.forEach(url => iconfontStyleKeys.delete(url))
}

/** 拉取单个源的图标名：CSS/Symbol JS 文本解析；Symbol JS 解析失败时回退页面 <symbol> 扫描 */
const collectSourceNames = async (url: string): Promise<{ kind: 'css' | 'symbol'; names: string[] }> => {
  let parsed: { kind: 'css' | 'symbol'; names: string[] } = {
    kind: isSymbolJs(url) ? 'symbol' : 'css',
    names: [],
  }
  try {
    const resp = await fetch(absoluteUrl(url), { mode: 'cors' })
    if (resp.ok) parsed = parseSourceIconNames(await resp.text(), url)
  } catch {
    // CDN 不通 / CORS 受限时走 DOM 兜底，不阻塞启动
  }
  if (parsed.kind === 'symbol' && !parsed.names.length) {
    parsed = { kind: 'symbol', names: domSymbolNames() }
  }
  return parsed
}

/**
 * 应用图标源配置：注入样式/脚本使菜单图标真实字形可见，
 * 并用「基线样式表 + 全部图标源」中解析出的真实图标名填充「阿里图标」页签。
 * - 页签只收录确定存在的字形，杜绝猜名选中后渲染空白；
 * - 无任何源时页签整体隐藏；解析失败保留当前列表不阻塞启动。
 */
export const setIconSources = async (sources: IconSource[]): Promise<void> => {
  const list = Array.isArray(sources) ? sources : []
  const urls = list.map(item => String(item?.url || '').trim()).filter(Boolean)
  // 摘除已删除源注入的样式/脚本（保留源由下方去重逻辑续用）
  unloadIconSources(appliedSourceUrls.filter(url => !urls.includes(url)))
  appliedSourceUrls = [...urls]

  const cssUrls = urls.filter(url => !isSymbolJs(url))
  const jsUrls = urls.filter(isSymbolJs)
  loadIconfontStyles(cssUrls)
  if (jsUrls.length) await Promise.all(jsUrls.map(loadIconSymbolScript))

  // 页签 = 基线字体 + 全部已配置源中真实存在的图标名（按 value 去重）
  const collected: IconListItem[] = []
  await Promise.all([...ICONFONT_CSS_URLS, ...urls].map(async url => {
    const { kind, names } = await collectSourceNames(url)
    names.forEach(name => {
      const value = kind === 'symbol' ? `#icon-${name}` : `iconfont icon-${name}`
      if (!collected.some(item => item.value === value)) {
        collected.push({ label: name, value, size: 20 })
      }
    })
  }))
  // 页签显隐由解析结果决定：基线或任一源解析出图标即显示，全部解析为空才隐藏。
  // 只配了 ICONFONT_CSS_URLS 基线、未配置任何图标源时页签同样可用。
  syncIconfontTab(collected.length > 0)
  if (collected.length) {
    iconfontTabList.splice(0, iconfontTabList.length, ...collected)
  }
}
