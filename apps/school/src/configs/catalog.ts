/** 通用台账资源的列定义与权限映射，供 CatalogCrudPage 按 resource 渲染。 */
type Translate = (key: string) => string
type Column = Record<string, unknown>

export interface CatalogSpec {
  columns: (t: Translate) => Column[]
  permPrefix: string
  nameKey?: string
}

const text = (t: Translate, label: string, prop: string, extra: Column = {}): Column => ({
  label: t(label), prop, ...extra,
})

export const CATALOG_SPECS: Record<string, CatalogSpec> = {
  exams: {
    permPrefix: 'school:exam', nameKey: 'examName',
    columns: (t) => [
      text(t, '考试名称', 'examName', { search: true, minWidth: 160 }),
      text(t, '类型', 'examType', { width: 110 }),
      text(t, '日期', 'examDate', { width: 130 }),
      text(t, '地点', 'location', { width: 140 }),
      text(t, '状态', 'streamStatus', { width: 110 }),
      text(t, '学期', 'termId', { width: 90, hide: true }),
      text(t, '备注', 'remark', { hide: true }),
    ],
  },
  homework: {
    permPrefix: 'school:course', nameKey: 'title',
    columns: (t) => [
      text(t, '标题', 'title', { search: true, minWidth: 180 }),
      text(t, '课程', 'courseId', { width: 100 }),
      text(t, '教师', 'teacherId', { width: 100 }),
      text(t, '截止时间', 'dueAt', { width: 160 }),
      text(t, '状态', 'streamStatus', { width: 110 }),
      text(t, '正文', 'contentMd', { type: 'textarea', span: 24, hide: true }),
    ],
  },
  enrollments: {
    permPrefix: 'school:enroll', nameKey: 'reason',
    columns: (t) => [
      text(t, '学生', 'studentId', { width: 110 }),
      text(t, '异动类型', 'changeType', { width: 120 }),
      text(t, '原因', 'reason', { search: true, minWidth: 180 }),
      text(t, '生效日期', 'effectiveDate', { width: 130 }),
      text(t, '状态', 'streamStatus', { width: 110 }),
      text(t, '原组织', 'beforeOrgId', { width: 100, hide: true }),
      text(t, '新组织', 'afterOrgId', { width: 100, hide: true }),
    ],
  },
  awards: {
    permPrefix: 'school:student', nameKey: 'title',
    columns: (t) => [
      text(t, '标题', 'title', { search: true, minWidth: 170 }),
      text(t, '类型', 'recordType', { width: 100 }),
      text(t, '级别', 'level', { width: 100 }),
      text(t, '学生', 'studentId', { width: 100 }),
      text(t, '决定日期', 'decisionDate', { width: 130 }),
      text(t, '原因', 'reason', { hide: true }),
    ],
  },
  aids: {
    permPrefix: 'school:student', nameKey: 'aidType',
    columns: (t) => [
      text(t, '资助类型', 'aidType', { width: 120 }),
      text(t, '学生', 'studentId', { width: 100 }),
      text(t, '金额', 'amount', { type: 'number', width: 110 }),
      text(t, '申请状态', 'applyStatus', { width: 120 }),
      text(t, '学期', 'termId', { width: 90, hide: true }),
      text(t, '备注', 'remark', { search: true, hide: true }),
    ],
  },
  assessments: {
    permPrefix: 'school:student', nameKey: 'dimension',
    columns: (t) => [
      text(t, '学生', 'studentId', { width: 100 }),
      text(t, '维度', 'dimension', { width: 110 }),
      text(t, '自评分', 'selfScore', { type: 'number', width: 100 }),
      text(t, '师评分', 'teacherScore', { type: 'number', width: 100 }),
      text(t, '状态', 'streamStatus', { width: 110 }),
      text(t, '自评', 'selfComment', { type: 'textarea', span: 24, hide: true }),
      text(t, '师评', 'teacherComment', { type: 'textarea', span: 24, hide: true }),
    ],
  },
  alerts: {
    permPrefix: 'school:student', nameKey: 'detail',
    columns: (t) => [
      text(t, '学生', 'studentId', { width: 100 }),
      text(t, '预警类型', 'alertType', { width: 110 }),
      text(t, '级别', 'alertLevel', { width: 100 }),
      text(t, '详情', 'detail', { search: true, minWidth: 180 }),
      text(t, '状态', 'streamStatus', { width: 100 }),
      text(t, '处理说明', 'handleNote', { hide: true }),
    ],
  },
  growth: {
    permPrefix: 'school:student', nameKey: 'title',
    columns: (t) => [
      text(t, '标题', 'title', { search: true, minWidth: 180 }),
      text(t, '学生', 'studentId', { width: 100 }),
      text(t, '类型', 'recordType', { width: 110 }),
      text(t, '记录日期', 'recordDate', { width: 130 }),
      text(t, '正文', 'contentMd', { type: 'textarea', span: 24, hide: true }),
    ],
  },
  'mentor-records': {
    permPrefix: 'school:mentor', nameKey: 'followUp',
    columns: (t) => [
      text(t, '导师', 'mentorId', { width: 100 }),
      text(t, '学生', 'studentId', { width: 100 }),
      text(t, '记录类型', 'recordType', { width: 110 }),
      text(t, '日期', 'recordDate', { width: 130 }),
      text(t, '跟进', 'followUp', { search: true, minWidth: 160 }),
      text(t, '内容', 'contentMd', { type: 'textarea', span: 24, hide: true }),
    ],
  },
  'home-contacts': {
    permPrefix: 'school:mentor', nameKey: 'followUp',
    columns: (t) => [
      text(t, '学生', 'studentId', { width: 100 }),
      text(t, '联系方式', 'contactType', { width: 110 }),
      text(t, '日期', 'contactDate', { width: 130 }),
      text(t, '跟进', 'followUp', { search: true, minWidth: 160 }),
      text(t, '内容', 'contentMd', { type: 'textarea', span: 24, hide: true }),
    ],
  },
  meetings: {
    permPrefix: 'school:office', nameKey: 'meetingTitle',
    columns: (t) => [
      text(t, '会议主题', 'meetingTitle', { search: true, minWidth: 180 }),
      text(t, '类型', 'meetingType', { width: 110 }),
      text(t, '时间', 'meetingDate', { width: 160 }),
      text(t, '地点', 'location', { width: 130 }),
      text(t, '状态', 'streamStatus', { width: 110 }),
      text(t, '纪要', 'minutesMd', { type: 'textarea', span: 24, hide: true }),
    ],
  },
  calendar: {
    permPrefix: 'school:office', nameKey: 'eventTitle',
    columns: (t) => [
      text(t, '事项', 'eventTitle', { search: true, minWidth: 180 }),
      text(t, '类型', 'eventType', { width: 110 }),
      text(t, '日期', 'eventDate', { width: 130 }),
      text(t, '启用', 'status', { type: 'switch', width: 90 }),
      text(t, '备注', 'remark', { hide: true }),
    ],
  },
  dorms: {
    permPrefix: 'school:logistics', nameKey: 'dormCode',
    columns: (t) => [
      text(t, '宿舍编码', 'dormCode', { search: true, width: 130 }),
      text(t, '楼栋', 'building', { search: true, width: 130 }),
      text(t, '房间号', 'roomNo', { width: 110 }),
      text(t, '床位', 'capacity', { type: 'number', width: 90 }),
      text(t, '启用', 'status', { type: 'switch', width: 90 }),
    ],
  },
  'dorm-assigns': {
    permPrefix: 'school:logistics', nameKey: 'studentId',
    columns: (t) => [
      text(t, '宿舍', 'dormId', { width: 110 }),
      text(t, '学生', 'studentId', { width: 100 }),
      text(t, '入住日期', 'checkInDate', { width: 130 }),
      text(t, '退宿日期', 'checkOutDate', { width: 130 }),
      text(t, '状态', 'streamStatus', { width: 100 }),
    ],
  },
  repairs: {
    permPrefix: 'school:logistics', nameKey: 'location',
    columns: (t) => [
      text(t, '位置', 'location', { search: true, minWidth: 160 }),
      text(t, '类型', 'repairType', { width: 110 }),
      text(t, '处理状态', 'handleStatus', { width: 120 }),
      text(t, '描述', 'description', { search: true, minWidth: 180 }),
      text(t, '处理说明', 'handleNote', { hide: true }),
    ],
  },
  cards: {
    permPrefix: 'school:logistics', nameKey: 'cardNo',
    columns: (t) => [
      text(t, '卡号', 'cardNo', { search: true, width: 150 }),
      text(t, '用户', 'userId', { width: 100 }),
      text(t, '类型', 'cardType', { width: 110 }),
      text(t, '余额', 'balance', { type: 'number', width: 110 }),
      text(t, '启用', 'status', { type: 'switch', width: 90 }),
    ],
  },
  books: {
    permPrefix: 'school:logistics', nameKey: 'bookTitle',
    columns: (t) => [
      text(t, '书名', 'bookTitle', { search: true, minWidth: 180 }),
      text(t, '作者', 'author', { search: true, width: 130 }),
      text(t, 'ISBN', 'isbn', { width: 130 }),
      text(t, '馆藏', 'totalCount', { type: 'number', width: 90 }),
      text(t, '可借', 'availableCount', { type: 'number', width: 90 }),
    ],
  },
  borrows: {
    permPrefix: 'school:logistics', nameKey: 'bookId',
    columns: (t) => [
      text(t, '图书', 'bookId', { width: 100 }),
      text(t, '借阅人', 'userId', { width: 100 }),
      text(t, '借出', 'borrowDate', { width: 130 }),
      text(t, '应还', 'dueDate', { width: 130 }),
      text(t, '状态', 'streamStatus', { width: 100 }),
    ],
  },
  assets: {
    permPrefix: 'school:logistics', nameKey: 'assetName',
    columns: (t) => [
      text(t, '资产编号', 'assetNo', { search: true, width: 130 }),
      text(t, '资产名称', 'assetName', { search: true, minWidth: 160 }),
      text(t, '类型', 'assetType', { width: 110 }),
      text(t, '位置', 'location', { width: 130 }),
      text(t, '状态', 'status', { type: 'switch', width: 90 }),
    ],
  },
  'research-projects': {
    permPrefix: 'school:research', nameKey: 'projectName',
    columns: (t) => [
      text(t, '项目名称', 'projectName', { search: true, minWidth: 180 }),
      text(t, '负责人', 'ownerId', { width: 100 }),
      text(t, '级别', 'level', { width: 100 }),
      text(t, '经费', 'fundAmount', { type: 'number', width: 110 }),
      text(t, '状态', 'streamStatus', { width: 110 }),
    ],
  },
  'research-outputs': {
    permPrefix: 'school:research', nameKey: 'title',
    columns: (t) => [
      text(t, '成果名称', 'title', { search: true, minWidth: 180 }),
      text(t, '类型', 'outputType', { width: 110 }),
      text(t, '负责人', 'ownerId', { width: 100 }),
      text(t, '发布日期', 'publishDate', { width: 130 }),
    ],
  },
  'teaching-research': {
    permPrefix: 'school:research', nameKey: 'activityTitle',
    columns: (t) => [
      text(t, '活动主题', 'activityTitle', { search: true, minWidth: 180 }),
      text(t, '组织', 'orgId', { width: 100 }),
      text(t, '日期', 'activityDate', { width: 130 }),
      text(t, '状态', 'streamStatus', { width: 110 }),
    ],
  },
  visitors: {
    permPrefix: 'school:analytics', nameKey: 'visitorName',
    columns: (t) => [
      text(t, '访客姓名', 'visitorName', { search: true, width: 130 }),
      text(t, '电话', 'visitorPhone', { search: true, width: 130 }),
      text(t, '到访时间', 'visitDate', { width: 160 }),
      text(t, '状态', 'streamStatus', { width: 110 }),
    ],
  },
  'access-logs': {
    permPrefix: 'school:analytics', nameKey: 'gateName',
    columns: (t) => [
      text(t, '用户', 'userId', { width: 100 }),
      text(t, '方向', 'accessType', { width: 90 }),
      text(t, '门禁点', 'gateName', { search: true, width: 140 }),
      text(t, '时间', 'accessAt', { width: 160 }),
    ],
  },
  messages: {
    permPrefix: 'school:analytics', nameKey: 'title',
    columns: (t) => [
      text(t, '标题', 'title', { search: true, minWidth: 180 }),
      text(t, '接收人', 'receiverId', { width: 100 }),
      text(t, '渠道', 'channel', { width: 100 }),
      text(t, '已读', 'readFlag', { type: 'switch', width: 90 }),
      text(t, '发送时间', 'sendAt', { width: 160 }),
    ],
  },
}

export const DEFAULT_SPEC: CatalogSpec = {
  permPrefix: 'school:student',
  columns: (t) => [text(t, '标题', 'title', { search: true, minWidth: 180 })],
}
