-- ============================================================
-- 智慧校园扩展（P6–P12）幂等迁移
-- 依赖：schema_school.sql（school_profile / school_feature / school_org / sys_menu_component 等）
-- 约定：业务表全部带 customer_id；历史类表只增不改；状态机字段统一 stream_status。
-- 重复执行安全：CREATE TABLE IF NOT EXISTS + INSERT IGNORE + 条件 UPDATE。
-- ============================================================

-- ---------- P6 教务核心 ----------
CREATE TABLE IF NOT EXISTS school_exam (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  customer_id INT UNSIGNED NOT NULL,
  term_id INT UNSIGNED NOT NULL DEFAULT 0,
  exam_name VARCHAR(120) NOT NULL,
  exam_type VARCHAR(32) NOT NULL DEFAULT 'MONTHLY',
  exam_date DATE NULL,
  location VARCHAR(120) NOT NULL DEFAULT '',
  stream_status VARCHAR(20) NOT NULL DEFAULT 'DRAFT',
  remark VARCHAR(255) NOT NULL DEFAULT '',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  KEY idx_customer_term (customer_id, term_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='考务：考试安排';

CREATE TABLE IF NOT EXISTS school_homework (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  customer_id INT UNSIGNED NOT NULL,
  term_id INT UNSIGNED NOT NULL DEFAULT 0,
  course_id INT UNSIGNED NOT NULL DEFAULT 0,
  teacher_id INT UNSIGNED NOT NULL DEFAULT 0,
  title VARCHAR(160) NOT NULL,
  content_md TEXT NULL,
  due_at DATETIME NULL,
  stream_status VARCHAR(20) NOT NULL DEFAULT 'PUBLISHED',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  KEY idx_customer_term (customer_id, term_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='作业布置';

CREATE TABLE IF NOT EXISTS school_enrollment (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  customer_id INT UNSIGNED NOT NULL,
  student_id INT UNSIGNED NOT NULL,
  change_type VARCHAR(32) NOT NULL COMMENT 'TRANSFER/SUSPEND/RESUME/WITHDRAW/GRADUATE',
  before_org_id INT UNSIGNED NOT NULL DEFAULT 0,
  after_org_id INT UNSIGNED NOT NULL DEFAULT 0,
  reason VARCHAR(255) NOT NULL DEFAULT '',
  effective_date DATE NULL,
  operator_id INT UNSIGNED NOT NULL DEFAULT 0,
  stream_status VARCHAR(20) NOT NULL DEFAULT 'APPROVED',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  KEY idx_customer_student (customer_id, student_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='学籍异动：只增不改';

-- school_course 在 schema_school.sql 已存在；选课功能所需的课程类型/名额用幂等补列。
SET @ddl_course_type = (SELECT IF(COUNT(*) = 0,
  'ALTER TABLE school_course ADD COLUMN course_type VARCHAR(32) NOT NULL DEFAULT ''REQUIRED'' COMMENT ''REQUIRED/ELECTIVE/SUBJECT''',
  'SELECT 1') FROM information_schema.columns
  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'school_course' AND COLUMN_NAME = 'course_type');
PREPARE stmt_course_type FROM @ddl_course_type; EXECUTE stmt_course_type; DEALLOCATE PREPARE stmt_course_type;

SET @ddl_course_capacity = (SELECT IF(COUNT(*) = 0,
  'ALTER TABLE school_course ADD COLUMN capacity INT NOT NULL DEFAULT -1 COMMENT ''选课名额，-1=不限，0=已满''',
  'SELECT 1') FROM information_schema.columns
  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'school_course' AND COLUMN_NAME = 'capacity');
PREPARE stmt_course_capacity FROM @ddl_course_capacity; EXECUTE stmt_course_capacity; DEALLOCATE PREPARE stmt_course_capacity;

-- 存量兼容：旧库 capacity 为 unsigned 时改为有符号并把 0 归一为 -1（不限）。
SET @col_unsigned = (SELECT IF(LOCATE('unsigned', COLUMN_TYPE) > 0, 1, 0)
  FROM information_schema.columns
  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'school_course' AND COLUMN_NAME = 'capacity');
SET @ddl_course_fix = IF(@col_unsigned = 1,
  'ALTER TABLE school_course MODIFY COLUMN capacity INT NOT NULL DEFAULT -1 COMMENT ''选课名额，-1=不限，0=已满''',
  'SELECT 1');
PREPARE stmt_course_fix FROM @ddl_course_fix; EXECUTE stmt_course_fix; DEALLOCATE PREPARE stmt_course_fix;
UPDATE school_course SET capacity = -1 WHERE capacity = 0;

CREATE TABLE IF NOT EXISTS school_course_selection (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  customer_id INT UNSIGNED NOT NULL,
  term_id INT UNSIGNED NOT NULL,
  student_id INT UNSIGNED NOT NULL,
  course_id INT UNSIGNED NOT NULL,
  selection_type VARCHAR(32) NOT NULL DEFAULT 'COURSE' COMMENT 'COURSE 大学选课 / SUBJECT 中学选科',
  stream_status VARCHAR(20) NOT NULL DEFAULT 'SELECTED' COMMENT 'SELECTED/DROPPED',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE KEY uk_term_student_course (customer_id, term_id, student_id, course_id),
  KEY idx_term_course (customer_id, term_id, course_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='选课/选科记录';

CREATE TABLE IF NOT EXISTS school_score (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  customer_id INT UNSIGNED NOT NULL,
  term_id INT UNSIGNED NOT NULL,
  student_id INT UNSIGNED NOT NULL,
  course_id INT UNSIGNED NOT NULL,
  exam_id INT UNSIGNED NOT NULL DEFAULT 0,
  exam_type VARCHAR(32) NOT NULL DEFAULT 'FINAL',
  score DECIMAL(5,2) NULL,
  credit DECIMAL(4,1) NOT NULL DEFAULT 0,
  teacher_id INT UNSIGNED NOT NULL DEFAULT 0,
  stream_status VARCHAR(20) NOT NULL DEFAULT 'DRAFT' COMMENT 'DRAFT/SUBMITTED/APPROVED',
  remark VARCHAR(255) NOT NULL DEFAULT '',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  UNIQUE KEY uk_term_student_course_exam (customer_id, term_id, student_id, course_id, exam_id),
  KEY idx_teacher (customer_id, term_id, teacher_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='成绩：录入-提交-审核状态机';

-- ---------- P7 学生发展 ----------
CREATE TABLE IF NOT EXISTS school_award (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  customer_id INT UNSIGNED NOT NULL,
  student_id INT UNSIGNED NOT NULL,
  record_type VARCHAR(20) NOT NULL COMMENT 'AWARD/PUNISH',
  level VARCHAR(32) NOT NULL DEFAULT '',
  title VARCHAR(160) NOT NULL,
  reason VARCHAR(500) NOT NULL DEFAULT '',
  decision_date DATE NULL,
  operator_id INT UNSIGNED NOT NULL DEFAULT 0,
  stream_status VARCHAR(20) NOT NULL DEFAULT 'APPROVED',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  KEY idx_customer_student (customer_id, student_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='奖惩记录';

CREATE TABLE IF NOT EXISTS school_financial_aid (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  customer_id INT UNSIGNED NOT NULL,
  student_id INT UNSIGNED NOT NULL,
  term_id INT UNSIGNED NOT NULL DEFAULT 0,
  aid_type VARCHAR(32) NOT NULL COMMENT 'SCHOLARSHIP/GRANT/LOAN/WORKSTUDY',
  amount DECIMAL(10,2) NOT NULL DEFAULT 0,
  apply_status VARCHAR(20) NOT NULL DEFAULT 'SUBMITTED' COMMENT 'SUBMITTED/APPROVED/REJECTED/PAID',
  reviewer_id INT UNSIGNED NOT NULL DEFAULT 0,
  remark VARCHAR(255) NOT NULL DEFAULT '',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  KEY idx_customer_student (customer_id, student_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='资助与奖学金';

CREATE TABLE IF NOT EXISTS school_assessment (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  customer_id INT UNSIGNED NOT NULL,
  student_id INT UNSIGNED NOT NULL,
  term_id INT UNSIGNED NOT NULL DEFAULT 0,
  dimension VARCHAR(20) NOT NULL COMMENT 'MORAL/INTELLECTUAL/PHYSICAL/AESTHETIC/LABOR',
  self_score DECIMAL(5,2) NULL,
  teacher_score DECIMAL(5,2) NULL,
  self_comment TEXT NULL,
  teacher_comment TEXT NULL,
  stream_status VARCHAR(20) NOT NULL DEFAULT 'DRAFT',
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  UNIQUE KEY uk_term_student_dim (customer_id, term_id, student_id, dimension)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='综合素质评价（五维）';

CREATE TABLE IF NOT EXISTS school_alert (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  customer_id INT UNSIGNED NOT NULL,
  student_id INT UNSIGNED NOT NULL,
  alert_type VARCHAR(32) NOT NULL COMMENT 'ACADEMIC/ATTENDANCE/CREDIT/PSYCHO',
  alert_level VARCHAR(20) NOT NULL DEFAULT 'MEDIUM' COMMENT 'LOW/MEDIUM/HIGH',
  detail VARCHAR(500) NOT NULL DEFAULT '',
  source VARCHAR(64) NOT NULL DEFAULT '',
  stream_status VARCHAR(20) NOT NULL DEFAULT 'OPEN' COMMENT 'OPEN/HANDLED/CLOSED',
  handle_note VARCHAR(500) NOT NULL DEFAULT '',
  handler_id INT UNSIGNED NOT NULL DEFAULT 0,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  KEY idx_customer_status (customer_id, stream_status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='学业/行为预警';

CREATE TABLE IF NOT EXISTS school_growth_record (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  customer_id INT UNSIGNED NOT NULL,
  student_id INT UNSIGNED NOT NULL,
  record_type VARCHAR(32) NOT NULL DEFAULT 'ACTIVITY',
  title VARCHAR(160) NOT NULL,
  content_md TEXT NULL,
  record_date DATE NULL,
  operator_id INT UNSIGNED NOT NULL DEFAULT 0,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  KEY idx_customer_student (customer_id, student_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='成长档案';

-- ---------- P8 德育与导师 ----------
CREATE TABLE IF NOT EXISTS school_mentor_group (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  customer_id INT UNSIGNED NOT NULL,
  term_id INT UNSIGNED NOT NULL DEFAULT 0,
  mentor_id INT UNSIGNED NOT NULL,
  student_id INT UNSIGNED NOT NULL,
  mentor_type VARCHAR(32) NOT NULL DEFAULT 'ACADEMIC' COMMENT 'ACADEMIC/THESIS/HEAD_TEACHER/COUNSELOR',
  status TINYINT(1) NOT NULL DEFAULT 1,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE KEY uk_term_mentor_student (customer_id, term_id, mentor_id, student_id, mentor_type),
  KEY idx_student (customer_id, student_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='导师-学生关系';

CREATE TABLE IF NOT EXISTS school_mentor_record (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  customer_id INT UNSIGNED NOT NULL,
  mentor_id INT UNSIGNED NOT NULL,
  student_id INT UNSIGNED NOT NULL,
  record_type VARCHAR(32) NOT NULL COMMENT 'TALK/GUIDANCE/CLASS_MEETING/THESIS',
  content_md TEXT NULL,
  follow_up VARCHAR(500) NOT NULL DEFAULT '',
  record_date DATE NULL,
  stream_status VARCHAR(20) NOT NULL DEFAULT 'DONE',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  KEY idx_mentor (customer_id, mentor_id),
  KEY idx_student (customer_id, student_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='谈心/指导记录（敏感，字段级权限）';

CREATE TABLE IF NOT EXISTS school_home_contact (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  customer_id INT UNSIGNED NOT NULL,
  student_id INT UNSIGNED NOT NULL,
  parent_id INT UNSIGNED NOT NULL DEFAULT 0,
  teacher_id INT UNSIGNED NOT NULL DEFAULT 0,
  contact_type VARCHAR(20) NOT NULL DEFAULT 'MESSAGE' COMMENT 'VISIT/CALL/MESSAGE',
  content_md TEXT NULL,
  contact_date DATE NULL,
  follow_up VARCHAR(500) NOT NULL DEFAULT '',
  stream_status VARCHAR(20) NOT NULL DEFAULT 'DONE',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  KEY idx_customer_student (customer_id, student_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='家校沟通记录';

-- ---------- P9 行政办公 ----------
CREATE TABLE IF NOT EXISTS school_document (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  customer_id INT UNSIGNED NOT NULL,
  doc_no VARCHAR(64) NOT NULL DEFAULT '',
  title VARCHAR(200) NOT NULL,
  doc_type VARCHAR(32) NOT NULL DEFAULT 'NOTICE',
  content_md TEXT NULL,
  drafter_id INT UNSIGNED NOT NULL DEFAULT 0,
  current_node VARCHAR(64) NOT NULL DEFAULT '',
  stream_status VARCHAR(20) NOT NULL DEFAULT 'DRAFT' COMMENT 'DRAFT/SUBMITTED/APPROVED/REJECTED/ARCHIVED',
  remark VARCHAR(255) NOT NULL DEFAULT '',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  KEY idx_customer_status (customer_id, stream_status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='公文流转';

CREATE TABLE IF NOT EXISTS school_meeting (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  customer_id INT UNSIGNED NOT NULL,
  meeting_title VARCHAR(200) NOT NULL,
  meeting_type VARCHAR(32) NOT NULL DEFAULT 'REGULAR',
  meeting_date DATETIME NULL,
  location VARCHAR(120) NOT NULL DEFAULT '',
  host_id INT UNSIGNED NOT NULL DEFAULT 0,
  attendee_json JSON NULL,
  content_md TEXT NULL,
  minutes_md TEXT NULL,
  stream_status VARCHAR(20) NOT NULL DEFAULT 'SCHEDULED',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  KEY idx_customer_date (customer_id, meeting_date)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='会议管理';

CREATE TABLE IF NOT EXISTS school_approval (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  customer_id INT UNSIGNED NOT NULL,
  approval_type VARCHAR(32) NOT NULL COMMENT 'LEAVE/SEAL/PURCHASE/OTHER',
  applicant_id INT UNSIGNED NOT NULL DEFAULT 0,
  title VARCHAR(200) NOT NULL,
  reason VARCHAR(500) NOT NULL DEFAULT '',
  payload_json JSON NULL,
  current_approver_id INT UNSIGNED NOT NULL DEFAULT 0,
  stream_status VARCHAR(20) NOT NULL DEFAULT 'DRAFT' COMMENT 'DRAFT/SUBMITTED/APPROVED/REJECTED',
  approved_at DATETIME NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  KEY idx_customer_status (customer_id, stream_status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='通用审批';

CREATE TABLE IF NOT EXISTS school_calendar (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  customer_id INT UNSIGNED NOT NULL,
  term_id INT UNSIGNED NOT NULL DEFAULT 0,
  event_title VARCHAR(160) NOT NULL,
  event_type VARCHAR(32) NOT NULL DEFAULT 'EVENT',
  event_date DATE NULL,
  remark VARCHAR(255) NOT NULL DEFAULT '',
  status TINYINT(1) NOT NULL DEFAULT 1,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  KEY idx_customer_date (customer_id, event_date)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='校历与日程';

-- ---------- P10 校园服务与后勤 ----------
CREATE TABLE IF NOT EXISTS school_dorm (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  customer_id INT UNSIGNED NOT NULL,
  dorm_code VARCHAR(64) NOT NULL,
  building VARCHAR(120) NOT NULL DEFAULT '',
  room_no VARCHAR(32) NOT NULL DEFAULT '',
  capacity INT UNSIGNED NOT NULL DEFAULT 0,
  status TINYINT(1) NOT NULL DEFAULT 1,
  remark VARCHAR(255) NOT NULL DEFAULT '',
  UNIQUE KEY uk_customer_code (customer_id, dorm_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='宿舍';

CREATE TABLE IF NOT EXISTS school_dorm_assign (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  customer_id INT UNSIGNED NOT NULL,
  dorm_id INT UNSIGNED NOT NULL,
  student_id INT UNSIGNED NOT NULL,
  check_in_date DATE NULL,
  check_out_date DATE NULL,
  stream_status VARCHAR(20) NOT NULL DEFAULT 'ACTIVE' COMMENT 'ACTIVE/LEFT',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  KEY idx_customer_student (customer_id, student_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='宿舍入住';

CREATE TABLE IF NOT EXISTS school_repair (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  customer_id INT UNSIGNED NOT NULL,
  reporter_id INT UNSIGNED NOT NULL DEFAULT 0,
  location VARCHAR(160) NOT NULL DEFAULT '',
  repair_type VARCHAR(32) NOT NULL DEFAULT 'OTHER',
  description VARCHAR(500) NOT NULL DEFAULT '',
  handler_id INT UNSIGNED NOT NULL DEFAULT 0,
  handle_status VARCHAR(20) NOT NULL DEFAULT 'PENDING' COMMENT 'PENDING/PROCESSING/DONE/CLOSED',
  handle_note VARCHAR(500) NOT NULL DEFAULT '',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  KEY idx_customer_status (customer_id, handle_status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='报修工单';

CREATE TABLE IF NOT EXISTS school_card (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  customer_id INT UNSIGNED NOT NULL,
  user_id INT UNSIGNED NOT NULL,
  card_no VARCHAR(64) NOT NULL,
  card_type VARCHAR(32) NOT NULL DEFAULT 'CAMPUS',
  balance DECIMAL(10,2) NOT NULL DEFAULT 0,
  status TINYINT(1) NOT NULL DEFAULT 1,
  UNIQUE KEY uk_customer_card (customer_id, card_no),
  KEY idx_customer_user (customer_id, user_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='一卡通';

CREATE TABLE IF NOT EXISTS school_book (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  customer_id INT UNSIGNED NOT NULL,
  isbn VARCHAR(32) NOT NULL DEFAULT '',
  book_title VARCHAR(200) NOT NULL,
  author VARCHAR(120) NOT NULL DEFAULT '',
  publisher VARCHAR(120) NOT NULL DEFAULT '',
  total_count INT UNSIGNED NOT NULL DEFAULT 1,
  available_count INT UNSIGNED NOT NULL DEFAULT 1,
  status TINYINT(1) NOT NULL DEFAULT 1,
  KEY idx_customer_title (customer_id, book_title)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='图书';

CREATE TABLE IF NOT EXISTS school_borrow (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  customer_id INT UNSIGNED NOT NULL,
  book_id INT UNSIGNED NOT NULL,
  user_id INT UNSIGNED NOT NULL,
  borrow_date DATE NULL,
  due_date DATE NULL,
  return_date DATE NULL,
  stream_status VARCHAR(20) NOT NULL DEFAULT 'BORROWED' COMMENT 'BORROWED/RETURNED/OVERDUE',
  KEY idx_customer_user (customer_id, user_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='借阅';

CREATE TABLE IF NOT EXISTS school_asset (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  customer_id INT UNSIGNED NOT NULL,
  asset_no VARCHAR(64) NOT NULL,
  asset_name VARCHAR(160) NOT NULL,
  asset_type VARCHAR(32) NOT NULL DEFAULT 'OTHER',
  location VARCHAR(120) NOT NULL DEFAULT '',
  custodian_id INT UNSIGNED NOT NULL DEFAULT 0,
  purchase_date DATE NULL,
  status TINYINT(1) NOT NULL DEFAULT 1,
  remark VARCHAR(255) NOT NULL DEFAULT '',
  UNIQUE KEY uk_customer_asset (customer_id, asset_no)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='资产';

-- ---------- P11 科研与教研 ----------
CREATE TABLE IF NOT EXISTS school_research_project (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  customer_id INT UNSIGNED NOT NULL,
  owner_id INT UNSIGNED NOT NULL DEFAULT 0,
  project_name VARCHAR(200) NOT NULL,
  project_type VARCHAR(32) NOT NULL DEFAULT 'RESEARCH',
  level VARCHAR(32) NOT NULL DEFAULT '',
  fund_amount DECIMAL(12,2) NOT NULL DEFAULT 0,
  start_date DATE NULL,
  end_date DATE NULL,
  stream_status VARCHAR(20) NOT NULL DEFAULT 'ONGOING' COMMENT 'APPLY/ONGOING/DONE',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  KEY idx_customer_owner (customer_id, owner_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='科研项目（大学）';

CREATE TABLE IF NOT EXISTS school_research_output (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  customer_id INT UNSIGNED NOT NULL,
  owner_id INT UNSIGNED NOT NULL DEFAULT 0,
  output_type VARCHAR(32) NOT NULL COMMENT 'PAPER/PATENT/AWARD',
  title VARCHAR(200) NOT NULL,
  publish_date DATE NULL,
  level VARCHAR(32) NOT NULL DEFAULT '',
  remark VARCHAR(255) NOT NULL DEFAULT '',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  KEY idx_customer_owner (customer_id, owner_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='科研成果';

CREATE TABLE IF NOT EXISTS school_teaching_research (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  customer_id INT UNSIGNED NOT NULL,
  org_id INT UNSIGNED NOT NULL DEFAULT 0,
  owner_id INT UNSIGNED NOT NULL DEFAULT 0,
  activity_title VARCHAR(200) NOT NULL,
  activity_date DATE NULL,
  content_md TEXT NULL,
  stream_status VARCHAR(20) NOT NULL DEFAULT 'DONE',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  KEY idx_customer_org (customer_id, org_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='教研活动（中学）';

-- ---------- P12 安全与消息 ----------
CREATE TABLE IF NOT EXISTS school_visitor (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  customer_id INT UNSIGNED NOT NULL,
  visitor_name VARCHAR(80) NOT NULL,
  visitor_phone VARCHAR(32) NOT NULL DEFAULT '',
  visit_user_id INT UNSIGNED NOT NULL DEFAULT 0,
  visit_date DATETIME NULL,
  leave_date DATETIME NULL,
  stream_status VARCHAR(20) NOT NULL DEFAULT 'VISITING' COMMENT 'VISITING/LEFT',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  KEY idx_customer_status (customer_id, stream_status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='访客';

CREATE TABLE IF NOT EXISTS school_access_log (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  customer_id INT UNSIGNED NOT NULL,
  user_id INT UNSIGNED NOT NULL,
  access_type VARCHAR(10) NOT NULL DEFAULT 'IN' COMMENT 'IN/OUT',
  gate_name VARCHAR(120) NOT NULL DEFAULT '',
  access_at DATETIME NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  KEY idx_customer_user (customer_id, user_id, access_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='门禁出入记录';

CREATE TABLE IF NOT EXISTS school_message (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  customer_id INT UNSIGNED NOT NULL,
  receiver_id INT UNSIGNED NOT NULL,
  title VARCHAR(160) NOT NULL,
  content_md TEXT NULL,
  channel VARCHAR(20) NOT NULL DEFAULT 'INBOX' COMMENT 'INBOX/SMS/WECHAT',
  read_flag TINYINT(1) NOT NULL DEFAULT 0,
  send_at DATETIME NULL,
  stream_status VARCHAR(20) NOT NULL DEFAULT 'SENT',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  KEY idx_receiver (customer_id, receiver_id, read_flag)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='消息推送';

-- ============================================================
-- 功能开关：新增差异配置（INSERT IGNORE，不覆盖已有值）
-- ============================================================
INSERT IGNORE INTO school_feature (customer_id, feature_key, enabled_flag, config_json)
SELECT p.customer_id, 'academic.credit',
       IF(p.school_type IN ('university','vocational'), 1, 0), NULL FROM school_profile p;
INSERT IGNORE INTO school_feature (customer_id, feature_key, enabled_flag, config_json)
SELECT p.customer_id, 'academic.course_select',
       IF(p.school_type = 'university', 1, 0), NULL FROM school_profile p;
INSERT IGNORE INTO school_feature (customer_id, feature_key, enabled_flag, config_json)
SELECT p.customer_id, 'academic.subject_select',
       IF(p.school_type = 'middle', 1, 0), NULL FROM school_profile p;
INSERT IGNORE INTO school_feature (customer_id, feature_key, enabled_flag, config_json)
SELECT p.customer_id, 'eval.comprehensive', 1, NULL FROM school_profile p;
INSERT IGNORE INTO school_feature (customer_id, feature_key, enabled_flag, config_json)
SELECT p.customer_id, 'mentor.thesis',
       IF(p.school_type = 'university', 1, 0), NULL FROM school_profile p;
INSERT IGNORE INTO school_feature (customer_id, feature_key, enabled_flag, config_json)
SELECT p.customer_id, 'mentor.head_teacher',
       IF(p.school_type IN ('middle','primary'), 1, 0), NULL FROM school_profile p;
INSERT IGNORE INTO school_feature (customer_id, feature_key, enabled_flag, config_json)
SELECT p.customer_id, 'parent.portal', 1, NULL FROM school_profile p;
INSERT IGNORE INTO school_feature (customer_id, feature_key, enabled_flag, config_json)
SELECT p.customer_id, 'analytics.employment',
       IF(p.school_type = 'university', 1, 0), NULL FROM school_profile p;
INSERT IGNORE INTO school_feature (customer_id, feature_key, enabled_flag, config_json)
SELECT p.customer_id, 'analytics.exam',
       IF(p.school_type IN ('middle','primary'), 1, 0), NULL FROM school_profile p;

-- ============================================================
-- 组件注册表：台账类资源共用一个通用页面，复杂功能单独组件
-- ============================================================
INSERT IGNORE INTO sys_menu_component (sub_code, component_key, component_path, label, sort_no) VALUES
  ('school', 'SchoolCatalogCrud',   'CatalogCrudPage.vue',      '通用台账管理',  120),
  ('school', 'SchoolCourseSelect',  'CourseSelectionPage.vue',  '选课管理',      130),
  ('school', 'SchoolScoreManage',   'ScoreManagePage.vue',      '成绩管理',      140),
  ('school', 'SchoolApprovalFlow',  'ApprovalPage.vue',         '审批流转',      150),
  ('school', 'SchoolMentorGroup',   'MentorGroupPage.vue',      '导师分配',      160),
  ('school', 'SchoolAnalytics',     'AnalyticsPage.vue',        '数据决策',      170),
  ('school', 'SchoolMyCourses',     'view/MyCoursesPage.vue',   '我的选课',      180);

-- ============================================================
-- 菜单：每个功能域一个 DIR，资源页挂其下；component_props.resource 传通用页资源名
-- 字段：menu_code, parent_code, menu_type, title, route_path, component_key, icon_key, permission_code, sub_code, sort_no, visible_flag, cache_flag
-- ============================================================
INSERT IGNORE INTO sys_menu
  (menu_code, parent_code, menu_type, title, route_path, component_key, icon_key, permission_code, sub_code, sort_no, visible_flag, cache_flag)
VALUES
  ('school-academic', 'school-root', 'DIR', '教务教学', '', '', 'reading', '', 'school', 710, 0, 0),
  ('school-exam', 'school-academic', 'MENU', '考务管理', '/school/exams', 'SchoolCatalogCrud', 'calendar', 'school:exam:list', 'school', 711, 0, 0),
  ('school-homework', 'school-academic', 'MENU', '作业管理', '/school/homework', 'SchoolCatalogCrud', 'edit', 'school:course:list', 'school', 712, 0, 0),
  ('school-course-select', 'school-academic', 'MENU', '选课选科', '/school/course-selection', 'SchoolCourseSelect', 'select', 'school:course:list', 'school', 713, 0, 0),
  ('school-score', 'school-academic', 'MENU', '成绩管理', '/school/scores', 'SchoolScoreManage', 'data', 'school:score:list', 'school', 714, 0, 0),
  ('school-enrollment', 'school-academic', 'MENU', '学籍管理', '/school/enrollments', 'SchoolCatalogCrud', 'user', 'school:enroll:list', 'school', 715, 0, 0),
  ('school-development', 'school-root', 'DIR', '学生发展', '', '', 'growth', '', 'school', 720, 0, 0),
  ('school-award', 'school-development', 'MENU', '奖惩管理', '/school/awards', 'SchoolCatalogCrud', 'medal', 'school:student:list', 'school', 721, 0, 0),
  ('school-aid', 'school-development', 'MENU', '资助奖学金', '/school/aids', 'SchoolCatalogCrud', 'money', 'school:student:list', 'school', 722, 0, 0),
  ('school-assessment', 'school-development', 'MENU', '综合素质评价', '/school/assessments', 'SchoolCatalogCrud', 'star', 'school:student:list', 'school', 723, 0, 0),
  ('school-alert', 'school-development', 'MENU', '学业预警', '/school/alerts', 'SchoolCatalogCrud', 'warning', 'school:student:list', 'school', 724, 0, 0),
  ('school-growth', 'school-development', 'MENU', '成长档案', '/school/growth', 'SchoolCatalogCrud', 'folder', 'school:student:list', 'school', 725, 0, 0),
  ('school-mentor', 'school-root', 'DIR', '德育与导师', '', '', 'guide', '', 'school', 730, 0, 0),
  ('school-mentor-group', 'school-mentor', 'MENU', '导师分配', '/school/mentor-groups', 'SchoolMentorGroup', 'link', 'school:mentor:list', 'school', 731, 0, 0),
  ('school-mentor-record', 'school-mentor', 'MENU', '谈心指导', '/school/mentor-records', 'SchoolCatalogCrud', 'chat', 'school:mentor:list', 'school', 732, 0, 0),
  ('school-home-contact', 'school-mentor', 'MENU', '家校沟通', '/school/home-contacts', 'SchoolCatalogCrud', 'phone', 'school:mentor:list', 'school', 733, 0, 0),
  ('school-office', 'school-root', 'DIR', '行政办公', '', '', 'office', '', 'school', 740, 0, 0),
  ('school-document', 'school-office', 'MENU', '公文流转', '/school/documents', 'SchoolApprovalFlow', 'document', 'school:office:list', 'school', 741, 0, 0),
  ('school-meeting', 'school-office', 'MENU', '会议管理', '/school/meetings', 'SchoolCatalogCrud', 'calendar', 'school:office:list', 'school', 742, 0, 0),
  ('school-approval', 'school-office', 'MENU', '通用审批', '/school/approvals', 'SchoolApprovalFlow', 'check', 'school:office:list', 'school', 743, 0, 0),
  ('school-calendar', 'school-office', 'MENU', '校历日程', '/school/calendar', 'SchoolCatalogCrud', 'date', 'school:office:list', 'school', 744, 0, 0),
  ('school-service', 'school-root', 'DIR', '校园服务', '', '', 'service', '', 'school', 750, 0, 0),
  ('school-dorm', 'school-service', 'MENU', '宿舍管理', '/school/dorms', 'SchoolCatalogCrud', 'home', 'school:logistics:list', 'school', 751, 0, 0),
  ('school-dorm-assign', 'school-service', 'MENU', '入住管理', '/school/dorm-assigns', 'SchoolCatalogCrud', 'user', 'school:logistics:list', 'school', 752, 0, 0),
  ('school-repair', 'school-service', 'MENU', '报修服务', '/school/repairs', 'SchoolCatalogCrud', 'tools', 'school:logistics:list', 'school', 753, 0, 0),
  ('school-card', 'school-service', 'MENU', '一卡通', '/school/cards', 'SchoolCatalogCrud', 'credit-card', 'school:logistics:list', 'school', 754, 0, 0),
  ('school-book', 'school-service', 'MENU', '图书管理', '/school/books', 'SchoolCatalogCrud', 'book', 'school:logistics:list', 'school', 755, 0, 0),
  ('school-borrow', 'school-service', 'MENU', '借阅管理', '/school/borrows', 'SchoolCatalogCrud', 'notebook', 'school:logistics:list', 'school', 756, 0, 0),
  ('school-asset', 'school-service', 'MENU', '资产管理', '/school/assets', 'SchoolCatalogCrud', 'box', 'school:logistics:list', 'school', 757, 0, 0),
  ('school-research', 'school-root', 'DIR', '科研与教研', '', '', 'science', '', 'school', 760, 0, 0),
  ('school-research-project', 'school-research', 'MENU', '科研项目', '/school/research-projects', 'SchoolCatalogCrud', 'science', 'school:research:list', 'school', 761, 0, 0),
  ('school-research-output', 'school-research', 'MENU', '科研成果', '/school/research-outputs', 'SchoolCatalogCrud', 'trophy', 'school:research:list', 'school', 762, 0, 0),
  ('school-teaching-research', 'school-research', 'MENU', '教研活动', '/school/teaching-research', 'SchoolCatalogCrud', 'reading', 'school:research:list', 'school', 763, 0, 0),
  ('school-security', 'school-root', 'DIR', '安全与消息', '', '', 'shield', '', 'school', 770, 0, 0),
  ('school-visitor', 'school-security', 'MENU', '访客管理', '/school/visitors', 'SchoolCatalogCrud', 'user', 'school:analytics:list', 'school', 771, 0, 0),
  ('school-access', 'school-security', 'MENU', '门禁记录', '/school/access-logs', 'SchoolCatalogCrud', 'lock', 'school:analytics:list', 'school', 772, 0, 0),
  ('school-message', 'school-security', 'MENU', '消息推送', '/school/messages', 'SchoolCatalogCrud', 'bell', 'school:analytics:list', 'school', 773, 0, 0),
  ('school-analytics', 'school-root', 'MENU', '数据决策', '/school/analytics', 'SchoolAnalytics', 'chart', 'school:analytics:list', 'school', 780, 0, 0),
  ('school-my-courses', 'school-root', 'MENU', '我的选课', '/school/view/courses', 'SchoolMyCourses', 'select', '', 'school', 709, 0, 0);

-- component_props：台账类页面传 resource 名，复杂页面传 mode
UPDATE sys_menu SET component_props = JSON_OBJECT('resource', 'exams')       WHERE menu_code = 'school-exam' AND sub_code = 'school';
UPDATE sys_menu SET component_props = JSON_OBJECT('resource', 'homework')    WHERE menu_code = 'school-homework' AND sub_code = 'school';
UPDATE sys_menu SET component_props = JSON_OBJECT('resource', 'enrollments') WHERE menu_code = 'school-enrollment' AND sub_code = 'school';
UPDATE sys_menu SET component_props = JSON_OBJECT('resource', 'awards')      WHERE menu_code = 'school-award' AND sub_code = 'school';
UPDATE sys_menu SET component_props = JSON_OBJECT('resource', 'aids')        WHERE menu_code = 'school-aid' AND sub_code = 'school';
UPDATE sys_menu SET component_props = JSON_OBJECT('resource', 'assessments') WHERE menu_code = 'school-assessment' AND sub_code = 'school';
UPDATE sys_menu SET component_props = JSON_OBJECT('resource', 'alerts')      WHERE menu_code = 'school-alert' AND sub_code = 'school';
UPDATE sys_menu SET component_props = JSON_OBJECT('resource', 'growth')      WHERE menu_code = 'school-growth' AND sub_code = 'school';
UPDATE sys_menu SET component_props = JSON_OBJECT('resource', 'mentor-records') WHERE menu_code = 'school-mentor-record' AND sub_code = 'school';
UPDATE sys_menu SET component_props = JSON_OBJECT('resource', 'home-contacts') WHERE menu_code = 'school-home-contact' AND sub_code = 'school';
UPDATE sys_menu SET component_props = JSON_OBJECT('resource', 'meetings')    WHERE menu_code = 'school-meeting' AND sub_code = 'school';
UPDATE sys_menu SET component_props = JSON_OBJECT('resource', 'calendar')    WHERE menu_code = 'school-calendar' AND sub_code = 'school';
UPDATE sys_menu SET component_props = JSON_OBJECT('resource', 'dorms')       WHERE menu_code = 'school-dorm' AND sub_code = 'school';
UPDATE sys_menu SET component_props = JSON_OBJECT('resource', 'dorm-assigns') WHERE menu_code = 'school-dorm-assign' AND sub_code = 'school';
UPDATE sys_menu SET component_props = JSON_OBJECT('resource', 'repairs')     WHERE menu_code = 'school-repair' AND sub_code = 'school';
UPDATE sys_menu SET component_props = JSON_OBJECT('resource', 'cards')       WHERE menu_code = 'school-card' AND sub_code = 'school';
UPDATE sys_menu SET component_props = JSON_OBJECT('resource', 'books')       WHERE menu_code = 'school-book' AND sub_code = 'school';
UPDATE sys_menu SET component_props = JSON_OBJECT('resource', 'borrows')     WHERE menu_code = 'school-borrow' AND sub_code = 'school';
UPDATE sys_menu SET component_props = JSON_OBJECT('resource', 'assets')      WHERE menu_code = 'school-asset' AND sub_code = 'school';
UPDATE sys_menu SET component_props = JSON_OBJECT('resource', 'research-projects') WHERE menu_code = 'school-research-project' AND sub_code = 'school';
UPDATE sys_menu SET component_props = JSON_OBJECT('resource', 'research-outputs') WHERE menu_code = 'school-research-output' AND sub_code = 'school';
UPDATE sys_menu SET component_props = JSON_OBJECT('resource', 'teaching-research') WHERE menu_code = 'school-teaching-research' AND sub_code = 'school';
UPDATE sys_menu SET component_props = JSON_OBJECT('resource', 'visitors')    WHERE menu_code = 'school-visitor' AND sub_code = 'school';
UPDATE sys_menu SET component_props = JSON_OBJECT('resource', 'access-logs') WHERE menu_code = 'school-access' AND sub_code = 'school';
UPDATE sys_menu SET component_props = JSON_OBJECT('resource', 'messages')    WHERE menu_code = 'school-message' AND sub_code = 'school';
UPDATE sys_menu SET component_props = JSON_OBJECT('mode', 'document')        WHERE menu_code = 'school-document' AND sub_code = 'school';
UPDATE sys_menu SET component_props = JSON_OBJECT('mode', 'approval')        WHERE menu_code = 'school-approval' AND sub_code = 'school';

-- 按钮权限（catalog 类资源共用的 list/create/update/delete 权限码）
INSERT IGNORE INTO sys_menu
  (menu_code, parent_code, menu_type, title, permission_code, sub_code, sort_no, visible_flag)
VALUES
  ('school-exam-btn-create', 'school-exam', 'BUTTON', '新增考试', 'school:exam:create', 'school', 1, 0),
  ('school-exam-btn-update', 'school-exam', 'BUTTON', '修改考试', 'school:exam:update', 'school', 2, 0),
  ('school-exam-btn-delete', 'school-exam', 'BUTTON', '删除考试', 'school:exam:delete', 'school', 3, 0),
  ('school-score-btn-create', 'school-score', 'BUTTON', '录入成绩', 'school:score:create', 'school', 1, 0),
  ('school-score-btn-update', 'school-score', 'BUTTON', '修改成绩', 'school:score:update', 'school', 2, 0),
  ('school-score-btn-approve', 'school-score', 'BUTTON', '审核成绩', 'school:score:approve', 'school', 3, 0),
  ('school-course-btn-create', 'school-course-select', 'BUTTON', '新增课程', 'school:course:create', 'school', 1, 0),
  ('school-course-btn-select', 'school-course-select', 'BUTTON', '选课操作', 'school:course:select', 'school', 2, 0),
  ('school-enroll-btn-create', 'school-enrollment', 'BUTTON', '学籍异动', 'school:enroll:create', 'school', 1, 0),
  ('school-mentor-btn-assign', 'school-mentor-group', 'BUTTON', '分配导师', 'school:mentor:assign', 'school', 1, 0),
  ('school-mentor-btn-delete', 'school-mentor-group', 'BUTTON', '解除关系', 'school:mentor:delete', 'school', 2, 0),
  ('school-office-btn-submit', 'school-office', 'BUTTON', '提交审批', 'school:office:submit', 'school', 1, 0),
  ('school-office-btn-approve', 'school-office', 'BUTTON', '审批通过', 'school:office:approve', 'school', 2, 0),
  ('school-office-btn-reject', 'school-office', 'BUTTON', '审批退回', 'school:office:reject', 'school', 3, 0),
  ('school-logistics-btn-create', 'school-service', 'BUTTON', '新增后勤记录', 'school:logistics:create', 'school', 1, 0),
  ('school-logistics-btn-update', 'school-service', 'BUTTON', '修改后勤记录', 'school:logistics:update', 'school', 2, 0),
  ('school-logistics-btn-delete', 'school-service', 'BUTTON', '删除后勤记录', 'school:logistics:delete', 'school', 3, 0),
  ('school-student-btn-create', 'school-development', 'BUTTON', '新增学生发展记录', 'school:student:create', 'school', 1, 0),
  ('school-student-btn-update', 'school-development', 'BUTTON', '修改学生发展记录', 'school:student:update', 'school', 2, 0),
  ('school-student-btn-delete', 'school-development', 'BUTTON', '删除学生发展记录', 'school:student:delete', 'school', 3, 0),
  ('school-mentor-btn-create', 'school-mentor', 'BUTTON', '新增德育记录', 'school:mentor:create', 'school', 3, 0),
  ('school-mentor-btn-update', 'school-mentor', 'BUTTON', '修改德育记录', 'school:mentor:update', 'school', 4, 0),
  ('school-office-btn-create', 'school-office', 'BUTTON', '新增行政记录', 'school:office:create', 'school', 4, 0),
  ('school-office-btn-update', 'school-office', 'BUTTON', '修改行政记录', 'school:office:update', 'school', 5, 0),
  ('school-office-btn-delete', 'school-office', 'BUTTON', '删除行政记录', 'school:office:delete', 'school', 6, 0),
  ('school-research-btn-create', 'school-research', 'BUTTON', '新增科研记录', 'school:research:create', 'school', 1, 0),
  ('school-research-btn-update', 'school-research', 'BUTTON', '修改科研记录', 'school:research:update', 'school', 2, 0),
  ('school-research-btn-delete', 'school-research', 'BUTTON', '删除科研记录', 'school:research:delete', 'school', 3, 0),
  ('school-analytics-btn-create', 'school-security', 'BUTTON', '新增安全消息记录', 'school:analytics:create', 'school', 1, 0),
  ('school-analytics-btn-update', 'school-security', 'BUTTON', '修改安全消息记录', 'school:analytics:update', 'school', 2, 0),
  ('school-analytics-btn-delete', 'school-security', 'BUTTON', '删除安全消息记录', 'school:analytics:delete', 'school', 3, 0);

-- 父级 ID 回填
UPDATE sys_menu m JOIN sys_menu p ON p.menu_code = m.parent_code
SET m.parent_id = p.id
WHERE m.sub_code = 'school' AND m.parent_code <> '' AND m.parent_id = 0;

-- 管理员取得全部新增菜单与按钮；manager 仅取得新增 DIR 只读入口
INSERT IGNORE INTO sys_role_menu (customer_id, role_id, menu_id)
SELECT 0, r.id, m.id FROM sys_role r
JOIN sys_menu m ON m.sub_code = 'school' AND m.status = 1
WHERE r.role_code = 'admin';

-- 英文菜单词条
INSERT IGNORE INTO sys_i18n_en_us_menu (ref_id, field, value)
SELECT m.id, 'title', CASE m.menu_code
  WHEN 'school-academic' THEN 'Academics'
  WHEN 'school-exam' THEN 'Exams'
  WHEN 'school-homework' THEN 'Homework'
  WHEN 'school-course-select' THEN 'Course Selection'
  WHEN 'school-score' THEN 'Scores'
  WHEN 'school-enrollment' THEN 'Enrollment'
  WHEN 'school-development' THEN 'Student Development'
  WHEN 'school-award' THEN 'Awards & Discipline'
  WHEN 'school-aid' THEN 'Financial Aid'
  WHEN 'school-assessment' THEN 'Comprehensive Assessment'
  WHEN 'school-alert' THEN 'Academic Alerts'
  WHEN 'school-growth' THEN 'Growth Portfolio'
  WHEN 'school-mentor' THEN 'Mentorship'
  WHEN 'school-mentor-group' THEN 'Mentor Assignment'
  WHEN 'school-mentor-record' THEN 'Mentor Records'
  WHEN 'school-home-contact' THEN 'Home-School Contact'
  WHEN 'school-office' THEN 'Administration'
  WHEN 'school-document' THEN 'Documents'
  WHEN 'school-meeting' THEN 'Meetings'
  WHEN 'school-approval' THEN 'Approvals'
  WHEN 'school-calendar' THEN 'School Calendar'
  WHEN 'school-service' THEN 'Campus Services'
  WHEN 'school-dorm' THEN 'Dormitories'
  WHEN 'school-dorm-assign' THEN 'Room Assignment'
  WHEN 'school-repair' THEN 'Repairs'
  WHEN 'school-card' THEN 'Campus Card'
  WHEN 'school-book' THEN 'Library'
  WHEN 'school-borrow' THEN 'Borrowing'
  WHEN 'school-asset' THEN 'Assets'
  WHEN 'school-research' THEN 'Research & Teaching'
  WHEN 'school-research-project' THEN 'Research Projects'
  WHEN 'school-research-output' THEN 'Research Outputs'
  WHEN 'school-teaching-research' THEN 'Teaching Research'
  WHEN 'school-security' THEN 'Safety & Messages'
  WHEN 'school-visitor' THEN 'Visitors'
  WHEN 'school-access' THEN 'Access Logs'
  WHEN 'school-message' THEN 'Messages'
  WHEN 'school-analytics' THEN 'Analytics'
  WHEN 'school-my-courses' THEN 'My Courses'
  ELSE m.title END
FROM sys_menu m WHERE m.sub_code = 'school' AND m.menu_code IN (
  'school-academic','school-exam','school-homework','school-course-select','school-score','school-enrollment',
  'school-development','school-award','school-aid','school-assessment','school-alert','school-growth',
  'school-mentor','school-mentor-group','school-mentor-record','school-home-contact',
  'school-office','school-document','school-meeting','school-approval','school-calendar',
  'school-service','school-dorm','school-dorm-assign','school-repair','school-card','school-book','school-borrow','school-asset',
  'school-research','school-research-project','school-research-output','school-teaching-research',
  'school-security','school-visitor','school-access','school-message','school-analytics','school-my-courses'
);

-- 缓存失效
UPDATE sys_config SET config_value = CAST(config_value AS UNSIGNED) + 1
WHERE config_key IN ('permission_version', 'config_version');
