-- 校务平台（school 子系统）全量幂等迁移
-- 执行：mysql -u<user> -p<db> < backend/schema_school.sql
-- 覆盖：业务表（P1-P5）+ 子系统注册 + 菜单/组件权限 seed + 订阅 + 缓存版本递增。
-- 注意：执行后需重启 5000 端口 Flask（后端不热重载）。

-- ==================== 1. 租户与学校档案 ====================
CREATE TABLE IF NOT EXISTS school_profile (
  id              INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  customer_id     INT UNSIGNED NOT NULL COMMENT '指向 sys_customer.id',
  school_code     VARCHAR(64) NOT NULL COMMENT '学校编码，稳定键',
  school_name     VARCHAR(128) NOT NULL COMMENT '学校全称',
  school_type     VARCHAR(32) NOT NULL DEFAULT 'middle' COMMENT 'university 大学 / middle 中学 / primary 小学 / vocational 职校',
  education_system TINYINT UNSIGNED NOT NULL DEFAULT 3 COMMENT '学制年数：大学4/5，中学3',
  term_type       VARCHAR(20) NOT NULL DEFAULT 'semester' COMMENT 'semester 两学期 / trimester 三学期',
  week_start      TINYINT NOT NULL DEFAULT 1 COMMENT '周起始日：1 周一 / 7 周日',
  principal_user_id INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '校长 user_id',
  status          TINYINT(1) NOT NULL DEFAULT 1,
  remark          VARCHAR(255) NOT NULL DEFAULT '',
  created_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  UNIQUE KEY uk_school_customer (customer_id),
  UNIQUE KEY uk_school_code (school_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='学校档案：租户属性与类型配置';

CREATE TABLE IF NOT EXISTS school_feature (
  id            INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  customer_id   INT UNSIGNED NOT NULL,
  feature_key   VARCHAR(64) NOT NULL COMMENT '如 org.college / schedule.by_person',
  enabled_flag  TINYINT(1) NOT NULL DEFAULT 1,
  config_json   JSON NULL COMMENT '功能专属配置，如课表节次定义',
  UNIQUE KEY uk_school_feature (customer_id, feature_key)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='学校功能开关：类型差异的配置来源';

-- ==================== 2. 组织架构与学期 ====================
CREATE TABLE IF NOT EXISTS school_org (
  id            INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  customer_id   INT UNSIGNED NOT NULL COMMENT '租户隔离',
  org_type      VARCHAR(32) NOT NULL COMMENT 'college 学院 / major 专业 / grade 年级 / class 班级 / dept 行政部门',
  parent_id     INT UNSIGNED NOT NULL DEFAULT 0,
  ancestor_path VARCHAR(500) NOT NULL DEFAULT '' COMMENT '/1/5/23/ 路径，与 sys_dept 同款',
  org_name      VARCHAR(128) NOT NULL,
  org_code      VARCHAR(64) NOT NULL DEFAULT '',
  dept_id       INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '对应 sys_dept.id，用于复用部门树可见性',
  sort_no       INT NOT NULL DEFAULT 0,
  status        TINYINT(1) NOT NULL DEFAULT 1,
  created_at    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  KEY idx_customer_type (customer_id, org_type, status),
  KEY idx_parent (parent_id),
  UNIQUE KEY uk_customer_code (customer_id, org_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='学校组织架构：统一自关联树';

CREATE TABLE IF NOT EXISTS school_term (
  id            INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  customer_id   INT UNSIGNED NOT NULL,
  term_name     VARCHAR(64) NOT NULL COMMENT '如 2026-2027 学年第一学期',
  start_date    DATE NOT NULL,
  end_date      DATE NOT NULL,
  status        TINYINT(1) NOT NULL DEFAULT 1 COMMENT '1 当前启用',
  UNIQUE KEY uk_customer_term (customer_id, term_name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='学期';

CREATE TABLE IF NOT EXISTS school_org_member (
  id            INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  customer_id   INT UNSIGNED NOT NULL,
  org_id        INT UNSIGNED NOT NULL,
  user_id       INT UNSIGNED NOT NULL,
  member_type   VARCHAR(32) NOT NULL COMMENT 'STUDENT/TEACHER/ADMIN',
  status        TINYINT(1) NOT NULL DEFAULT 1,
  UNIQUE KEY uk_org_user (org_id, user_id, member_type),
  KEY idx_user (user_id, status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='组织成员：一人可属多个组织';

CREATE TABLE IF NOT EXISTS school_parent_student (
  id            INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  customer_id   INT UNSIGNED NOT NULL,
  parent_user_id INT UNSIGNED NOT NULL,
  student_user_id INT UNSIGNED NOT NULL,
  relation      VARCHAR(32) NOT NULL DEFAULT 'parent' COMMENT 'father/mother/guardian',
  status        TINYINT(1) NOT NULL DEFAULT 1,
  UNIQUE KEY uk_parent_student (parent_user_id, student_user_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='家长-学生关联';

-- ==================== 3. 校园通知 ====================
CREATE TABLE IF NOT EXISTS school_notice (
  id            INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  customer_id   INT UNSIGNED NOT NULL,
  title         VARCHAR(200) NOT NULL,
  content_md    MEDIUMTEXT NOT NULL COMMENT 'Markdown 正文',
  category      VARCHAR(64) NOT NULL DEFAULT 'general' COMMENT '通知分类，走字典',
  publisher_id  INT UNSIGNED NOT NULL,
  publish_at    DATETIME NULL COMMENT 'NULL=草稿；定时发布由读取时惰性生效',
  expire_at     DATETIME NULL COMMENT '过期时间',
  top_flag      TINYINT(1) NOT NULL DEFAULT 0,
  status        VARCHAR(20) NOT NULL DEFAULT 'DRAFT' COMMENT 'DRAFT/PUBLISHED/WITHDRAWN',
  withdraw_at   DATETIME NULL,
  created_at    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  KEY idx_customer_status (customer_id, status, publish_at),
  KEY idx_publisher (publisher_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='校园通知主体';

CREATE TABLE IF NOT EXISTS school_notice_audience (
  id            INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  notice_id     INT UNSIGNED NOT NULL,
  target_type   VARCHAR(32) NOT NULL COMMENT 'ALL/ORG/ROLE/USER',
  target_id     INT UNSIGNED NOT NULL DEFAULT 0 COMMENT 'ORG=school_org.id；ROLE=sys_role.id；USER=users.id',
  exclude_flag  TINYINT(1) NOT NULL DEFAULT 0 COMMENT '1=排除该受众，用于全院除某班',
  KEY idx_notice (notice_id),
  KEY idx_target (target_type, target_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='通知受众：一条通知多行，ANY 命中即可见';

CREATE TABLE IF NOT EXISTS school_notice_read (
  id            INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  notice_id     INT UNSIGNED NOT NULL,
  user_id       INT UNSIGNED NOT NULL,
  read_at       DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE KEY uk_notice_user (notice_id, user_id),
  KEY idx_user (user_id, read_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='通知已读回执';

-- ==================== 4. 章程通告 ====================
CREATE TABLE IF NOT EXISTS school_regulation (
  id            INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  customer_id   INT UNSIGNED NOT NULL,
  title         VARCHAR(200) NOT NULL,
  category      VARCHAR(64) NOT NULL COMMENT '学校章程/教学制度/学生手册',
  org_id        INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '0=全校；非0=适用组织',
  current_version INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '当前生效版本 id',
  status        TINYINT(1) NOT NULL DEFAULT 1 COMMENT '1 启用 / 0 废止整份章程',
  created_at    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  KEY idx_customer_category (customer_id, category, status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='章程主体：元信息 + 当前版本指针';

CREATE TABLE IF NOT EXISTS school_regulation_version (
  id              INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  regulation_id   INT UNSIGNED NOT NULL,
  version_no      VARCHAR(32) NOT NULL COMMENT '如 V1.0 / 2026修订版',
  content_md      MEDIUMTEXT NOT NULL,
  attachment_json JSON NULL COMMENT '附件文件列表',
  effective_from  DATE NOT NULL COMMENT '生效日期',
  effective_to    DATE NULL COMMENT '废止日期；NULL=长期有效',
  change_note     VARCHAR(500) NOT NULL DEFAULT '' COMMENT '本次修订说明',
  status          VARCHAR(20) NOT NULL DEFAULT 'DRAFT' COMMENT 'DRAFT/ACTIVE/ARCHIVED',
  created_by      INT UNSIGNED NOT NULL,
  created_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  KEY idx_regulation (regulation_id, effective_from),
  KEY idx_status (status, effective_from, effective_to)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='章程版本：历史不可改，只增';

-- ==================== 5. 课程表 ====================
CREATE TABLE IF NOT EXISTS school_period (
  id            INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  customer_id   INT UNSIGNED NOT NULL,
  term_id       INT UNSIGNED NOT NULL,
  period_name   VARCHAR(32) NOT NULL COMMENT '第1节 / 早读 / 晚自习',
  start_time    TIME NOT NULL,
  end_time      TIME NOT NULL,
  sort_no       INT NOT NULL DEFAULT 0,
  UNIQUE KEY uk_term_period (term_id, period_name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='节次时间定义';

CREATE TABLE IF NOT EXISTS school_course (
  id            INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  customer_id   INT UNSIGNED NOT NULL,
  course_code   VARCHAR(64) NOT NULL,
  course_name   VARCHAR(128) NOT NULL,
  credit        DECIMAL(4,1) NOT NULL DEFAULT 0 COMMENT '学分，大学用',
  status        TINYINT(1) NOT NULL DEFAULT 1,
  UNIQUE KEY uk_customer_course (customer_id, course_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='课程字典';

CREATE TABLE IF NOT EXISTS school_schedule (
  id            INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  customer_id   INT UNSIGNED NOT NULL,
  term_id       INT UNSIGNED NOT NULL,
  course_id     INT UNSIGNED NOT NULL,
  teacher_id    INT UNSIGNED NOT NULL,
  class_org_id  INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '班级课表粒度：school_org.id',
  room          VARCHAR(64) NOT NULL DEFAULT '' COMMENT '教室',
  weekday       TINYINT NOT NULL COMMENT '1-7',
  period_id     INT UNSIGNED NOT NULL,
  week_mask     VARCHAR(32) NOT NULL DEFAULT 'ALL' COMMENT 'ALL / ODD / EVEN / 1-16 或逗号周列表',
  start_week    INT NOT NULL DEFAULT 1,
  end_week      INT NOT NULL DEFAULT 20,
  status        TINYINT(1) NOT NULL DEFAULT 1,
  created_at    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  KEY idx_term_class (customer_id, term_id, class_org_id, weekday, period_id),
  KEY idx_teacher (teacher_id, term_id, weekday, period_id),
  KEY idx_room (customer_id, term_id, room, weekday, period_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='课程安排：班级粒度排课';

CREATE TABLE IF NOT EXISTS school_schedule_person (
  id            INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  schedule_id   INT UNSIGNED NOT NULL,
  user_id       INT UNSIGNED NOT NULL COMMENT '走班选课的个人课表粒度',
  KEY idx_schedule (schedule_id),
  UNIQUE KEY uk_schedule_user (schedule_id, user_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='个人课表关联：大学走班制启用';

CREATE TABLE IF NOT EXISTS school_schedule_change (
  id            INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  schedule_id   INT UNSIGNED NOT NULL,
  change_type   VARCHAR(32) NOT NULL COMMENT 'SWAP/CANCEL/ADD/UPDATE/DELETE',
  before_json   JSON NULL COMMENT '变更前快照',
  after_json    JSON NULL COMMENT '变更后快照',
  reason        VARCHAR(255) NOT NULL DEFAULT '',
  operator_id   INT UNSIGNED NOT NULL,
  created_at    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  KEY idx_schedule (schedule_id, created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='调课记录：只增不改';

-- ==================== 6. 子系统注册 ====================
INSERT INTO sys_subsystem
  (sub_code, sub_name, short_name, description, sub_path, icon_key, accent, accent2, group_name, badge, sort_no, enabled_flag, captcha_type)
SELECT 'school', '校务平台', '校', '校园通知、章程通告与课程表', '/school/',
       'book-open', '#0ea5e9', '#818cf8', '接入系统', '', 40, 1, 'clickWord'
WHERE NOT EXISTS (SELECT 1 FROM sys_subsystem WHERE sub_code = 'school');

-- 客户订阅：存量客户默认开通校务平台；后续可在中控订阅管理页按客户停用。
INSERT IGNORE INTO sys_customer_subsystem (customer_id, sub_code, enabled_flag, remark)
SELECT id, 'school', 1, '校务平台初始化订阅' FROM sys_customer;

-- ==================== 7. 组件标识注册表（componentPath 驱动，新增页面无需改路由） ====================
INSERT IGNORE INTO sys_menu_component (sub_code, component_key, component_path, label, sort_no) VALUES
  ('school', 'SchoolDashboard',    'DashboardPage.vue',                    '校务首页',       10),
  ('school', 'SchoolProfile',      'ProfilePage.vue',                      '学校档案',       20),
  ('school', 'SchoolOrganization', 'OrganizationPage.vue',                 '组织架构',       30),
  ('school', 'SchoolNoticeManage', 'NoticeManagePage.vue',                 '通知管理',       40),
  ('school', 'SchoolNoticeForm',   'NoticeFormPage.vue',                   '通知发布',       50),
  ('school', 'SchoolRegulation',   'RegulationManagePage.vue',             '章程管理',       60),
  ('school', 'SchoolSchedule',     'ScheduleManagePage.vue',               '排课管理',       70),
  ('school', 'SchoolNoticeView',   'view/NoticeViewPage.vue',              '通知查看',       80),
  ('school', 'SchoolRegulationView','view/RegulationViewPage.vue',         '章程查看',       90),
  ('school', 'SchoolScheduleView', 'view/ScheduleViewPage.vue',            '课表查看',      100),
  ('school', 'SchoolPlaceholder',  'SystemPlaceholder.vue',                '占位页',        110);

-- ==================== 8. 菜单与按钮权限 ====================
INSERT IGNORE INTO sys_menu
  (menu_code, parent_code, menu_type, title, route_path, component_key, icon_key, permission_code,
   sub_code, sort_no, visible_flag, cache_flag)
VALUES
  ('school-root', '', 'DIR', '校务平台', '/school/', '', 'book-open', '', 'school', 700, 0, 0),
  ('school-dashboard', 'school-root', 'MENU', '校务首页', '/school/dashboard', 'SchoolDashboard', 'house', '', 'school', 701, 0, 0),
  ('school-profile', 'school-root', 'MENU', '学校档案', '/school/profile', 'SchoolProfile', 'gear', 'school:profile:list', 'school', 702, 0, 0),
  ('school-org', 'school-root', 'MENU', '组织架构', '/school/organizations', 'SchoolOrganization', 'sitemap', 'school:org:list', 'school', 703, 0, 0),
  ('school-notice', 'school-root', 'MENU', '校园通知', '/school/notices', 'SchoolNoticeManage', 'bell', 'school:notice:list', 'school', 704, 0, 0),
  ('school-regulation', 'school-root', 'MENU', '章程通告', '/school/regulations', 'SchoolRegulation', 'file-lines', 'school:regulation:list', 'school', 705, 0, 0),
  ('school-schedule', 'school-root', 'MENU', '课程表', '/school/schedules', 'SchoolSchedule', 'calendar', 'school:schedule:list', 'school', 706, 0, 0),
  ('school-view-notice', 'school-root', 'MENU', '我的通知', '/school/view/notices', 'SchoolNoticeView', 'bell', '', 'school', 707, 0, 0),
  ('school-view-regulation', 'school-root', 'MENU', '规章制度', '/school/view/regulations', 'SchoolRegulationView', 'book', '', 'school', 708, 0, 0),
  ('school-view-schedule', 'school-root', 'MENU', '我的课表', '/school/view/schedule', 'SchoolScheduleView', 'calendar-check', '', 'school', 709, 0, 0);

INSERT IGNORE INTO sys_menu
  (menu_code, parent_code, menu_type, title, permission_code, sub_code, sort_no, visible_flag)
VALUES
  ('school-profile-btn-update', 'school-profile', 'BUTTON', '修改学校档案', 'school:profile:update', 'school', 1, 0),
  ('school-org-btn-create', 'school-org', 'BUTTON', '新增组织', 'school:org:create', 'school', 1, 0),
  ('school-org-btn-update', 'school-org', 'BUTTON', '修改组织', 'school:org:update', 'school', 2, 0),
  ('school-org-btn-delete', 'school-org', 'BUTTON', '删除组织', 'school:org:delete', 'school', 3, 0),
  ('school-org-btn-member', 'school-org', 'BUTTON', '维护成员', 'school:org:member', 'school', 4, 0),
  ('school-term-btn-manage', 'school-org', 'BUTTON', '学期管理', 'school:term:manage', 'school', 5, 0),
  ('school-notice-btn-create', 'school-notice', 'BUTTON', '发布通知', 'school:notice:create', 'school', 1, 0),
  ('school-notice-btn-update', 'school-notice', 'BUTTON', '编辑通知', 'school:notice:update', 'school', 2, 0),
  ('school-notice-btn-withdraw', 'school-notice', 'BUTTON', '撤回通知', 'school:notice:withdraw', 'school', 3, 0),
  ('school-regulation-btn-create', 'school-regulation', 'BUTTON', '新建章程', 'school:regulation:create', 'school', 1, 0),
  ('school-regulation-btn-version', 'school-regulation', 'BUTTON', '新增版本', 'school:regulation:version', 'school', 2, 0),
  ('school-schedule-btn-create', 'school-schedule', 'BUTTON', '新增排课', 'school:schedule:create', 'school', 1, 0),
  ('school-schedule-btn-update', 'school-schedule', 'BUTTON', '修改排课', 'school:schedule:update', 'school', 2, 0),
  ('school-schedule-btn-delete', 'school-schedule', 'BUTTON', '删除排课', 'school:schedule:delete', 'school', 3, 0),
  ('school-schedule-btn-swap', 'school-schedule', 'BUTTON', '调换课程', 'school:schedule:swap', 'school', 4, 0),
  ('school-schedule-btn-manage', 'school-schedule', 'BUTTON', '节次与课程', 'school:schedule:manage', 'school', 5, 0);

UPDATE sys_menu m
JOIN sys_menu p ON p.menu_code = m.parent_code
SET m.parent_id = p.id
WHERE m.sub_code = 'school' AND m.parent_code <> '' AND m.parent_id = 0;

-- 管理员取得校务全部菜单与按钮；manager 取得只读入口。按平台方 customer_id=0 维度授权。
INSERT IGNORE INTO sys_role_menu (customer_id, role_id, menu_id)
SELECT 0, r.id, m.id FROM sys_role r
JOIN sys_menu m ON m.sub_code = 'school' AND m.status = 1
WHERE r.role_code = 'admin';

INSERT IGNORE INTO sys_role_menu (customer_id, role_id, menu_id)
SELECT 0, r.id, m.id FROM sys_role r
JOIN sys_menu m ON m.sub_code = 'school' AND m.status = 1 AND m.menu_type = 'DIR'
WHERE r.role_code = 'manager';

-- ==================== 9. 英文菜单词条（缺失自动显示中文源文案） ====================
CREATE TABLE IF NOT EXISTS sys_i18n_en_us_menu (
  id      INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  ref_id  INT UNSIGNED NOT NULL,
  field   VARCHAR(32) NOT NULL,
  value   VARCHAR(255) NOT NULL DEFAULT '',
  UNIQUE KEY uk_i18n_ref_field (ref_id, field),
  KEY idx_i18n_ref (ref_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='菜单名称译文表（en-US）';

INSERT IGNORE INTO sys_i18n_en_us_menu (ref_id, field, value)
SELECT m.id, 'title', CASE m.menu_code
  WHEN 'school-root' THEN 'School Platform'
  WHEN 'school-dashboard' THEN 'Dashboard'
  WHEN 'school-profile' THEN 'School Profile'
  WHEN 'school-org' THEN 'Organization'
  WHEN 'school-notice' THEN 'Campus Notices'
  WHEN 'school-regulation' THEN 'Regulations'
  WHEN 'school-schedule' THEN 'Schedule'
  WHEN 'school-view-notice' THEN 'My Notices'
  WHEN 'school-view-regulation' THEN 'Policies'
  WHEN 'school-view-schedule' THEN 'My Schedule'
  ELSE m.title END
FROM sys_menu m WHERE m.sub_code = 'school' AND m.menu_type IN ('DIR', 'MENU');

-- 默认主页：仅当校务系统尚无主页时设置（重复执行不覆盖用户配置）。
UPDATE sys_menu SET is_home = 1
 WHERE menu_code = 'school-dashboard' AND sub_code = 'school'
   AND NOT EXISTS (SELECT 1 FROM (SELECT 1 FROM sys_menu WHERE sub_code = 'school' AND is_home = 1) x);

-- ==================== 10. 缓存失效 ====================
UPDATE sys_config SET config_value = CAST(config_value AS UNSIGNED) + 1
WHERE config_key IN ('permission_version', 'config_version');
