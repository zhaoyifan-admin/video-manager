/** 校务子系统前端数据契约（与 backend/school/routes 的 camelCase 输出对齐）。 */
export interface PageResult<T> {
  items: T[]
  total: number
  page: number
  pageSize: number
}

export interface OptionItem {
  value: string | number
  label: string
  children?: OptionItem[]
}

export interface DashboardOverview {
  schoolName: string
  schoolType: string
  educationSystem: number
  termType: string
  unread: number
  todaySchedules: number
  date: string
}

export interface SchoolProfile {
  id: number
  customerId: number
  schoolCode: string
  schoolName: string
  schoolType: string
  educationSystem: number
  termType: string
  weekStart: number
  principalUserId: number
  status: boolean
  remark: string
  features: Record<string, boolean>
}

export interface OrgItem {
  id: number
  orgType: string
  parentId: number
  orgName: string
  orgCode: string
  deptId: number
  sortNo: number
  status: boolean
  memberCount?: number
  children?: OrgItem[]
}

export interface OrgMember {
  id: number
  orgId: number
  userId: number
  username: string
  memberType: string
  status: boolean
}

export interface TermItem {
  id: number
  termName: string
  startDate: string
  endDate: string
  status: boolean
}

export interface NoticeItem {
  id: number
  title: string
  category: string
  publisherId: number
  publisherName?: string
  publishAt: string | null
  expireAt: string | null
  topFlag: boolean
  status: string
  readCount?: number
  createdAt: string
  contentMd?: string
  audience?: AudienceItem[]
}

export interface AudienceItem {
  id?: number
  targetType: string
  targetId: number
  excludeFlag: boolean
  label?: string
}

export interface RegulationItem {
  id: number
  title: string
  category: string
  orgId: number
  currentVersion: number
  status: boolean
  versionNo?: string
  effectiveFrom?: string
  createdAt: string
}

export interface RegulationVersion {
  id: number
  regulationId: number
  versionNo: string
  contentMd: string
  attachmentJson: unknown
  effectiveFrom: string
  effectiveTo: string | null
  changeNote: string
  status: string
  createdBy: number
  createdAt: string
}

export interface PeriodItem {
  id: number
  termId: number
  periodName: string
  startTime: string
  endTime: string
  sortNo: number
}

export interface CourseItem {
  id: number
  courseCode: string
  courseName: string
  credit: number
  status: boolean
}

export interface ScheduleItem {
  id: number
  termId: number
  courseId: number
  courseName?: string
  teacherId: number
  teacherName?: string
  classOrgId: number
  className?: string
  room: string
  weekday: number
  periodId: number
  periodName?: string
  weekMask: string
  startWeek: number
  endWeek: number
  status: boolean
}

export interface ScheduleConflict {
  type: string
  message: string
  scheduleId?: number
}

export interface ScheduleDay {
  weekday: number
  date?: string
  periods: Array<{ periodId: number; periodName: string; startTime: string; endTime: string; items: ScheduleItem[] }>
}
