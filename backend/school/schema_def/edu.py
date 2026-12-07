"""D02 教务域表定义。

覆盖：学年学期、教学计划、课程、班级、班级课程、排课、调代课、考务、成绩、
教材、工作量、听课评课、课程评价、学籍选课、学分台账、培养方案、毕业审核。
"""
from __future__ import annotations

from ..core.meta import Index, build_table

_TABLES = [
    build_table(
        "edu_term",
        "学年学期",
        "academic",
        """
        term_code VARCHAR(64) NOT NULL '学期编码，如 2026-2027-1'
        term_name VARCHAR(128) NOT NULL '学期名称'
        academic_year VARCHAR(32) NOT NULL '学年，如 2026-2027'
        term_seq INT NOT NULL DEFAULT 1 '学期序号'
        start_date DATE NOT NULL '开始日期'
        end_date DATE NOT NULL '结束日期'
        total_weeks INT NOT NULL DEFAULT 20 '教学周数'
        status VARCHAR(32) NOT NULL DEFAULT 'PLANNED' 'PLANNED 计划中 / ACTIVE 进行中 / CLOSED 已结束'
        is_current TINYINT(1) NOT NULL DEFAULT 0 '是否当前学期'
        """,
        unique_keys=[["customer_id", "term_code"]],
    ),
    build_table(
        "edu_plan",
        "教学计划",
        "academic",
        """
        plan_code VARCHAR(64) NOT NULL '计划编号'
        plan_name VARCHAR(128) NOT NULL '计划名称'
        term_id BIGINT UNSIGNED NOT NULL '学期 ID'
        org_id_ref BIGINT UNSIGNED NOT NULL DEFAULT 0 '适用组织（院系/年级）'
        stage VARCHAR(32) NOT NULL DEFAULT '' '适用学段'
        total_hours INT NOT NULL DEFAULT 0 '总学时'
        total_credit DECIMAL(6,2) NOT NULL DEFAULT 0 '总学分'
        plan_type VARCHAR(32) NOT NULL DEFAULT 'COURSE' 'COURSE 课程计划 / PROGRAM 培养方案 / UNDERGRADUATE 本科'
        status VARCHAR(32) NOT NULL DEFAULT 'DRAFT' 'DRAFT 草稿 / PUBLISHED 已发布'
        """,
        unique_keys=[["customer_id", "plan_code"]],
    ),
    build_table(
        "edu_course",
        "课程档案",
        "academic",
        """
        course_code VARCHAR(64) NOT NULL '课程编号'
        course_name VARCHAR(128) NOT NULL '课程名称'
        org_id_ref BIGINT UNSIGNED NOT NULL DEFAULT 0 '开课单位'
        course_type VARCHAR(32) NOT NULL DEFAULT 'REQUIRED' 'REQUIRED 必修 / ELECTIVE 选修 / PUBLIC 公共课 / PRACTICE 实践课'
        credit DECIMAL(6,2) NOT NULL DEFAULT 0 '学分，大学使用，中学为 0'
        total_hours INT NOT NULL DEFAULT 0 '总学时'
        theory_hours INT NOT NULL DEFAULT 0 '理论学时'
        practice_hours INT NOT NULL DEFAULT 0 '实践学时'
        teacher_id INT UNSIGNED NOT NULL DEFAULT 0 '主讲教师 user_id'
        stage VARCHAR(32) NOT NULL DEFAULT '' '适用学段'
        nature VARCHAR(32) NOT NULL DEFAULT '' '课程性质'
        assessment_type VARCHAR(32) NOT NULL DEFAULT 'EXAM' 'EXAM 考试 / ASSESSMENT 考查 / THESIS 论文'
        status VARCHAR(32) NOT NULL DEFAULT 'ACTIVE' 'ACTIVE 启用 / STOPPED 停用'
        """,
        indexes=[
            Index("idx_course_org", ["org_id_ref", "status"]),
            Index("idx_course_name", ["course_name"]),
        ],
        unique_keys=[["customer_id", "course_code"]],
    ),
    build_table(
        "edu_class",
        "班级档案",
        "academic",
        """
        class_code VARCHAR(64) NOT NULL '班级编码'
        class_name VARCHAR(128) NOT NULL '班级名称'
        org_id_ref BIGINT UNSIGNED NOT NULL DEFAULT 0 '所属组织'
        stage VARCHAR(32) NOT NULL DEFAULT '' '所属学段'
        grade_name VARCHAR(64) NOT NULL DEFAULT '' '年级名称'
        homeroom_teacher_id INT UNSIGNED NOT NULL DEFAULT 0 '班主任 user_id，中学使用'
        assistant_teacher_id INT UNSIGNED NOT NULL DEFAULT 0 '副班主任 user_id'
        student_count INT NOT NULL DEFAULT 0 '学生人数'
        counselor_id INT UNSIGNED NOT NULL DEFAULT 0 '辅导员 user_id'
        is_dormitory TINYINT(1) NOT NULL DEFAULT 0 '是否住宿班'
        status VARCHAR(32) NOT NULL DEFAULT 'ACTIVE' 'ACTIVE 在办 / GRADUATED 已毕业 / CLOSED 已撤销'
        """,
        indexes=[Index("idx_class_org", ["org_id_ref", "status"])],
        unique_keys=[["customer_id", "class_code"]],
    ),
    build_table(
        "edu_class_course",
        "班级开课计划（班级-课程-教师）",
        "academic",
        """
        class_id BIGINT UNSIGNED NOT NULL '班级 ID'
        course_id BIGINT UNSIGNED NOT NULL '课程 ID'
        term_id BIGINT UNSIGNED NOT NULL '学期 ID'
        teacher_id INT UNSIGNED NOT NULL DEFAULT 0 '任课教师'
        weekly_hours INT NOT NULL DEFAULT 0 '周学时'
        course_hours INT NOT NULL DEFAULT 0 '总课时'
        credit DECIMAL(6,2) NOT NULL DEFAULT 0 '学分'
        class_type VARCHAR(32) NOT NULL DEFAULT 'REGULAR' 'REGULAR 普通班 / ELECTIVE 选修班'
        status VARCHAR(32) NOT NULL DEFAULT 'ACTIVE' 'ACTIVE 开课中 / CLOSED 已结课'
        """,
        indexes=[
            Index("idx_cc_class", ["class_id", "term_id"]),
            Index("idx_cc_teacher", ["teacher_id", "term_id"]),
            Index("idx_cc_course", ["course_id"]),
        ],
        unique_keys=[["class_id", "course_id", "term_id"]],
    ),
    build_table(
        "edu_period",
        "节次定义",
        "academic",
        """
        term_id BIGINT UNSIGNED NOT NULL '学期 ID'
        period_seq INT NOT NULL '节次序号'
        period_name VARCHAR(64) NOT NULL '节次名称，如 第1节'
        start_time TIME NOT NULL '开始时间'
        end_time TIME NOT NULL '结束时间'
        is_afternoon TINYINT(1) NOT NULL DEFAULT 0 '是否下午节次'
        """,
        unique_keys=[["term_id", "period_seq"]],
    ),
    build_table(
        "edu_schedule",
        "课表",
        "academic",
        """
        class_course_id BIGINT UNSIGNED NOT NULL '班级开课计划 ID'
        term_id BIGINT UNSIGNED NOT NULL '学期 ID'
        space_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '上课空间 spc_space.id'
        period_seq INT NOT NULL '节次序号'
        weekday INT NOT NULL '星期：1 周一 至 7 周日'
        week_start INT NOT NULL DEFAULT 1 '起始教学周'
        week_end INT NOT NULL DEFAULT 1 '结束教学周'
        single_week TINYINT(1) NOT NULL DEFAULT 0 '是否单周'
        teacher_id INT UNSIGNED NOT NULL DEFAULT 0 '任课教师'
        course_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '课程 ID'
        class_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '班级 ID'
        status VARCHAR(32) NOT NULL DEFAULT 'NORMAL' 'NORMAL 正常 / SUSPENDED 停课 / MOVED 调课'
        """,
        indexes=[
            Index("idx_sched_class", ["class_id", "term_id", "weekday"]),
            Index("idx_sched_teacher", ["teacher_id", "term_id", "weekday"]),
            Index("idx_sched_space", ["space_id", "term_id", "weekday"]),
        ],
    ),
    build_table(
        "edu_schedule_change",
        "调课记录",
        "academic",
        """
        schedule_id BIGINT UNSIGNED NOT NULL '原课表 ID'
        change_type VARCHAR(32) NOT NULL 'SWAP 调课 / MOVE 改空间 / CANCEL 停课 / MAKEUP 补课'
        target_schedule_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '目标课表 ID（调课时互换）'
        origin_period_seq INT NOT NULL DEFAULT 0 '原节次'
        origin_weekday INT NOT NULL DEFAULT 0 '原星期'
        target_period_seq INT NOT NULL DEFAULT 0 '新节次'
        target_weekday INT NOT NULL DEFAULT 0 '新星期'
        target_space_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '新空间'
        apply_user_id INT UNSIGNED NOT NULL '操作人'
        change_reason VARCHAR(500) NOT NULL DEFAULT '' '调课原因'
        change_date DATE NOT NULL '调课日期'
        """,
        indexes=[Index("idx_schg_sched", ["schedule_id"])],
    ),
    build_table(
        "edu_substitution",
        "代课记录",
        "academic",
        """
        schedule_id BIGINT UNSIGNED NOT NULL '课表 ID'
        substitute_teacher_id INT UNSIGNED NOT NULL '代课教师'
        original_teacher_id INT UNSIGNED NOT NULL DEFAULT 0 '原任课教师'
        sub_date DATE NOT NULL '代课日期'
        sub_reason VARCHAR(500) NOT NULL DEFAULT '' '代课原因'
        confirm_status VARCHAR(32) NOT NULL DEFAULT 'PENDING' 'PENDING 待确认 / CONFIRMED 已确认 / REJECTED 已拒绝'
        """,
        indexes=[Index("idx_sub_sched", ["schedule_id"])],
    ),
    build_table(
        "edu_exam_plan",
        "考试计划",
        "academic",
        """
        exam_code VARCHAR(64) NOT NULL '考试编号'
        exam_name VARCHAR(128) NOT NULL '考试名称'
        term_id BIGINT UNSIGNED NOT NULL '学期 ID'
        exam_type VARCHAR(32) NOT NULL DEFAULT 'MIDTERM' 'MIDTERM 期中 / FINAL 期末 / QUIZ 随堂 / PRACTICE 实践考核'
        exam_date DATE NOT NULL '考试日期'
        start_time TIME NOT NULL '开始时间'
        end_time TIME NOT NULL '结束时间'
        duration INT NOT NULL DEFAULT 90 '考试时长（分钟）'
        total_score DECIMAL(6,2) NOT NULL DEFAULT 100 '满分'
        pass_score DECIMAL(6,2) NOT NULL DEFAULT 60 '及格分'
        org_id_ref BIGINT UNSIGNED NOT NULL DEFAULT 0 '适用组织'
        status VARCHAR(32) NOT NULL DEFAULT 'PLANNED' 'PLANNED 计划中 / PUBLISHED 已发布'
        """,
        unique_keys=[["customer_id", "exam_code"]],
    ),
    build_table(
        "edu_exam_room",
        "考场安排",
        "academic",
        """
        exam_plan_id BIGINT UNSIGNED NOT NULL '考试计划 ID'
        space_id BIGINT UNSIGNED NOT NULL '考场空间'
        exam_date DATE NOT NULL '考试日期'
        invigilator_id INT UNSIGNED NOT NULL DEFAULT 0 '监考人'
        seat_count INT NOT NULL DEFAULT 0 '座位数'
        status VARCHAR(32) NOT NULL DEFAULT 'PLANNED' 'PLANNED 已排 / CONFIRMED 已确认'
        """,
        indexes=[Index("idx_exroom_plan", ["exam_plan_id"])],
    ),
    build_table(
        "edu_exam_arrange",
        "考生名单",
        "academic",
        """
        exam_plan_id BIGINT UNSIGNED NOT NULL '考试计划 ID'
        exam_room_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '考场 ID'
        student_id BIGINT UNSIGNED NOT NULL '学生 ID'
        class_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '班级 ID'
        seat_no INT NOT NULL DEFAULT 0 '座位号'
        absent_reason VARCHAR(255) NOT NULL DEFAULT '' '缺考原因'
        status VARCHAR(32) NOT NULL DEFAULT 'NORMAL' 'NORMAL 正常 / ABSENT 缺考'
        """,
        indexes=[
            Index("idx_exarr_plan", ["exam_plan_id"]),
            Index("idx_exarr_student", ["student_id"]),
        ],
        unique_keys=[["exam_plan_id", "student_id"]],
    ),
    build_table(
        "edu_score",
        "成绩总表",
        "academic",
        """
        class_course_id BIGINT UNSIGNED NOT NULL '班级开课计划 ID'
        student_id BIGINT UNSIGNED NOT NULL '学生 ID'
        term_id BIGINT UNSIGNED NOT NULL '学期 ID'
        course_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '课程 ID'
        class_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '班级 ID'
        total_score DECIMAL(6,2) NOT NULL DEFAULT 0 '总评成绩'
        credit DECIMAL(6,2) NOT NULL DEFAULT 0 '学分'
        grade_point DECIMAL(4,2) NOT NULL DEFAULT 0 '绩点'
        status VARCHAR(32) NOT NULL DEFAULT 'DRAFT' 'DRAFT 草稿 / SUBMITTED 已提交 / APPROVED 已审核 / PUBLISHED 已发布'
        recorder_id INT UNSIGNED NOT NULL DEFAULT 0 '录入人'
        audit_user_id INT UNSIGNED NOT NULL DEFAULT 0 '审核人'
        audit_time DATETIME NULL '审核时间'
        """,
        indexes=[
            Index("idx_score_cc", ["class_course_id"]),
            Index("idx_score_student", ["student_id", "term_id"]),
        ],
        unique_keys=[["class_course_id", "student_id"]],
    ),
    build_table(
        "edu_score_item",
        "成绩分项",
        "academic",
        """
        score_id BIGINT UNSIGNED NOT NULL '成绩 ID'
        item_name VARCHAR(64) NOT NULL '分项名称，如 平时成绩'
        item_score DECIMAL(6,2) NOT NULL DEFAULT 0 '分项得分'
        item_weight DECIMAL(5,2) NOT NULL DEFAULT 0 '分项权重（百分比）'
        item_seq INT NOT NULL DEFAULT 1 '显示顺序'
        """,
        indexes=[Index("idx_scoreitem_score", ["score_id"])],
    ),
    build_table(
        "edu_score_rule",
        "成绩核算规则",
        "academic",
        """
        rule_name VARCHAR(128) NOT NULL '规则名称'
        org_id_ref BIGINT UNSIGNED NOT NULL DEFAULT 0 '适用组织'
        stage VARCHAR(32) NOT NULL DEFAULT '' '适用学段'
        item_config JSON NULL '分项构成配置：名称、权重、缺考策略'
        pass_line DECIMAL(6,2) NOT NULL DEFAULT 60 '及格线'
        absence_policy VARCHAR(32) NOT NULL DEFAULT 'ZERO' 'ZERO 计零分 / EXEMPT 免修 / NO_SCORE 不计分'
        status VARCHAR(32) NOT NULL DEFAULT 'ACTIVE' 'ACTIVE 启用 / STOPPED 停用'
        """,
    ),
    build_table(
        "edu_textbook",
        "教材教辅",
        "academic",
        """
        isbn VARCHAR(64) NOT NULL DEFAULT '' 'ISBN'
        book_name VARCHAR(255) NOT NULL '书名'
        author VARCHAR(128) NOT NULL DEFAULT '' '作者'
        publisher VARCHAR(128) NOT NULL DEFAULT '' '出版社'
        price DECIMAL(10,2) NOT NULL DEFAULT 0 '单价'
        course_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '关联课程'
        class_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '适用班级'
        order_qty INT NOT NULL DEFAULT 0 '征订数量'
        status VARCHAR(32) NOT NULL DEFAULT 'PLANNED' 'PLANNED 征订中 / ORDERED 已下单 / DELIVERED 已发放'
        """,
        indexes=[Index("idx_textbook_course", ["course_id"])],
    ),
    build_table(
        "edu_workload",
        "教学工作量",
        "academic",
        """
        teacher_id INT UNSIGNED NOT NULL '教师'
        term_id BIGINT UNSIGNED NOT NULL '学期 ID'
        workload_type VARCHAR(32) NOT NULL DEFAULT 'TEACHING' 'TEACHING 授课 / TUTOR 辅导 / GRADING 阅卷 / RESEARCH 科研 / SOCIAL 社会服务 / OTHER 其他'
        course_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '课程 ID'
        class_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '班级 ID'
        class_count INT NOT NULL DEFAULT 0 '班级数'
        student_count INT NOT NULL DEFAULT 0 '学生数'
        workload DECIMAL(10,2) NOT NULL DEFAULT 0 '折算工作量'
        audit_status VARCHAR(32) NOT NULL DEFAULT 'DRAFT' 'DRAFT 草稿 / SUBMITTED 已提交 / APPROVED 已审核'
        """,
        indexes=[
            Index("idx_workload_teacher", ["teacher_id", "term_id"]),
        ],
    ),
    build_table(
        "edu_lesson_visit",
        "听课评课",
        "academic",
        """
        schedule_id BIGINT UNSIGNED NOT NULL '课表 ID'
        visit_teacher_id INT UNSIGNED NOT NULL '听课人'
        visited_teacher_id INT UNSIGNED NOT NULL DEFAULT 0 '被听课教师'
        visit_date DATE NOT NULL '听课日期'
        visit_period_seq INT NOT NULL DEFAULT 0 '节次'
        rating_score DECIMAL(5,2) NOT NULL DEFAULT 0 '评分'
        comment_text VARCHAR(2000) NOT NULL DEFAULT '' '评课意见'
        status VARCHAR(32) NOT NULL DEFAULT 'DRAFT' 'DRAFT 草稿 / SUBMITTED 已提交'
        """,
        indexes=[Index("idx_visit_sched", ["schedule_id"])],
    ),
    build_table(
        "edu_course_eval",
        "课程评价",
        "academic",
        """
        class_course_id BIGINT UNSIGNED NOT NULL '班级开课计划 ID'
        student_id BIGINT UNSIGNED NOT NULL '评价学生'
        term_id BIGINT UNSIGNED NOT NULL '学期 ID'
        teaching_score DECIMAL(5,2) NOT NULL DEFAULT 0 '教学评分'
        content_score DECIMAL(5,2) NOT NULL DEFAULT 0 '内容评分'
        attitude_score DECIMAL(5,2) NOT NULL DEFAULT 0 '态度评分'
        total_score DECIMAL(5,2) NOT NULL DEFAULT 0 '综合评分'
        comment_text VARCHAR(1000) NOT NULL DEFAULT '' '评语'
        is_anonymous TINYINT(1) NOT NULL DEFAULT 1 '是否匿名'
        """,
        unique_keys=[["class_course_id", "student_id"]],
    ),
    build_table(
        "edu_enrollment",
        "选课记录",
        "academic",
        """
        student_id BIGINT UNSIGNED NOT NULL '学生 ID'
        class_course_id BIGINT UNSIGNED NOT NULL '班级开课计划 ID'
        term_id BIGINT UNSIGNED NOT NULL '学期 ID'
        enroll_type VARCHAR(32) NOT NULL DEFAULT 'CHOOSE' 'CHOOSE 自主选课 / ASSIGN 预置分班'
        score DECIMAL(6,2) NOT NULL DEFAULT 0 '选课成绩（用于平行班录取）'
        status VARCHAR(32) NOT NULL DEFAULT 'ENROLLED' 'ENROLLED 已选 / WAITING 候补 / DROPPED 退选'
        enroll_time DATETIME NULL '选课时间'
        """,
        indexes=[
            Index("idx_enroll_student", ["student_id", "term_id"]),
            Index("idx_enroll_cc", ["class_course_id"]),
        ],
        unique_keys=[["student_id", "class_course_id"]],
    ),
    build_table(
        "edu_credit_ledger",
        "学分台账",
        "academic",
        """
        student_id BIGINT UNSIGNED NOT NULL '学生 ID'
        term_id BIGINT UNSIGNED NOT NULL '学期 ID'
        course_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '课程 ID'
        credit DECIMAL(6,2) NOT NULL DEFAULT 0 '获得学分'
        grade_point DECIMAL(4,2) NOT NULL DEFAULT 0 '获得绩点'
        earned_flag TINYINT(1) NOT NULL DEFAULT 1 '是否已取得'
        source_type VARCHAR(32) NOT NULL DEFAULT 'COURSE' 'COURSE 课程 / TRANSFER 转入 / EXAM 考试 / OTHER 其他'
        """,
        indexes=[Index("idx_credit_student", ["student_id", "term_id"])],
    ),
    build_table(
        "edu_program",
        "培养方案",
        "academic",
        """
        program_code VARCHAR(64) NOT NULL '方案编码'
        program_name VARCHAR(128) NOT NULL '方案名称'
        stage VARCHAR(32) NOT NULL DEFAULT '' '适用学段'
        org_id_ref BIGINT UNSIGNED NOT NULL DEFAULT 0 '适用组织'
        major_code VARCHAR(64) NOT NULL DEFAULT '' '专业编码'
        total_credit DECIMAL(8,2) NOT NULL DEFAULT 0 '总学分'
        course_config JSON NULL '课程模块构成'
        effective_date DATE NULL '生效日期'
        status VARCHAR(32) NOT NULL DEFAULT 'ACTIVE' 'ACTIVE 生效 / ARCHIVED 归档'
        """,
        unique_keys=[["customer_id", "program_code"]],
    ),
    build_table(
        "edu_graduation_check",
        "毕业资格审核",
        "academic",
        """
        student_id BIGINT UNSIGNED NOT NULL '学生 ID'
        program_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '培养方案 ID'
        required_credit DECIMAL(8,2) NOT NULL DEFAULT 0 '应得学分'
        earned_credit DECIMAL(8,2) NOT NULL DEFAULT 0 '实得学分'
        required_course_count INT NOT NULL DEFAULT 0 '应修课程数'
        earned_course_count INT NOT NULL DEFAULT 0 '已修课程数'
        fail_count INT NOT NULL DEFAULT 0 '不及格门数'
        check_status VARCHAR(32) NOT NULL DEFAULT 'PENDING' 'PENDING 待审 / PASS 通过 / FAIL 未通过'
        check_user_id INT UNSIGNED NOT NULL DEFAULT 0 '审核人'
        check_time DATETIME NULL '审核时间'
        check_opinion VARCHAR(500) NOT NULL DEFAULT '' '审核意见'
        """,
        indexes=[Index("idx_grad_student", ["student_id"])],
    ),
]

TABLES = _TABLES
