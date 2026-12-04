-- ============================================================
-- 智慧校园 P0–P12 测试种子数据（可重复执行）
-- 运行：cd video-manager && .venv/bin/python backend/school/load_test_data.py
-- 回滚：.venv/bin/python backend/school/load_test_data.py rollback
-- 租户：customer_id = 1（平台运营方校务档案），组织/用户/业务数据均带该租户。
-- 约定：所有测试数据使用 900000–909999 固定 ID 段，重复执行先按 ID 段删除。
-- 测试账号统一密码：Test@123456（均为 admin 角色，方便直接切换身份验证各页面）。
-- ============================================================

START TRANSACTION;

-- ---------- 幂等清理：只清测试数据 ID 段 ----------
DELETE FROM sys_user_role WHERE user_id BETWEEN 900001 AND 900006;
DELETE FROM users WHERE id BETWEEN 900001 AND 900006;

DELETE FROM school_access_log WHERE id BETWEEN 900000 AND 909999;
DELETE FROM school_message WHERE id BETWEEN 900000 AND 909999;
DELETE FROM school_visitor WHERE id BETWEEN 900000 AND 909999;
DELETE FROM school_teaching_research WHERE id BETWEEN 900000 AND 909999;
DELETE FROM school_research_output WHERE id BETWEEN 900000 AND 909999;
DELETE FROM school_research_project WHERE id BETWEEN 900000 AND 909999;
DELETE FROM school_asset WHERE id BETWEEN 900000 AND 909999;
DELETE FROM school_borrow WHERE id BETWEEN 900000 AND 909999;
DELETE FROM school_book WHERE id BETWEEN 900000 AND 909999;
DELETE FROM school_card WHERE id BETWEEN 900000 AND 909999;
DELETE FROM school_repair WHERE id BETWEEN 900000 AND 909999;
DELETE FROM school_dorm_assign WHERE id BETWEEN 900000 AND 909999;
DELETE FROM school_dorm WHERE id BETWEEN 900000 AND 909999;
DELETE FROM school_calendar WHERE id BETWEEN 900000 AND 909999;
DELETE FROM school_approval WHERE id BETWEEN 900000 AND 909999;
DELETE FROM school_meeting WHERE id BETWEEN 900000 AND 909999;
DELETE FROM school_document WHERE id BETWEEN 900000 AND 909999;
DELETE FROM school_home_contact WHERE id BETWEEN 900000 AND 909999;
DELETE FROM school_mentor_record WHERE id BETWEEN 900000 AND 909999;
DELETE FROM school_mentor_group WHERE id BETWEEN 900000 AND 909999;
DELETE FROM school_growth_record WHERE id BETWEEN 900000 AND 909999;
DELETE FROM school_alert WHERE id BETWEEN 900000 AND 909999;
DELETE FROM school_assessment WHERE id BETWEEN 900000 AND 909999;
DELETE FROM school_financial_aid WHERE id BETWEEN 900000 AND 909999;
DELETE FROM school_award WHERE id BETWEEN 900000 AND 909999;
DELETE FROM school_score WHERE id BETWEEN 900000 AND 909999;
DELETE FROM school_course_selection WHERE id BETWEEN 900000 AND 909999;
DELETE FROM school_enrollment WHERE id BETWEEN 900000 AND 909999;
DELETE FROM school_homework WHERE id BETWEEN 900000 AND 909999;
DELETE FROM school_exam WHERE id BETWEEN 900000 AND 909999;
DELETE FROM school_schedule WHERE id BETWEEN 900000 AND 909999;
DELETE FROM school_regulation_version WHERE id BETWEEN 900000 AND 909999;
DELETE FROM school_regulation WHERE id BETWEEN 900000 AND 909999;
DELETE FROM school_notice_read WHERE id BETWEEN 900000 AND 909999;
DELETE FROM school_notice_audience WHERE id BETWEEN 900000 AND 909999;
DELETE FROM school_notice WHERE id BETWEEN 900000 AND 909999;
DELETE FROM school_parent_student WHERE id BETWEEN 900000 AND 909999;
DELETE FROM school_org_member WHERE id BETWEEN 900000 AND 909999;
DELETE FROM school_period WHERE id BETWEEN 900000 AND 909999;
DELETE FROM school_course WHERE id BETWEEN 900000 AND 909999;
DELETE FROM school_term WHERE id BETWEEN 900000 AND 909999;
DELETE FROM school_org WHERE id BETWEEN 900000 AND 909999;

-- ---------- 测试账号（6 个，密码 Test@123456） ----------
-- 900001 校长 / 900002 教师 / 900003 导师 / 900004 学生A / 900005 学生B / 900006 家长
INSERT INTO users (id, customer_id, username, password_hash, created_at, role, avatar) VALUES
(900001, 1, 'test_principal', 'scrypt:32768:8:1$nxQu1VLtUMeE8L4e$58f3f0ec29076807d42cbbcc08f8130908b99e68505a72a6e8174e8086f0f43ab2751a622a5451dea87969c8529e746ad51a804482f8982da6bf28220309d920', NOW(), 'admin', ''),
(900002, 1, 'test_teacher', 'scrypt:32768:8:1$nxQu1VLtUMeE8L4e$58f3f0ec29076807d42cbbcc08f8130908b99e68505a72a6e8174e8086f0f43ab2751a622a5451dea87969c8529e746ad51a804482f8982da6bf28220309d920', NOW(), 'admin', ''),
(900003, 1, 'test_mentor', 'scrypt:32768:8:1$nxQu1VLtUMeE8L4e$58f3f0ec29076807d42cbbcc08f8130908b99e68505a72a6e8174e8086f0f43ab2751a622a5451dea87969c8529e746ad51a804482f8982da6bf28220309d920', NOW(), 'admin', ''),
(900004, 1, 'test_student_a', 'scrypt:32768:8:1$nxQu1VLtUMeE8L4e$58f3f0ec29076807d42cbbcc08f8130908b99e68505a72a6e8174e8086f0f43ab2751a622a5451dea87969c8529e746ad51a804482f8982da6bf28220309d920', NOW(), 'admin', ''),
(900005, 1, 'test_student_b', 'scrypt:32768:8:1$nxQu1VLtUMeE8L4e$58f3f0ec29076807d42cbbcc08f8130908b99e68505a72a6e8174e8086f0f43ab2751a622a5451dea87969c8529e746ad51a804482f8982da6bf28220309d920', NOW(), 'admin', ''),
(900006, 1, 'test_parent', 'scrypt:32768:8:1$nxQu1VLtUMeE8L4e$58f3f0ec29076807d42cbbcc08f8130908b99e68505a72a6e8174e8086f0f43ab2751a622a5451dea87969c8529e746ad51a804482f8982da6bf28220309d920', NOW(), 'admin', '');

INSERT INTO sys_user_role (user_id, role_id) VALUES
(900001, 1), (900002, 1), (900003, 1),
(900004, 1), (900005, 1), (900006, 1);

UPDATE school_profile SET principal_user_id = 900001 WHERE customer_id = 1;

-- ---------- P0–P5 基础数据 ----------
INSERT INTO school_org (id, customer_id, org_type, parent_id, ancestor_path, org_name, org_code, dept_id, sort_no, status, created_at) VALUES
(900101, 1, 'college',      0, '',                     '测试信息学院',   'TEST-COLLEGE', 0, 10, 1, NOW()),
(900102, 1, 'major',   900101, '/900101/',            '软件工程专业',   'TEST-MAJOR',   0, 20, 1, NOW()),
(900103, 1, 'grade',   900102, '/900101/900102/',     '2026级',         'TEST-GRADE',   0, 30, 1, NOW()),
(900104, 1, 'class',   900103, '/900101/900102/900103/', '测试软件1班',  'TEST-CLASS1',  0, 40, 1, NOW()),
(900105, 1, 'class',   900103, '/900101/900102/900103/', '测试软件2班',  'TEST-CLASS2',  0, 50, 1, NOW());

INSERT INTO school_term (id, customer_id, term_name, start_date, end_date, status) VALUES
(900201, 1, 'TEST-2026-2027学年第一学期', '2026-09-01', '2027-01-20', 1);

INSERT INTO school_period (id, customer_id, term_id, period_name, start_time, end_time, sort_no) VALUES
(900301, 1, 900201, '第1节', '08:00', '08:45', 1),
(900302, 1, 900201, '第2节', '08:55', '09:40', 2),
(900303, 1, 900201, '第3节', '10:00', '10:45', 3),
(900304, 1, 900201, '第4节', '11:00', '11:45', 4);

-- capacity：-1 不限，>=0 剩余名额。900403 满额用于验证「名额已满」分支。
INSERT INTO school_course (id, customer_id, course_code, course_name, credit, status, course_type, capacity) VALUES
(900401, 1, 'TEST-CS101', '数据结构',   4.0, 1, 'REQUIRED', -1),
(900402, 1, 'TEST-CS102', '数据库原理', 3.0, 1, 'ELECTIVE',  2),
(900403, 1, 'TEST-CS103', '人工智能导论', 3.0, 1, 'ELECTIVE', 0),
(900404, 1, 'TEST-SUBJ1', '物理',       3.0, 1, 'SUBJECT',  -1),
(900405, 1, 'TEST-SUBJ2', '历史',       3.0, 1, 'SUBJECT',   3),
(900406, 1, 'TEST-GEN1',  '学术写作',   2.0, 1, 'ELECTIVE',  1);

INSERT INTO school_org_member (id, customer_id, org_id, user_id, member_type, status) VALUES
(900501, 1, 900101, 900002, 'TEACHER', 1),
(900502, 1, 900104, 900003, 'TEACHER', 1),
(900503, 1, 900104, 900004, 'STUDENT', 1),
(900504, 1, 900104, 900005, 'STUDENT', 1),
(900505, 1, 900105, 900002, 'TEACHER', 1);

INSERT INTO school_parent_student (id, customer_id, parent_user_id, student_user_id, relation, status) VALUES
(900601, 1, 900006, 900004, 'father', 1);

INSERT INTO school_notice (id, customer_id, title, content_md, category, publisher_id, publish_at, expire_at, top_flag, status, withdraw_at, created_at, updated_at) VALUES
(900701, 1, 'TEST 2026级新生报到通知', '# 报到\n请于9月1日到测试信息学院报到', '通知', 900001, '2026-08-25 09:00:00', '2026-09-10 00:00:00', 1, 'PUBLISHED', NULL, NOW(), NOW()),
(900702, 1, 'TEST 期中考试安排', '第9周进行期中考试', '考务', 900002, '2026-10-20 10:00:00', NULL, 0, 'PUBLISHED', NULL, NOW(), NOW()),
(900703, 1, 'TEST 草稿通知', '尚未发布', '其他', 900001, NULL, NULL, 0, 'DRAFT', NULL, NOW(), NOW());

INSERT INTO school_notice_audience (id, notice_id, target_type, target_id, exclude_flag) VALUES
(900711, 900701, 'ALL', 0, 0),
(900712, 900702, 'CLASS', 900104, 0);

INSERT INTO school_notice_read (id, notice_id, user_id, read_at) VALUES
(900721, 900701, 900004, '2026-08-26 08:00:00');

INSERT INTO school_regulation (id, customer_id, title, category, org_id, current_version, status, created_at) VALUES
(900801, 1, 'TEST 学生手册', '学生手册', 900101, 2, 1, NOW());

INSERT INTO school_regulation_version (id, regulation_id, version_no, content_md, attachment_json, effective_from, effective_to, change_note, status, created_by, created_at) VALUES
(900811, 900801, 'V1.0', '第一章 总则', NULL, '2026-09-01', '2026-11-30', '初版', 2, 900001, NOW()),
(900812, 900801, 'V2.0', '第一章 总则（修订）', NULL, '2026-12-01', NULL, '补充考试纪律', 1, 900001, NOW());

INSERT INTO school_schedule (id, customer_id, term_id, course_id, teacher_id, class_org_id, room, weekday, period_id, week_mask, start_week, end_week, status, created_at) VALUES
(900901, 1, 900201, 900401, 900002, 900104, 'TEST-A101', 1, 900301, 'ALL', 1, 20, 1, NOW()),
(900902, 1, 900201, 900402, 900002, 900104, 'TEST-A102', 3, 900302, 'ODD', 1, 20, 1, NOW()),
(900903, 1, 900201, 900404, 900003, 900105, 'TEST-B201', 5, 900303, 'ALL', 1, 20, 1, NOW());

-- ---------- P6 教务核心 ----------
INSERT INTO school_exam (id, customer_id, term_id, exam_name, exam_type, exam_date, location, stream_status, remark, created_at, updated_at) VALUES
(901001, 1, 900201, 'TEST 第一次月考', 'MONTHLY', '2026-10-15', 'TEST-A101', 'PUBLISHED', '已发布', NOW(), NOW()),
(901002, 1, 900201, 'TEST 期中考试', 'MIDTERM', '2026-11-10', 'TEST-A102', 'PUBLISHED', '已发布', NOW(), NOW()),
(901003, 1, 900201, 'TEST 期末考试', 'FINAL', '2027-01-10', 'TEST-A101', 'DRAFT', '草稿', NOW(), NOW());

INSERT INTO school_homework (id, customer_id, term_id, course_id, teacher_id, title, content_md, due_at, stream_status, created_at, updated_at) VALUES
(901101, 1, 900201, 900401, 900002, 'TEST 链表与树作业', '完成课后习题1-10', '2026-10-20 23:59:00', 'PUBLISHED', NOW(), NOW()),
(901102, 1, 900201, 900402, 900002, 'TEST 数据库设计作业', '提交ER图', '2026-11-05 23:59:00', 'PUBLISHED', NOW(), NOW()),
(901103, 1, 900201, 900404, 900003, 'TEST 物理实验报告', '测量自由落体', '2026-12-01 23:59:00', 'DRAFT', NOW(), NOW());

INSERT INTO school_enrollment (id, customer_id, student_id, change_type, before_org_id, after_org_id, reason, effective_date, operator_id, stream_status, created_at) VALUES
(901201, 1, 900005, 'TRANSFER', 900104, 900105, 'TEST 班级调整', '2026-10-08', 900001, 'APPROVED', NOW()),
(901202, 1, 900004, 'SUSPEND', 900104, 0, 'TEST 休学申请', '2026-11-15', 900001, 'SUBMITTED', NOW());

INSERT INTO school_course_selection (id, customer_id, term_id, student_id, course_id, selection_type, stream_status, created_at) VALUES
(901301, 1, 900201, 900004, 900401, 'COURSE', 'SELECTED', NOW()),
(901302, 1, 900201, 900004, 900402, 'COURSE', 'SELECTED', NOW()),
(901303, 1, 900201, 900005, 900401, 'COURSE', 'SELECTED', NOW()),
(901304, 1, 900201, 900005, 900404, 'SUBJECT', 'DROPPED', NOW());

INSERT INTO school_score (id, customer_id, term_id, student_id, course_id, exam_id, exam_type, score, credit, teacher_id, stream_status, remark, created_at, updated_at) VALUES
(901401, 1, 900201, 900004, 900401, 901001, 'MONTHLY', 92.00, 4.0, 900002, 'APPROVED', '优秀', NOW(), NOW()),
(901402, 1, 900201, 900004, 900402, 901001, 'MONTHLY', 88.00, 3.0, 900002, 'SUBMITTED', '良好', NOW(), NOW()),
(901403, 1, 900201, 900005, 900401, 901001, 'MONTHLY', 76.00, 4.0, 900002, 'APPROVED', '及格', NOW(), NOW()),
(901404, 1, 900201, 900005, 900404, 901002, 'MIDTERM', 81.00, 3.0, 900003, 'DRAFT', '待提交', NOW(), NOW()),
(901405, 1, 900201, 900004, 900401, 901002, 'MIDTERM', 95.00, 4.0, 900002, 'APPROVED', '优秀', NOW(), NOW()),
(901406, 1, 900201, 900005, 900401, 901002, 'MIDTERM', 70.00, 4.0, 900002, 'SUBMITTED', '及格', NOW(), NOW()),
(901407, 1, 900201, 900004, 900404, 901003, 'FINAL', 84.00, 3.0, 900003, 'DRAFT', '待提交', NOW(), NOW());

-- ---------- P7 学生发展 ----------
INSERT INTO school_award (id, customer_id, student_id, record_type, level, title, reason, decision_date, operator_id, stream_status, created_at) VALUES
(902001, 1, 900004, 'AWARD', '校级', 'TEST 三好学生', '学业与表现优秀', '2026-11-20', 900001, 'APPROVED', NOW()),
(902002, 1, 900005, 'PUNISH', '院级', 'TEST 迟到通报', '累计迟到3次', '2026-10-30', 900002, 'APPROVED', NOW());

INSERT INTO school_financial_aid (id, customer_id, student_id, term_id, aid_type, amount, apply_status, reviewer_id, remark, created_at) VALUES
(902101, 1, 900005, 900201, 'SCHOLARSHIP', 5000.00, 'PAID', 900001, 'TEST 一等奖学金', NOW()),
(902102, 1, 900004, 900201, 'GRANT', 2000.00, 'SUBMITTED', 0, 'TEST 助学金申请', NOW());

INSERT INTO school_assessment (id, customer_id, student_id, term_id, dimension, self_score, teacher_score, self_comment, teacher_comment, stream_status, updated_at) VALUES
(902201, 1, 900004, 900201, 'MORAL', 95.00, 92.00, '遵守校纪', '品行端正', 'APPROVED', NOW()),
(902202, 1, 900004, 900201, 'INTELLECTUAL', 90.00, 94.00, '学习认真', '成绩优秀', 'APPROVED', NOW()),
(902203, 1, 900004, 900201, 'PHYSICAL', 88.00, 85.00, '坚持锻炼', '体质良好', 'SUBMITTED', NOW()),
(902204, 1, 900004, 900201, 'AESTHETIC', 85.00, 88.00, '参加合唱', '表现积极', 'DRAFT', NOW()),
(902205, 1, 900004, 900201, 'LABOR', 92.00, 90.00, '完成值日', '劳动积极', 'APPROVED', NOW());

INSERT INTO school_alert (id, customer_id, student_id, alert_type, alert_level, detail, source, stream_status, handle_note, handler_id, created_at) VALUES
(902301, 1, 900005, 'ACADEMIC', 'HIGH', 'TEST 数学连续两次不及格', 'score', 'OPEN', '', 0, NOW()),
(902302, 1, 900004, 'ATTENDANCE', 'MEDIUM', 'TEST 本月迟到4次', 'attendance', 'HANDLED', '已谈话', 900003, NOW()),
(902303, 1, 900005, 'CREDIT', 'LOW', 'TEST 学分进度偏慢', 'credit', 'OPEN', '', 0, NOW());

INSERT INTO school_growth_record (id, customer_id, student_id, record_type, title, content_md, record_date, operator_id, created_at) VALUES
(902401, 1, 900004, 'ACTIVITY', 'TEST 志愿服务', '参加校园志愿服务20小时', '2026-10-12', 900003, NOW()),
(902402, 1, 900004, 'ADMISSION', 'TEST 竞赛获奖', '省级算法竞赛二等奖', '2026-11-08', 900002, NOW()),
(902403, 1, 900005, 'EMPLOYMENT', 'TEST 实习记录', '完成企业实习', '2026-12-01', 900003, NOW());

-- ---------- P8 德育与导师 ----------
INSERT INTO school_mentor_group (id, customer_id, term_id, mentor_id, student_id, mentor_type, status, created_at) VALUES
(903001, 1, 900201, 900003, 900004, 'ACADEMIC', 1, NOW()),
(903002, 1, 900201, 900003, 900005, 'ACADEMIC', 1, NOW()),
(903003, 1, 900201, 900002, 900004, 'HEAD_TEACHER', 1, NOW());

INSERT INTO school_mentor_record (id, customer_id, mentor_id, student_id, record_type, content_md, follow_up, record_date, stream_status, created_at) VALUES
(903101, 1, 900003, 900004, 'TALK', 'TEST 学业规划沟通', '下月复查进度', '2026-11-01', 'DONE', NOW()),
(903102, 1, 900003, 900005, 'GUIDANCE', 'TEST 学习方法指导', '每周提交学习计划', '2026-11-20', 'DONE', NOW());

INSERT INTO school_home_contact (id, customer_id, student_id, parent_id, teacher_id, contact_type, content_md, contact_date, follow_up, stream_status, created_at) VALUES
(903201, 1, 900004, 900006, 900003, 'CALL', 'TEST 电话沟通在校表现', '2026-10-25', '持续关注', 'DONE', NOW()),
(903202, 1, 900005, 900006, 900002, 'MESSAGE', 'TEST 微信沟通学业预警', '2026-11-18', '已回复', 'DONE', NOW());

-- ---------- P9 行政办公 ----------
INSERT INTO school_document (id, customer_id, doc_no, title, doc_type, content_md, drafter_id, current_node, stream_status, remark, created_at, updated_at) VALUES
(904001, 1, 'TEST-DOC-001', 'TEST 关于期中考试安排的通知', 'NOTICE', '期中考试安排如下', 900002, '办公室', 'SUBMITTED', '', NOW(), NOW()),
(904002, 1, 'TEST-DOC-002', 'TEST 学生管理规定', 'RULE', '学生管理规定正文', 900001, '校长室', 'APPROVED', '', NOW(), NOW()),
(904003, 1, 'TEST-DOC-003', 'TEST 采购申请单', 'APPLY', '申请采购投影仪', 900002, '', 'DRAFT', '', NOW(), NOW()),
(904004, 1, 'TEST-DOC-004', 'TEST 寒假放假通知', 'NOTICE', '寒假时间待定', 900001, '', 'ARCHIVED', '', NOW(), NOW());

INSERT INTO school_meeting (id, customer_id, meeting_title, meeting_type, meeting_date, location, host_id, attendee_json, content_md, minutes_md, stream_status, created_at) VALUES
(904101, 1, 'TEST 教务处例会', 'REGULAR', '2026-12-02 14:00:00', 'TEST-会议室1', 900002, '[900001,900003]', '讨论期中考试', '形成整改清单', 'DONE', NOW()),
(904102, 1, 'TEST 班主任工作会议', 'SPECIAL', '2026-12-08 15:00:00', 'TEST-会议室2', 900001, '[900002,900003]', '讨论学风建设', '', 'SCHEDULED', NOW());

INSERT INTO school_approval (id, customer_id, approval_type, applicant_id, title, reason, payload_json, current_approver_id, stream_status, approved_at, created_at, updated_at) VALUES
(904201, 1, 'LEAVE', 900004, 'TEST 学生请假申请', '身体不适需请假', '{"days":2}', 900003, 'SUBMITTED', NULL, NOW(), NOW()),
(904202, 1, 'SEAL', 900002, 'TEST 用章申请', '证明材料盖章', '{"sealType":"院章"}', 900001, 'APPROVED', '2026-11-25 10:00:00', NOW(), NOW()),
(904203, 1, 'PURCHASE', 900002, 'TEST 设备采购', '补充机房设备', '{"amount":12000}', 900001, 'DRAFT', NULL, NOW(), NOW()),
(904204, 1, 'OTHER', 900005, 'TEST 活动申请', '社团活动申请', '{}', 900001, 'REJECTED', NULL, NOW(), NOW());

INSERT INTO school_calendar (id, customer_id, term_id, event_title, event_type, event_date, remark, status, created_at) VALUES
(904301, 1, 900201, 'TEST 开学典礼', 'EVENT', '2026-09-01', '操场集合', 1, NOW()),
(904302, 1, 900201, 'TEST 期中考试', 'EXAM', '2026-11-10', '第9周', 1, NOW()),
(904303, 1, 900201, 'TEST 校运动会', 'ACTIVITY', '2026-10-28', '延期举行', 0, NOW());

-- ---------- P10 校园服务与后勤（7 类台账） ----------
INSERT INTO school_dorm (id, customer_id, dorm_code, building, room_no, capacity, status, remark) VALUES
(905001, 1, 'TEST-DORM-A101', 'TEST-宿舍楼A', '101', 4, 1, '四人间'),
(905002, 1, 'TEST-DORM-B202', 'TEST-宿舍楼B', '202', 6, 1, '六人间');

INSERT INTO school_dorm_assign (id, customer_id, dorm_id, student_id, check_in_date, check_out_date, stream_status, created_at) VALUES
(905101, 1, 905001, 900004, '2026-09-02', NULL, 'ACTIVE', NOW()),
(905102, 1, 905002, 900005, '2026-09-02', NULL, 'ACTIVE', NOW());

INSERT INTO school_repair (id, customer_id, reporter_id, location, repair_type, description, handler_id, handle_status, handle_note, created_at, updated_at) VALUES
(905201, 1, 900004, 'TEST-A101', 'ELECTRIC', '灯管损坏', 0, 'PENDING', '', NOW(), NOW()),
(905202, 1, 900005, 'TEST-宿舍B202', 'WATER', '水龙头漏水', 900003, 'PROCESSING', '已派单', NOW(), NOW()),
(905203, 1, 900002, 'TEST-办公楼', 'OTHER', '门锁故障', 900003, 'DONE', '已更换', NOW(), NOW());

INSERT INTO school_card (id, customer_id, user_id, card_no, card_type, balance, status) VALUES
(905301, 1, 900004, 'TEST-CARD-001', 'CAMPUS', 128.50, 1),
(905302, 1, 900005, 'TEST-CARD-002', 'CAMPUS', 60.00, 1),
(905303, 1, 900006, 'TEST-CARD-003', 'PARENT', 0.00, 0);

INSERT INTO school_book (id, customer_id, isbn, book_title, author, publisher, total_count, available_count, status) VALUES
(905401, 1, 'TEST-ISBN-001', '数据结构与算法', '张明', '测试出版社', 10, 7, 1),
(905402, 1, 'TEST-ISBN-002', '数据库系统概念', '李红', '测试出版社', 8, 5, 1),
(905403, 1, 'TEST-ISBN-003', '大学物理', '王刚', '测试出版社', 6, 6, 1);

INSERT INTO school_borrow (id, customer_id, book_id, user_id, borrow_date, due_date, return_date, stream_status) VALUES
(905501, 1, 905401, 900004, '2026-11-01', '2026-12-01', NULL, 'BORROWED'),
(905502, 1, 905402, 900005, '2026-10-15', '2026-11-15', '2026-11-10', 'RETURNED'),
(905503, 1, 905403, 900004, '2026-09-20', '2026-10-20', NULL, 'OVERDUE');

INSERT INTO school_asset (id, customer_id, asset_no, asset_name, asset_type, location, custodian_id, purchase_date, status, remark) VALUES
(905601, 1, 'TEST-ASSET-001', '投影仪', 'EQUIPMENT', 'TEST-A101', 900002, '2026-09-01', 1, ''),
(905602, 1, 'TEST-ASSET-002', '实验显微镜', 'EQUIPMENT', 'TEST-实验室1', 900003, '2026-09-05', 1, ''),
(905603, 1, 'TEST-ASSET-003', '旧电脑', 'EQUIPMENT', 'TEST-库房', 900002, '2020-01-10', 0, '待报废');

-- ---------- P11 科研与教研（3 类台账） ----------
INSERT INTO school_research_project (id, customer_id, owner_id, project_name, project_type, level, fund_amount, start_date, end_date, stream_status, created_at) VALUES
(906001, 1, 900002, 'TEST 智能算法研究', 'RESEARCH', '省级', 200000.00, '2026-01-01', '2027-12-31', 'ONGOING', NOW()),
(906002, 1, 900003, 'TEST 教学改革项目', 'TEACHING', '校级', 50000.00, '2026-03-01', '2026-12-31', 'DONE', NOW()),
(906003, 1, 900002, 'TEST 校企联合课题', 'COOPERATION', '企业级', 100000.00, '2026-09-01', NULL, 'APPLY', NOW());

INSERT INTO school_research_output (id, customer_id, owner_id, output_type, title, publish_date, level, remark, created_at) VALUES
(906101, 1, 900002, 'PAPER', 'TEST 高影响因子论文', '2026-06-15', 'SCI一区', '', NOW()),
(906102, 1, 900003, 'PATENT', 'TEST 教学辅助装置专利', '2026-08-20', '发明专利', '', NOW()),
(906103, 1, 900002, 'AWARD', 'TEST 科学进步奖', '2026-11-01', '省级', '', NOW());

INSERT INTO school_teaching_research (id, customer_id, org_id, owner_id, activity_title, activity_date, content_md, stream_status, created_at) VALUES
(906201, 1, 900101, 900002, 'TEST 数据结构教研活动', '2026-10-15', '讨论课程难点', 'DONE', NOW()),
(906202, 1, 900104, 900003, 'TEST 班主任教研沙龙', '2026-11-20', '学生管理经验分享', 'DONE', NOW());

-- ---------- P12 安全与消息（3 类台账） ----------
INSERT INTO school_visitor (id, customer_id, visitor_name, visitor_phone, visit_user_id, visit_date, leave_date, stream_status, created_at) VALUES
(907001, 1, 'TEST 访客张三', '13800000001', 900002, '2026-12-01 09:00:00', '2026-12-01 11:00:00', 'LEFT', NOW()),
(907002, 1, 'TEST 访客李四', '13800000002', 900001, '2026-12-04 10:00:00', NULL, 'VISITING', NOW()),
(907003, 1, 'TEST 家长访客', '13800000003', 900003, '2026-11-28 14:00:00', '2026-11-28 16:00:00', 'LEFT', NOW());

INSERT INTO school_access_log (id, customer_id, user_id, access_type, gate_name, access_at, created_at) VALUES
(907101, 1, 900004, 'IN',  'TEST-南门', '2026-12-04 07:50:00', NOW()),
(907102, 1, 900004, 'OUT', 'TEST-南门', '2026-12-04 17:30:00', NOW()),
(907103, 1, 900005, 'IN',  'TEST-北门', '2026-12-04 08:05:00', NOW()),
(907104, 1, 900005, 'OUT', 'TEST-北门', '2026-12-04 18:00:00', NOW()),
(907105, 1, 900002, 'IN',  'TEST-东门', '2026-12-04 07:40:00', NOW()),
(907106, 1, 900003, 'IN',  'TEST-西门', '2026-12-04 08:00:00', NOW());

INSERT INTO school_message (id, customer_id, receiver_id, title, content_md, channel, read_flag, send_at, stream_status, created_at) VALUES
(907201, 1, 900004, 'TEST 成绩发布提醒', '期中成绩已发布', 'INBOX', 0, '2026-11-12 09:00:00', 'SENT', NOW()),
(907202, 1, 900005, 'TEST 学业预警提醒', '请关注学业预警', 'SMS', 1, '2026-11-13 09:00:00', 'SENT', NOW()),
(907203, 1, 900006, 'TEST 家长通知', '家长会通知', 'WECHAT', 0, '2026-12-01 09:00:00', 'SENT', NOW()),
(907204, 1, 900001, 'TEST 审批待办提醒', '有1条审批待处理', 'INBOX', 0, '2026-12-04 09:00:00', 'SENT', NOW());

-- 权限缓存版本号自增，确保新账号/角色授权立即生效
UPDATE sys_config SET config_value = CAST(config_value AS UNSIGNED) + 1, updated_at = NOW()
WHERE config_key = 'permission_version';

COMMIT;
