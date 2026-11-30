/**
 * 系统清单（Launchpad 系统切换器数据源）
 *
 * 新增子系统步骤：
 * 1. 在下方 SYSTEMS 数组追加一项，填写 id / name / path / icon / accent。
 * 2. 若该子系统尚在规划，enabled 设为 false，会渲染为不可进入的占位卡片。
 * 3. activeWhen 用于标记"当前所在系统"，接收 window.location.pathname。
 *
 * 说明：真实已接入的是「管理控制台」与「视频子系统」；其余为规划占位，
 * 明确标注"规划中"且不可点击，避免误导。
 */

export interface SystemEntry {
  /** 唯一标识 */
  id: string
  /** 系统名称 */
  name: string
  /** 简称（用于图标徽标） */
  shortName: string
  /** 一句话描述 */
  desc: string
  /** 跳转路径（enabled 时有效） */
  path: string
  /** VbenIcon 图标名 */
  icon: string
  /** 主题渐变主色 */
  accent: string
  /** 主题渐变副色 */
  accent2: string
  /** 是否可进入 */
  enabled: boolean
  /** 所属分组 */
  group: '接入系统' | '规划中'
  /** 角标文案（可选） */
  badge?: string
  /** 判断当前是否处于该系统 */
  activeWhen?: (pathname: string) => boolean
}

export const SYSTEMS: SystemEntry[] = [
  {
    id: 'console',
    name: '管理控制台',
    shortName: '控',
    desc: '统一权限、组织、字典与运营管理中台',
    path: '/console/workbench',
    icon: 'house',
    accent: '#e50914',
    accent2: '#ff6a3d',
    enabled: true,
    group: '接入系统',
    badge: '主系统',
    activeWhen: (p) => !p.startsWith('/video'),
  },
  {
    id: 'video',
    name: '视频子系统',
    shortName: '影',
    desc: '影片浏览、上传播放与个人中心',
    path: '/video/',
    icon: 'video',
    accent: '#7c5cff',
    accent2: '#38bdf8',
    enabled: true,
    group: '接入系统',
    activeWhen: (p) => p.startsWith('/video'),
  },
  {
    id: 'analytics',
    name: '数据分析中心',
    shortName: '数',
    desc: '经营看板、行为分析与数据大屏',
    path: '',
    icon: 'chart',
    accent: '#10b981',
    accent2: '#34d399',
    enabled: false,
    group: '规划中',
    badge: '规划中',
  },
  {
    id: 'content',
    name: '内容运营平台',
    shortName: '容',
    desc: '素材管理、内容编排与发布审核',
    path: '',
    icon: 'file-lines',
    accent: '#f59e0b',
    accent2: '#fbbf24',
    enabled: false,
    group: '规划中',
    badge: '规划中',
  },
  {
    id: 'message',
    name: '消息通知中心',
    shortName: '讯',
    desc: '站内消息、邮件与短信统一触达',
    path: '',
    icon: 'bell',
    accent: '#3b82f6',
    accent2: '#60a5fa',
    enabled: false,
    group: '规划中',
    badge: '规划中',
  },
]

/** 按分组归类，保持配置书写顺序 */
export const SYSTEM_GROUPS = ['接入系统', '规划中'] as const
