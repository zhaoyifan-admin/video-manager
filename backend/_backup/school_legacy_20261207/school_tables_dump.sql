-- 旧 school 子系统全量表结构与数据备份
-- 生成时间: 2026-12-07

SET FOREIGN_KEY_CHECKS=0;

CREATE TABLE `school_access_log` (
  `id` int unsigned NOT NULL AUTO_INCREMENT,
  `customer_id` int unsigned NOT NULL,
  `user_id` int unsigned NOT NULL,
  `access_type` varchar(10) NOT NULL DEFAULT 'IN' COMMENT 'IN/OUT',
  `gate_name` varchar(120) NOT NULL DEFAULT '',
  `access_at` datetime DEFAULT NULL,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_customer_user` (`customer_id`,`user_id`,`access_at`)
) ENGINE=InnoDB AUTO_INCREMENT=907107 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='门禁出入记录';

CREATE TABLE `school_alert` (
  `id` int unsigned NOT NULL AUTO_INCREMENT,
  `customer_id` int unsigned NOT NULL,
  `student_id` int unsigned NOT NULL,
  `alert_type` varchar(32) NOT NULL COMMENT 'ACADEMIC/ATTENDANCE/CREDIT/PSYCHO',
  `alert_level` varchar(20) NOT NULL DEFAULT 'MEDIUM' COMMENT 'LOW/MEDIUM/HIGH',
  `detail` varchar(500) NOT NULL DEFAULT '',
  `source` varchar(64) NOT NULL DEFAULT '',
  `stream_status` varchar(20) NOT NULL DEFAULT 'OPEN' COMMENT 'OPEN/HANDLED/CLOSED',
  `handle_note` varchar(500) NOT NULL DEFAULT '',
  `handler_id` int unsigned NOT NULL DEFAULT '0',
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_customer_status` (`customer_id`,`stream_status`)
) ENGINE=InnoDB AUTO_INCREMENT=902304 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='学业/行为预警';

CREATE TABLE `school_approval` (
  `id` int unsigned NOT NULL AUTO_INCREMENT,
  `customer_id` int unsigned NOT NULL,
  `approval_type` varchar(32) NOT NULL COMMENT 'LEAVE/SEAL/PURCHASE/OTHER',
  `applicant_id` int unsigned NOT NULL DEFAULT '0',
  `title` varchar(200) NOT NULL,
  `reason` varchar(500) NOT NULL DEFAULT '',
  `payload_json` json DEFAULT NULL,
  `current_approver_id` int unsigned NOT NULL DEFAULT '0',
  `stream_status` varchar(20) NOT NULL DEFAULT 'DRAFT' COMMENT 'DRAFT/SUBMITTED/APPROVED/REJECTED',
  `approved_at` datetime DEFAULT NULL,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_customer_status` (`customer_id`,`stream_status`)
) ENGINE=InnoDB AUTO_INCREMENT=904205 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='通用审批';

CREATE TABLE `school_assessment` (
  `id` int unsigned NOT NULL AUTO_INCREMENT,
  `customer_id` int unsigned NOT NULL,
  `student_id` int unsigned NOT NULL,
  `term_id` int unsigned NOT NULL DEFAULT '0',
  `dimension` varchar(20) NOT NULL COMMENT 'MORAL/INTELLECTUAL/PHYSICAL/AESTHETIC/LABOR',
  `self_score` decimal(5,2) DEFAULT NULL,
  `teacher_score` decimal(5,2) DEFAULT NULL,
  `self_comment` text,
  `teacher_comment` text,
  `stream_status` varchar(20) NOT NULL DEFAULT 'DRAFT',
  `updated_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_term_student_dim` (`customer_id`,`term_id`,`student_id`,`dimension`)
) ENGINE=InnoDB AUTO_INCREMENT=902206 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='综合素质评价（五维）';

CREATE TABLE `school_asset` (
  `id` int unsigned NOT NULL AUTO_INCREMENT,
  `customer_id` int unsigned NOT NULL,
  `asset_no` varchar(64) NOT NULL,
  `asset_name` varchar(160) NOT NULL,
  `asset_type` varchar(32) NOT NULL DEFAULT 'OTHER',
  `location` varchar(120) NOT NULL DEFAULT '',
  `custodian_id` int unsigned NOT NULL DEFAULT '0',
  `purchase_date` date DEFAULT NULL,
  `status` tinyint(1) NOT NULL DEFAULT '1',
  `remark` varchar(255) NOT NULL DEFAULT '',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_customer_asset` (`customer_id`,`asset_no`)
) ENGINE=InnoDB AUTO_INCREMENT=905604 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='资产';

CREATE TABLE `school_award` (
  `id` int unsigned NOT NULL AUTO_INCREMENT,
  `customer_id` int unsigned NOT NULL,
  `student_id` int unsigned NOT NULL,
  `record_type` varchar(20) NOT NULL COMMENT 'AWARD/PUNISH',
  `level` varchar(32) NOT NULL DEFAULT '',
  `title` varchar(160) NOT NULL,
  `reason` varchar(500) NOT NULL DEFAULT '',
  `decision_date` date DEFAULT NULL,
  `operator_id` int unsigned NOT NULL DEFAULT '0',
  `stream_status` varchar(20) NOT NULL DEFAULT 'APPROVED',
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_customer_student` (`customer_id`,`student_id`)
) ENGINE=InnoDB AUTO_INCREMENT=902003 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='奖惩记录';

CREATE TABLE `school_book` (
  `id` int unsigned NOT NULL AUTO_INCREMENT,
  `customer_id` int unsigned NOT NULL,
  `isbn` varchar(32) NOT NULL DEFAULT '',
  `book_title` varchar(200) NOT NULL,
  `author` varchar(120) NOT NULL DEFAULT '',
  `publisher` varchar(120) NOT NULL DEFAULT '',
  `total_count` int unsigned NOT NULL DEFAULT '1',
  `available_count` int unsigned NOT NULL DEFAULT '1',
  `status` tinyint(1) NOT NULL DEFAULT '1',
  PRIMARY KEY (`id`),
  KEY `idx_customer_title` (`customer_id`,`book_title`)
) ENGINE=InnoDB AUTO_INCREMENT=905404 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='图书';

CREATE TABLE `school_borrow` (
  `id` int unsigned NOT NULL AUTO_INCREMENT,
  `customer_id` int unsigned NOT NULL,
  `book_id` int unsigned NOT NULL,
  `user_id` int unsigned NOT NULL,
  `borrow_date` date DEFAULT NULL,
  `due_date` date DEFAULT NULL,
  `return_date` date DEFAULT NULL,
  `stream_status` varchar(20) NOT NULL DEFAULT 'BORROWED' COMMENT 'BORROWED/RETURNED/OVERDUE',
  PRIMARY KEY (`id`),
  KEY `idx_customer_user` (`customer_id`,`user_id`)
) ENGINE=InnoDB AUTO_INCREMENT=905504 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='借阅';

CREATE TABLE `school_calendar` (
  `id` int unsigned NOT NULL AUTO_INCREMENT,
  `customer_id` int unsigned NOT NULL,
  `term_id` int unsigned NOT NULL DEFAULT '0',
  `event_title` varchar(160) NOT NULL,
  `event_type` varchar(32) NOT NULL DEFAULT 'EVENT',
  `event_date` date DEFAULT NULL,
  `remark` varchar(255) NOT NULL DEFAULT '',
  `status` tinyint(1) NOT NULL DEFAULT '1',
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_customer_date` (`customer_id`,`event_date`)
) ENGINE=InnoDB AUTO_INCREMENT=904304 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='校历与日程';

CREATE TABLE `school_card` (
  `id` int unsigned NOT NULL AUTO_INCREMENT,
  `customer_id` int unsigned NOT NULL,
  `user_id` int unsigned NOT NULL,
  `card_no` varchar(64) NOT NULL,
  `card_type` varchar(32) NOT NULL DEFAULT 'CAMPUS',
  `balance` decimal(10,2) NOT NULL DEFAULT '0.00',
  `status` tinyint(1) NOT NULL DEFAULT '1',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_customer_card` (`customer_id`,`card_no`),
  KEY `idx_customer_user` (`customer_id`,`user_id`)
) ENGINE=InnoDB AUTO_INCREMENT=905304 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='一卡通';

CREATE TABLE `school_course` (
  `id` int unsigned NOT NULL AUTO_INCREMENT,
  `customer_id` int unsigned NOT NULL,
  `course_code` varchar(64) NOT NULL,
  `course_name` varchar(128) NOT NULL,
  `credit` decimal(4,1) NOT NULL DEFAULT '0.0' COMMENT '学分，大学用',
  `status` tinyint(1) NOT NULL DEFAULT '1',
  `course_type` varchar(32) NOT NULL DEFAULT 'REQUIRED' COMMENT 'REQUIRED/ELECTIVE/SUBJECT',
  `capacity` int NOT NULL DEFAULT '-1' COMMENT '选课名额，-1=不限，0=已满',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_customer_course` (`customer_id`,`course_code`)
) ENGINE=InnoDB AUTO_INCREMENT=900407 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='课程字典';

CREATE TABLE `school_course_selection` (
  `id` int unsigned NOT NULL AUTO_INCREMENT,
  `customer_id` int unsigned NOT NULL,
  `term_id` int unsigned NOT NULL,
  `student_id` int unsigned NOT NULL,
  `course_id` int unsigned NOT NULL,
  `selection_type` varchar(32) NOT NULL DEFAULT 'COURSE' COMMENT 'COURSE 大学选课 / SUBJECT 中学选科',
  `stream_status` varchar(20) NOT NULL DEFAULT 'SELECTED' COMMENT 'SELECTED/DROPPED',
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_term_student_course` (`customer_id`,`term_id`,`student_id`,`course_id`),
  KEY `idx_term_course` (`customer_id`,`term_id`,`course_id`)
) ENGINE=InnoDB AUTO_INCREMENT=901305 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='选课/选科记录';

CREATE TABLE `school_document` (
  `id` int unsigned NOT NULL AUTO_INCREMENT,
  `customer_id` int unsigned NOT NULL,
  `doc_no` varchar(64) NOT NULL DEFAULT '',
  `title` varchar(200) NOT NULL,
  `doc_type` varchar(32) NOT NULL DEFAULT 'NOTICE',
  `content_md` text,
  `drafter_id` int unsigned NOT NULL DEFAULT '0',
  `current_node` varchar(64) NOT NULL DEFAULT '',
  `stream_status` varchar(20) NOT NULL DEFAULT 'DRAFT' COMMENT 'DRAFT/SUBMITTED/APPROVED/REJECTED/ARCHIVED',
  `remark` varchar(255) NOT NULL DEFAULT '',
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_customer_status` (`customer_id`,`stream_status`)
) ENGINE=InnoDB AUTO_INCREMENT=904005 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='公文流转';

CREATE TABLE `school_dorm` (
  `id` int unsigned NOT NULL AUTO_INCREMENT,
  `customer_id` int unsigned NOT NULL,
  `dorm_code` varchar(64) NOT NULL,
  `building` varchar(120) NOT NULL DEFAULT '',
  `room_no` varchar(32) NOT NULL DEFAULT '',
  `capacity` int unsigned NOT NULL DEFAULT '0',
  `status` tinyint(1) NOT NULL DEFAULT '1',
  `remark` varchar(255) NOT NULL DEFAULT '',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_customer_code` (`customer_id`,`dorm_code`)
) ENGINE=InnoDB AUTO_INCREMENT=905003 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='宿舍';

CREATE TABLE `school_dorm_assign` (
  `id` int unsigned NOT NULL AUTO_INCREMENT,
  `customer_id` int unsigned NOT NULL,
  `dorm_id` int unsigned NOT NULL,
  `student_id` int unsigned NOT NULL,
  `check_in_date` date DEFAULT NULL,
  `check_out_date` date DEFAULT NULL,
  `stream_status` varchar(20) NOT NULL DEFAULT 'ACTIVE' COMMENT 'ACTIVE/LEFT',
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_customer_student` (`customer_id`,`student_id`)
) ENGINE=InnoDB AUTO_INCREMENT=905103 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='宿舍入住';

CREATE TABLE `school_enrollment` (
  `id` int unsigned NOT NULL AUTO_INCREMENT,
  `customer_id` int unsigned NOT NULL,
  `student_id` int unsigned NOT NULL,
  `change_type` varchar(32) NOT NULL COMMENT 'TRANSFER/SUSPEND/RESUME/WITHDRAW/GRADUATE',
  `before_org_id` int unsigned NOT NULL DEFAULT '0',
  `after_org_id` int unsigned NOT NULL DEFAULT '0',
  `reason` varchar(255) NOT NULL DEFAULT '',
  `effective_date` date DEFAULT NULL,
  `operator_id` int unsigned NOT NULL DEFAULT '0',
  `stream_status` varchar(20) NOT NULL DEFAULT 'APPROVED',
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_customer_student` (`customer_id`,`student_id`)
) ENGINE=InnoDB AUTO_INCREMENT=901203 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='学籍异动：只增不改';

CREATE TABLE `school_exam` (
  `id` int unsigned NOT NULL AUTO_INCREMENT,
  `customer_id` int unsigned NOT NULL,
  `term_id` int unsigned NOT NULL DEFAULT '0',
  `exam_name` varchar(120) NOT NULL,
  `exam_type` varchar(32) NOT NULL DEFAULT 'MONTHLY',
  `exam_date` date DEFAULT NULL,
  `location` varchar(120) NOT NULL DEFAULT '',
  `stream_status` varchar(20) NOT NULL DEFAULT 'DRAFT',
  `remark` varchar(255) NOT NULL DEFAULT '',
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_customer_term` (`customer_id`,`term_id`)
) ENGINE=InnoDB AUTO_INCREMENT=901004 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='考务：考试安排';

CREATE TABLE `school_feature` (
  `id` int unsigned NOT NULL AUTO_INCREMENT,
  `customer_id` int unsigned NOT NULL,
  `feature_key` varchar(64) NOT NULL COMMENT '如 org.college / schedule.by_person',
  `enabled_flag` tinyint(1) NOT NULL DEFAULT '1',
  `config_json` json DEFAULT NULL COMMENT '功能专属配置，如课表节次定义',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_school_feature` (`customer_id`,`feature_key`)
) ENGINE=InnoDB AUTO_INCREMENT=107 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='学校功能开关：类型差异的配置来源';

CREATE TABLE `school_financial_aid` (
  `id` int unsigned NOT NULL AUTO_INCREMENT,
  `customer_id` int unsigned NOT NULL,
  `student_id` int unsigned NOT NULL,
  `term_id` int unsigned NOT NULL DEFAULT '0',
  `aid_type` varchar(32) NOT NULL COMMENT 'SCHOLARSHIP/GRANT/LOAN/WORKSTUDY',
  `amount` decimal(10,2) NOT NULL DEFAULT '0.00',
  `apply_status` varchar(20) NOT NULL DEFAULT 'SUBMITTED' COMMENT 'SUBMITTED/APPROVED/REJECTED/PAID',
  `reviewer_id` int unsigned NOT NULL DEFAULT '0',
  `remark` varchar(255) NOT NULL DEFAULT '',
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_customer_student` (`customer_id`,`student_id`)
) ENGINE=InnoDB AUTO_INCREMENT=902103 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='资助与奖学金';

CREATE TABLE `school_growth_record` (
  `id` int unsigned NOT NULL AUTO_INCREMENT,
  `customer_id` int unsigned NOT NULL,
  `student_id` int unsigned NOT NULL,
  `record_type` varchar(32) NOT NULL DEFAULT 'ACTIVITY',
  `title` varchar(160) NOT NULL,
  `content_md` text,
  `record_date` date DEFAULT NULL,
  `operator_id` int unsigned NOT NULL DEFAULT '0',
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_customer_student` (`customer_id`,`student_id`)
) ENGINE=InnoDB AUTO_INCREMENT=902404 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='成长档案';

CREATE TABLE `school_home_contact` (
  `id` int unsigned NOT NULL AUTO_INCREMENT,
  `customer_id` int unsigned NOT NULL,
  `student_id` int unsigned NOT NULL,
  `parent_id` int unsigned NOT NULL DEFAULT '0',
  `teacher_id` int unsigned NOT NULL DEFAULT '0',
  `contact_type` varchar(20) NOT NULL DEFAULT 'MESSAGE' COMMENT 'VISIT/CALL/MESSAGE',
  `content_md` text,
  `contact_date` date DEFAULT NULL,
  `follow_up` varchar(500) NOT NULL DEFAULT '',
  `stream_status` varchar(20) NOT NULL DEFAULT 'DONE',
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_customer_student` (`customer_id`,`student_id`)
) ENGINE=InnoDB AUTO_INCREMENT=903203 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='家校沟通记录';

CREATE TABLE `school_homework` (
  `id` int unsigned NOT NULL AUTO_INCREMENT,
  `customer_id` int unsigned NOT NULL,
  `term_id` int unsigned NOT NULL DEFAULT '0',
  `course_id` int unsigned NOT NULL DEFAULT '0',
  `teacher_id` int unsigned NOT NULL DEFAULT '0',
  `title` varchar(160) NOT NULL,
  `content_md` text,
  `due_at` datetime DEFAULT NULL,
  `stream_status` varchar(20) NOT NULL DEFAULT 'PUBLISHED',
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_customer_term` (`customer_id`,`term_id`)
) ENGINE=InnoDB AUTO_INCREMENT=901104 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='作业布置';

CREATE TABLE `school_meeting` (
  `id` int unsigned NOT NULL AUTO_INCREMENT,
  `customer_id` int unsigned NOT NULL,
  `meeting_title` varchar(200) NOT NULL,
  `meeting_type` varchar(32) NOT NULL DEFAULT 'REGULAR',
  `meeting_date` datetime DEFAULT NULL,
  `location` varchar(120) NOT NULL DEFAULT '',
  `host_id` int unsigned NOT NULL DEFAULT '0',
  `attendee_json` json DEFAULT NULL,
  `content_md` text,
  `minutes_md` text,
  `stream_status` varchar(20) NOT NULL DEFAULT 'SCHEDULED',
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_customer_date` (`customer_id`,`meeting_date`)
) ENGINE=InnoDB AUTO_INCREMENT=904103 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='会议管理';

CREATE TABLE `school_mentor_group` (
  `id` int unsigned NOT NULL AUTO_INCREMENT,
  `customer_id` int unsigned NOT NULL,
  `term_id` int unsigned NOT NULL DEFAULT '0',
  `mentor_id` int unsigned NOT NULL,
  `student_id` int unsigned NOT NULL,
  `mentor_type` varchar(32) NOT NULL DEFAULT 'ACADEMIC' COMMENT 'ACADEMIC/THESIS/HEAD_TEACHER/COUNSELOR',
  `status` tinyint(1) NOT NULL DEFAULT '1',
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_term_mentor_student` (`customer_id`,`term_id`,`mentor_id`,`student_id`,`mentor_type`),
  KEY `idx_student` (`customer_id`,`student_id`)
) ENGINE=InnoDB AUTO_INCREMENT=903004 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='导师-学生关系';

CREATE TABLE `school_mentor_record` (
  `id` int unsigned NOT NULL AUTO_INCREMENT,
  `customer_id` int unsigned NOT NULL,
  `mentor_id` int unsigned NOT NULL,
  `student_id` int unsigned NOT NULL,
  `record_type` varchar(32) NOT NULL COMMENT 'TALK/GUIDANCE/CLASS_MEETING/THESIS',
  `content_md` text,
  `follow_up` varchar(500) NOT NULL DEFAULT '',
  `record_date` date DEFAULT NULL,
  `stream_status` varchar(20) NOT NULL DEFAULT 'DONE',
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_mentor` (`customer_id`,`mentor_id`),
  KEY `idx_student` (`customer_id`,`student_id`)
) ENGINE=InnoDB AUTO_INCREMENT=903103 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='谈心/指导记录（敏感，字段级权限）';

CREATE TABLE `school_message` (
  `id` int unsigned NOT NULL AUTO_INCREMENT,
  `customer_id` int unsigned NOT NULL,
  `receiver_id` int unsigned NOT NULL,
  `title` varchar(160) NOT NULL,
  `content_md` text,
  `channel` varchar(20) NOT NULL DEFAULT 'INBOX' COMMENT 'INBOX/SMS/WECHAT',
  `read_flag` tinyint(1) NOT NULL DEFAULT '0',
  `send_at` datetime DEFAULT NULL,
  `stream_status` varchar(20) NOT NULL DEFAULT 'SENT',
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_receiver` (`customer_id`,`receiver_id`,`read_flag`)
) ENGINE=InnoDB AUTO_INCREMENT=907205 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='消息推送';

CREATE TABLE `school_notice` (
  `id` int unsigned NOT NULL AUTO_INCREMENT,
  `customer_id` int unsigned NOT NULL,
  `title` varchar(200) NOT NULL,
  `content_md` mediumtext NOT NULL COMMENT 'Markdown 正文',
  `category` varchar(64) NOT NULL DEFAULT 'general' COMMENT '通知分类，走字典',
  `publisher_id` int unsigned NOT NULL,
  `publish_at` datetime DEFAULT NULL COMMENT 'NULL=草稿；定时发布由读取时惰性生效',
  `expire_at` datetime DEFAULT NULL COMMENT '过期时间',
  `top_flag` tinyint(1) NOT NULL DEFAULT '0',
  `status` varchar(20) NOT NULL DEFAULT 'DRAFT' COMMENT 'DRAFT/PUBLISHED/WITHDRAWN',
  `withdraw_at` datetime DEFAULT NULL,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_customer_status` (`customer_id`,`status`,`publish_at`),
  KEY `idx_publisher` (`publisher_id`)
) ENGINE=InnoDB AUTO_INCREMENT=900704 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='校园通知主体';

CREATE TABLE `school_notice_audience` (
  `id` int unsigned NOT NULL AUTO_INCREMENT,
  `notice_id` int unsigned NOT NULL,
  `target_type` varchar(32) NOT NULL COMMENT 'ALL/ORG/ROLE/USER',
  `target_id` int unsigned NOT NULL DEFAULT '0' COMMENT 'ORG=school_org.id；ROLE=sys_role.id；USER=users.id',
  `exclude_flag` tinyint(1) NOT NULL DEFAULT '0' COMMENT '1=排除该受众，用于全院除某班',
  PRIMARY KEY (`id`),
  KEY `idx_notice` (`notice_id`),
  KEY `idx_target` (`target_type`,`target_id`)
) ENGINE=InnoDB AUTO_INCREMENT=900713 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='通知受众：一条通知多行，ANY 命中即可见';

CREATE TABLE `school_notice_read` (
  `id` int unsigned NOT NULL AUTO_INCREMENT,
  `notice_id` int unsigned NOT NULL,
  `user_id` int unsigned NOT NULL,
  `read_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_notice_user` (`notice_id`,`user_id`),
  KEY `idx_user` (`user_id`,`read_at`)
) ENGINE=InnoDB AUTO_INCREMENT=900722 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='通知已读回执';

CREATE TABLE `school_org` (
  `id` int unsigned NOT NULL AUTO_INCREMENT,
  `customer_id` int unsigned NOT NULL COMMENT '租户隔离',
  `org_type` varchar(32) NOT NULL COMMENT 'college 学院 / major 专业 / grade 年级 / class 班级 / dept 行政部门',
  `parent_id` int unsigned NOT NULL DEFAULT '0',
  `ancestor_path` varchar(500) NOT NULL DEFAULT '' COMMENT '/1/5/23/ 路径，与 sys_dept 同款',
  `org_name` varchar(128) NOT NULL,
  `org_code` varchar(64) NOT NULL DEFAULT '',
  `dept_id` int unsigned NOT NULL DEFAULT '0' COMMENT '对应 sys_dept.id，用于复用部门树可见性',
  `sort_no` int NOT NULL DEFAULT '0',
  `status` tinyint(1) NOT NULL DEFAULT '1',
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_customer_code` (`customer_id`,`org_code`),
  KEY `idx_customer_type` (`customer_id`,`org_type`,`status`),
  KEY `idx_parent` (`parent_id`)
) ENGINE=InnoDB AUTO_INCREMENT=900106 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='学校组织架构：统一自关联树';

CREATE TABLE `school_org_member` (
  `id` int unsigned NOT NULL AUTO_INCREMENT,
  `customer_id` int unsigned NOT NULL,
  `org_id` int unsigned NOT NULL,
  `user_id` int unsigned NOT NULL,
  `member_type` varchar(32) NOT NULL COMMENT 'STUDENT/TEACHER/ADMIN',
  `status` tinyint(1) NOT NULL DEFAULT '1',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_org_user` (`org_id`,`user_id`,`member_type`),
  KEY `idx_user` (`user_id`,`status`)
) ENGINE=InnoDB AUTO_INCREMENT=900506 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='组织成员：一人可属多个组织';

CREATE TABLE `school_parent_student` (
  `id` int unsigned NOT NULL AUTO_INCREMENT,
  `customer_id` int unsigned NOT NULL,
  `parent_user_id` int unsigned NOT NULL,
  `student_user_id` int unsigned NOT NULL,
  `relation` varchar(32) NOT NULL DEFAULT 'parent' COMMENT 'father/mother/guardian',
  `status` tinyint(1) NOT NULL DEFAULT '1',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_parent_student` (`parent_user_id`,`student_user_id`)
) ENGINE=InnoDB AUTO_INCREMENT=900602 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='家长-学生关联';

CREATE TABLE `school_period` (
  `id` int unsigned NOT NULL AUTO_INCREMENT,
  `customer_id` int unsigned NOT NULL,
  `term_id` int unsigned NOT NULL,
  `period_name` varchar(32) NOT NULL COMMENT '第1节 / 早读 / 晚自习',
  `start_time` time NOT NULL,
  `end_time` time NOT NULL,
  `sort_no` int NOT NULL DEFAULT '0',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_term_period` (`term_id`,`period_name`)
) ENGINE=InnoDB AUTO_INCREMENT=900305 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='节次时间定义';

CREATE TABLE `school_profile` (
  `id` int unsigned NOT NULL AUTO_INCREMENT,
  `customer_id` int unsigned NOT NULL COMMENT '指向 sys_customer.id',
  `school_code` varchar(64) NOT NULL COMMENT '学校编码，稳定键',
  `school_name` varchar(128) NOT NULL COMMENT '学校全称',
  `school_type` varchar(32) NOT NULL DEFAULT 'middle' COMMENT 'university 大学 / middle 中学 / primary 小学 / vocational 职校',
  `education_system` tinyint unsigned NOT NULL DEFAULT '3' COMMENT '学制年数：大学4/5，中学3',
  `term_type` varchar(20) NOT NULL DEFAULT 'semester' COMMENT 'semester 两学期 / trimester 三学期',
  `week_start` tinyint NOT NULL DEFAULT '1' COMMENT '周起始日：1 周一 / 7 周日',
  `principal_user_id` int unsigned NOT NULL DEFAULT '0' COMMENT '校长 user_id',
  `status` tinyint(1) NOT NULL DEFAULT '1',
  `remark` varchar(255) NOT NULL DEFAULT '',
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_school_customer` (`customer_id`),
  UNIQUE KEY `uk_school_code` (`school_code`)
) ENGINE=InnoDB AUTO_INCREMENT=2 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='学校档案：租户属性与类型配置';

CREATE TABLE `school_regulation` (
  `id` int unsigned NOT NULL AUTO_INCREMENT,
  `customer_id` int unsigned NOT NULL,
  `title` varchar(200) NOT NULL,
  `category` varchar(64) NOT NULL COMMENT '学校章程/教学制度/学生手册',
  `org_id` int unsigned NOT NULL DEFAULT '0' COMMENT '0=全校；非0=适用组织',
  `current_version` int unsigned NOT NULL DEFAULT '0' COMMENT '当前生效版本 id',
  `status` tinyint(1) NOT NULL DEFAULT '1' COMMENT '1 启用 / 0 废止整份章程',
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_customer_category` (`customer_id`,`category`,`status`)
) ENGINE=InnoDB AUTO_INCREMENT=900802 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='章程主体：元信息 + 当前版本指针';

CREATE TABLE `school_regulation_version` (
  `id` int unsigned NOT NULL AUTO_INCREMENT,
  `regulation_id` int unsigned NOT NULL,
  `version_no` varchar(32) NOT NULL COMMENT '如 V1.0 / 2026修订版',
  `content_md` mediumtext NOT NULL,
  `attachment_json` json DEFAULT NULL COMMENT '附件文件列表',
  `effective_from` date NOT NULL COMMENT '生效日期',
  `effective_to` date DEFAULT NULL COMMENT '废止日期；NULL=长期有效',
  `change_note` varchar(500) NOT NULL DEFAULT '' COMMENT '本次修订说明',
  `status` varchar(20) NOT NULL DEFAULT 'DRAFT' COMMENT 'DRAFT/ACTIVE/ARCHIVED',
  `created_by` int unsigned NOT NULL,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_regulation` (`regulation_id`,`effective_from`),
  KEY `idx_status` (`status`,`effective_from`,`effective_to`)
) ENGINE=InnoDB AUTO_INCREMENT=900813 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='章程版本：历史不可改，只增';

CREATE TABLE `school_repair` (
  `id` int unsigned NOT NULL AUTO_INCREMENT,
  `customer_id` int unsigned NOT NULL,
  `reporter_id` int unsigned NOT NULL DEFAULT '0',
  `location` varchar(160) NOT NULL DEFAULT '',
  `repair_type` varchar(32) NOT NULL DEFAULT 'OTHER',
  `description` varchar(500) NOT NULL DEFAULT '',
  `handler_id` int unsigned NOT NULL DEFAULT '0',
  `handle_status` varchar(20) NOT NULL DEFAULT 'PENDING' COMMENT 'PENDING/PROCESSING/DONE/CLOSED',
  `handle_note` varchar(500) NOT NULL DEFAULT '',
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_customer_status` (`customer_id`,`handle_status`)
) ENGINE=InnoDB AUTO_INCREMENT=905204 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='报修工单';

CREATE TABLE `school_research_output` (
  `id` int unsigned NOT NULL AUTO_INCREMENT,
  `customer_id` int unsigned NOT NULL,
  `owner_id` int unsigned NOT NULL DEFAULT '0',
  `output_type` varchar(32) NOT NULL COMMENT 'PAPER/PATENT/AWARD',
  `title` varchar(200) NOT NULL,
  `publish_date` date DEFAULT NULL,
  `level` varchar(32) NOT NULL DEFAULT '',
  `remark` varchar(255) NOT NULL DEFAULT '',
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_customer_owner` (`customer_id`,`owner_id`)
) ENGINE=InnoDB AUTO_INCREMENT=906104 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='科研成果';

CREATE TABLE `school_research_project` (
  `id` int unsigned NOT NULL AUTO_INCREMENT,
  `customer_id` int unsigned NOT NULL,
  `owner_id` int unsigned NOT NULL DEFAULT '0',
  `project_name` varchar(200) NOT NULL,
  `project_type` varchar(32) NOT NULL DEFAULT 'RESEARCH',
  `level` varchar(32) NOT NULL DEFAULT '',
  `fund_amount` decimal(12,2) NOT NULL DEFAULT '0.00',
  `start_date` date DEFAULT NULL,
  `end_date` date DEFAULT NULL,
  `stream_status` varchar(20) NOT NULL DEFAULT 'ONGOING' COMMENT 'APPLY/ONGOING/DONE',
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_customer_owner` (`customer_id`,`owner_id`)
) ENGINE=InnoDB AUTO_INCREMENT=906004 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='科研项目（大学）';

CREATE TABLE `school_schedule` (
  `id` int unsigned NOT NULL AUTO_INCREMENT,
  `customer_id` int unsigned NOT NULL,
  `term_id` int unsigned NOT NULL,
  `course_id` int unsigned NOT NULL,
  `teacher_id` int unsigned NOT NULL,
  `class_org_id` int unsigned NOT NULL DEFAULT '0' COMMENT '班级课表粒度：school_org.id',
  `room` varchar(64) NOT NULL DEFAULT '' COMMENT '教室',
  `weekday` tinyint NOT NULL COMMENT '1-7',
  `period_id` int unsigned NOT NULL,
  `week_mask` varchar(32) NOT NULL DEFAULT 'ALL' COMMENT 'ALL / ODD / EVEN / 1-16 或逗号周列表',
  `start_week` int NOT NULL DEFAULT '1',
  `end_week` int NOT NULL DEFAULT '20',
  `status` tinyint(1) NOT NULL DEFAULT '1',
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_term_class` (`customer_id`,`term_id`,`class_org_id`,`weekday`,`period_id`),
  KEY `idx_teacher` (`teacher_id`,`term_id`,`weekday`,`period_id`),
  KEY `idx_room` (`customer_id`,`term_id`,`room`,`weekday`,`period_id`)
) ENGINE=InnoDB AUTO_INCREMENT=900904 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='课程安排：班级粒度排课';

CREATE TABLE `school_schedule_change` (
  `id` int unsigned NOT NULL AUTO_INCREMENT,
  `schedule_id` int unsigned NOT NULL,
  `change_type` varchar(32) NOT NULL COMMENT 'SWAP/CANCEL/ADD/UPDATE/DELETE',
  `before_json` json DEFAULT NULL COMMENT '变更前快照',
  `after_json` json DEFAULT NULL COMMENT '变更后快照',
  `reason` varchar(255) NOT NULL DEFAULT '',
  `operator_id` int unsigned NOT NULL,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_schedule` (`schedule_id`,`created_at`)
) ENGINE=InnoDB AUTO_INCREMENT=11 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='调课记录：只增不改';

CREATE TABLE `school_schedule_person` (
  `id` int unsigned NOT NULL AUTO_INCREMENT,
  `schedule_id` int unsigned NOT NULL,
  `user_id` int unsigned NOT NULL COMMENT '走班选课的个人课表粒度',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_schedule_user` (`schedule_id`,`user_id`),
  KEY `idx_schedule` (`schedule_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='个人课表关联：大学走班制启用';

CREATE TABLE `school_score` (
  `id` int unsigned NOT NULL AUTO_INCREMENT,
  `customer_id` int unsigned NOT NULL,
  `term_id` int unsigned NOT NULL,
  `student_id` int unsigned NOT NULL,
  `course_id` int unsigned NOT NULL,
  `exam_id` int unsigned NOT NULL DEFAULT '0',
  `exam_type` varchar(32) NOT NULL DEFAULT 'FINAL',
  `score` decimal(5,2) DEFAULT NULL,
  `credit` decimal(4,1) NOT NULL DEFAULT '0.0',
  `teacher_id` int unsigned NOT NULL DEFAULT '0',
  `stream_status` varchar(20) NOT NULL DEFAULT 'DRAFT' COMMENT 'DRAFT/SUBMITTED/APPROVED',
  `remark` varchar(255) NOT NULL DEFAULT '',
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_term_student_course_exam` (`customer_id`,`term_id`,`student_id`,`course_id`,`exam_id`),
  KEY `idx_teacher` (`customer_id`,`term_id`,`teacher_id`)
) ENGINE=InnoDB AUTO_INCREMENT=901408 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='成绩：录入-提交-审核状态机';

CREATE TABLE `school_teaching_research` (
  `id` int unsigned NOT NULL AUTO_INCREMENT,
  `customer_id` int unsigned NOT NULL,
  `org_id` int unsigned NOT NULL DEFAULT '0',
  `owner_id` int unsigned NOT NULL DEFAULT '0',
  `activity_title` varchar(200) NOT NULL,
  `activity_date` date DEFAULT NULL,
  `content_md` text,
  `stream_status` varchar(20) NOT NULL DEFAULT 'DONE',
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_customer_org` (`customer_id`,`org_id`)
) ENGINE=InnoDB AUTO_INCREMENT=906203 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='教研活动（中学）';

CREATE TABLE `school_term` (
  `id` int unsigned NOT NULL AUTO_INCREMENT,
  `customer_id` int unsigned NOT NULL,
  `term_name` varchar(64) NOT NULL COMMENT '如 2026-2027 学年第一学期',
  `start_date` date NOT NULL,
  `end_date` date NOT NULL,
  `status` tinyint(1) NOT NULL DEFAULT '1' COMMENT '1 当前启用',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_customer_term` (`customer_id`,`term_name`)
) ENGINE=InnoDB AUTO_INCREMENT=900202 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='学期';

CREATE TABLE `school_visitor` (
  `id` int unsigned NOT NULL AUTO_INCREMENT,
  `customer_id` int unsigned NOT NULL,
  `visitor_name` varchar(80) NOT NULL,
  `visitor_phone` varchar(32) NOT NULL DEFAULT '',
  `visit_user_id` int unsigned NOT NULL DEFAULT '0',
  `visit_date` datetime DEFAULT NULL,
  `leave_date` datetime DEFAULT NULL,
  `stream_status` varchar(20) NOT NULL DEFAULT 'VISITING' COMMENT 'VISITING/LEFT',
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_customer_status` (`customer_id`,`stream_status`)
) ENGINE=InnoDB AUTO_INCREMENT=907004 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='访客';


-- ===== 数据 =====

-- school_course_selection
INSERT INTO `school_course_selection` (`id,customer_id,term_id,student_id,course_id,selection_type,stream_status,created_at`) VALUES (1,1,8,35,7,'COURSE','SELECTED','2026-12-04 10:19:45');
INSERT INTO `school_course_selection` (`id,customer_id,term_id,student_id,course_id,selection_type,stream_status,created_at`) VALUES (2,1,8,325,7,'COURSE','SELECTED','2026-12-04 10:19:45');

-- school_feature
INSERT INTO `school_feature` (`id,customer_id,feature_key,enabled_flag,config_json`) VALUES (1,1,'org.college',1,NULL);
INSERT INTO `school_feature` (`id,customer_id,feature_key,enabled_flag,config_json`) VALUES (2,1,'org.major',1,NULL);
INSERT INTO `school_feature` (`id,customer_id,feature_key,enabled_flag,config_json`) VALUES (3,1,'org.grade',1,NULL);
INSERT INTO `school_feature` (`id,customer_id,feature_key,enabled_flag,config_json`) VALUES (4,1,'org.class',1,NULL);
INSERT INTO `school_feature` (`id,customer_id,feature_key,enabled_flag,config_json`) VALUES (5,1,'schedule.by_person',1,NULL);
INSERT INTO `school_feature` (`id,customer_id,feature_key,enabled_flag,config_json`) VALUES (6,1,'schedule.by_class',0,NULL);
INSERT INTO `school_feature` (`id,customer_id,feature_key,enabled_flag,config_json`) VALUES (7,1,'notice.read_receipt',1,NULL);
INSERT INTO `school_feature` (`id,customer_id,feature_key,enabled_flag,config_json`) VALUES (71,1,'academic.credit',0,NULL);
INSERT INTO `school_feature` (`id,customer_id,feature_key,enabled_flag,config_json`) VALUES (72,1,'academic.course_select',0,NULL);
INSERT INTO `school_feature` (`id,customer_id,feature_key,enabled_flag,config_json`) VALUES (73,1,'academic.subject_select',1,NULL);
INSERT INTO `school_feature` (`id,customer_id,feature_key,enabled_flag,config_json`) VALUES (74,1,'eval.comprehensive',1,NULL);
INSERT INTO `school_feature` (`id,customer_id,feature_key,enabled_flag,config_json`) VALUES (75,1,'mentor.thesis',0,NULL);
INSERT INTO `school_feature` (`id,customer_id,feature_key,enabled_flag,config_json`) VALUES (76,1,'mentor.head_teacher',1,NULL);
INSERT INTO `school_feature` (`id,customer_id,feature_key,enabled_flag,config_json`) VALUES (77,1,'parent.portal',1,NULL);
INSERT INTO `school_feature` (`id,customer_id,feature_key,enabled_flag,config_json`) VALUES (78,1,'analytics.employment',0,NULL);
INSERT INTO `school_feature` (`id,customer_id,feature_key,enabled_flag,config_json`) VALUES (79,1,'analytics.exam',1,NULL);

-- school_profile
INSERT INTO `school_profile` (`id,customer_id,school_code,school_name,school_type,education_system,term_type,week_start,principal_user_id,status,remark,created_at,updated_at`) VALUES (1,1,'SCHOOL-1-platform','平台运营方','middle',3,'semester',1,0,1,'','2026-12-03 14:49:36','2026-12-04 11:27:22');
