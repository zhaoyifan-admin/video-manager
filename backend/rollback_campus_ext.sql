-- ============================================================
-- 智慧校园扩展（P6–P12）回滚
-- 顺序：菜单/按钮 → 组件注册 → 功能开关 → 业务表。
-- 注意：不删除 school_course 基础字段（schema_school.sql 所有）；
--      新增的 course_type/capacity 列保留（无数据风险，重建幂等）。
-- ============================================================

-- 1. 菜单与按钮（先子后父，靠外键无关但保持顺序清晰）
DELETE FROM sys_menu WHERE sub_code = 'school' AND menu_code IN (
  'school-exam-btn-create','school-exam-btn-update','school-exam-btn-delete',
  'school-score-btn-create','school-score-btn-update','school-score-btn-approve',
  'school-course-btn-create','school-course-btn-select',
  'school-enroll-btn-create',
  'school-mentor-btn-assign','school-mentor-btn-delete',
  'school-office-btn-submit','school-office-btn-approve','school-office-btn-reject',
  'school-logistics-btn-create','school-logistics-btn-update','school-logistics-btn-delete',
  'school-exam','school-homework','school-course-select','school-score','school-enrollment',
  'school-award','school-aid','school-assessment','school-alert','school-growth',
  'school-mentor-group','school-mentor-record','school-home-contact',
  'school-document','school-meeting','school-approval','school-calendar',
  'school-dorm','school-dorm-assign','school-repair','school-card','school-book','school-borrow','school-asset',
  'school-research-project','school-research-output','school-teaching-research',
  'school-visitor','school-access','school-message','school-analytics','school-my-courses',
  'school-academic','school-development','school-mentor','school-office','school-service','school-research','school-security'
);

-- 2. 角色-菜单关联（菜单删除后清理孤儿关联）
DELETE rm FROM sys_role_menu rm
LEFT JOIN sys_menu m ON m.id = rm.menu_id
WHERE m.id IS NULL;

-- 3. 组件注册
DELETE FROM sys_menu_component WHERE sub_code = 'school' AND component_key IN (
  'SchoolCatalogCrud','SchoolCourseSelect','SchoolScoreManage','SchoolApprovalFlow',
  'SchoolMentorGroup','SchoolAnalytics','SchoolMyCourses'
);

-- 4. 英文词条
DELETE i FROM sys_i18n_en_us_menu i
JOIN sys_menu m ON m.id = i.ref_id
WHERE m.sub_code = 'school' AND m.menu_code IN (
  'school-academic','school-exam','school-homework','school-course-select','school-score','school-enrollment',
  'school-development','school-award','school-aid','school-assessment','school-alert','school-growth',
  'school-mentor','school-mentor-group','school-mentor-record','school-home-contact',
  'school-office','school-document','school-meeting','school-approval','school-calendar',
  'school-service','school-dorm','school-dorm-assign','school-repair','school-card','school-book','school-borrow','school-asset',
  'school-research','school-research-project','school-research-output','school-teaching-research',
  'school-security','school-visitor','school-access','school-message','school-analytics','school-my-courses'
);

-- 5. 功能开关
DELETE FROM school_feature WHERE feature_key IN (
  'academic.credit','academic.course_select','academic.subject_select','eval.comprehensive',
  'mentor.thesis','mentor.head_teacher','parent.portal','analytics.employment','analytics.exam'
);

-- 6. 业务表
DROP TABLE IF EXISTS school_exam;
DROP TABLE IF EXISTS school_homework;
DROP TABLE IF EXISTS school_enrollment;
DROP TABLE IF EXISTS school_course_selection;
DROP TABLE IF EXISTS school_score;
DROP TABLE IF EXISTS school_award;
DROP TABLE IF EXISTS school_financial_aid;
DROP TABLE IF EXISTS school_assessment;
DROP TABLE IF EXISTS school_alert;
DROP TABLE IF EXISTS school_growth_record;
DROP TABLE IF EXISTS school_mentor_group;
DROP TABLE IF EXISTS school_mentor_record;
DROP TABLE IF EXISTS school_home_contact;
DROP TABLE IF EXISTS school_document;
DROP TABLE IF EXISTS school_meeting;
DROP TABLE IF EXISTS school_approval;
DROP TABLE IF EXISTS school_calendar;
DROP TABLE IF EXISTS school_dorm;
DROP TABLE IF EXISTS school_dorm_assign;
DROP TABLE IF EXISTS school_repair;
DROP TABLE IF EXISTS school_card;
DROP TABLE IF EXISTS school_book;
DROP TABLE IF EXISTS school_borrow;
DROP TABLE IF EXISTS school_asset;
DROP TABLE IF EXISTS school_research_project;
DROP TABLE IF EXISTS school_research_output;
DROP TABLE IF EXISTS school_teaching_research;
DROP TABLE IF EXISTS school_visitor;
DROP TABLE IF EXISTS school_access_log;
DROP TABLE IF EXISTS school_message;

-- 7. 缓存失效
UPDATE sys_config SET config_value = CAST(config_value AS UNSIGNED) + 1
WHERE config_key IN ('permission_version', 'config_version');
