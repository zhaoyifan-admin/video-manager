/** 智慧校园前端类型定义。 */

/** 通用业务记录：字段随资源元数据动态变化，故以索引签名承载。 */
export type SchoolRecord = Record<string, unknown>

/** 列表分页请求参数。 */
export interface ListQuery {
  pageNum?: number
  pageSize?: number
  keyword?: string
  sortBy?: string
  sortOrder?: 'asc' | 'desc'
  [key: string]: unknown
}

/** 前端表单值类型：按字段元数据的 widget 决定控件。 */
export type FieldValue = string | number | boolean | null | Record<string, unknown>

/** 表单模型。 */
export type FormModel = Record<string, FieldValue>

/** 课表网格：节次 × 星期 的二维结构。 */
export interface ScheduleCell {
  id: number
  courseName: string
  className: string
  spaceName: string
  teacherName: string
  periodSeq: number
  weekday: number
}

/** 课表网格响应。 */
export interface ScheduleGrid {
  periods: Array<{ periodSeq: number; periodName: string; startTime: string; endTime: string }>
  weekdays: number
  cells: ScheduleCell[]
}

/** 冲突检测结果。 */
export interface ScheduleConflict {
  type: string
  level: string
  message: string
  scheduleIds: number[]
}

/** 空间树节点：楼栋 → 楼层 → 空间。 */
export interface SpaceTreeNode {
  id: number
  label: string
  nodeType: string
  parentId: number
  capacity: number
  spaceType: string
  children?: SpaceTreeNode[]
}

/** 待办任务。 */
export interface TodoTask {
  id: number
  taskName: string
  arriveTime: string
  bizType: string
  bizTitle: string
  instanceId: number
}

/** 公告。 */
export interface NoticeItem {
  id: number
  noticeTitle: string
  noticeType: string
  publishDate: string
  topFlag: number
  viewCount: number
}

/** 论坛话题。 */
export interface TopicItem {
  id: number
  title: string
  authorName: string
  replyCount: number
  viewCount: number
  likeCount: number
  content?: string
  status?: string
}

/** 一卡通账户。 */
export interface EcardAccount {
  id: number
  cardNo: string
  balance: number
  subsidyBalance: number
  status: number
}

/** 消费流水。 */
export interface EcardTxn {
  id: number
  txnTime: string
  amount: number
  txnType: string
  merchantName: string
  balance: number
  direction: string
}

/** 账单。 */
export interface FeeBill {
  id: number
  billNo: string
  studentName: string
  feeItemName: string
  amount: number
  paidAmount: number
  billStatus: string
  dueDate: string
}

/** 驾驶舱指标。 */
export interface IndicatorItem {
  id: number
  indicatorName: string
  indicatorCode: string
  category: string
  currentValue: number
  targetValue: number
  unit: string
  trend: string
}

/** 预警记录。 */
export interface WarningRecord {
  id: number
  warnTitle: string
  warnLevel: string
  warnType: string
  triggerTime: string
  handleStatus: string
  handleRemark: string
}
