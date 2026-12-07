"""D04 科研就业、D05 招生、D06 人事域表定义。"""
from __future__ import annotations

from ..core.meta import Index, build_table

_TABLES = [
    # ---------------- D04 科研就业 ----------------
    build_table(
        "res_project",
        "科研项目",
        "research",
        """
        project_code VARCHAR(64) NOT NULL '项目编号'
        project_name VARCHAR(255) NOT NULL '项目名称'
        project_type VARCHAR(32) NOT NULL DEFAULT 'NATIONAL' 'NATIONAL 国家级 / PROVINCIAL 省部级 / MUNICIPAL 市厅级 / SCHOOL 校级 / HORIZONTAL 横向'
        leader_id INT UNSIGNED NOT NULL DEFAULT 0 '项目负责人'
        org_id_ref BIGINT UNSIGNED NOT NULL DEFAULT 0 '承担单位'
        member_ids VARCHAR(1000) NOT NULL DEFAULT '' '参与人 user_id 列表'
        start_date DATE NOT NULL '开始日期'
        end_date DATE NOT NULL '结束日期'
        total_amount DECIMAL(14,2) NOT NULL DEFAULT 0 '项目经费'
        status VARCHAR(32) NOT NULL DEFAULT 'PREPARING' 'PREPARING 申报中 / RUNNING 在研 / FINISHED 已结题 / TERMINATED 已终止'
        """,
        unique_keys=[["customer_id", "project_code"]],
    ),
    build_table(
        "res_fund",
        "科研经费",
        "research",
        """
        project_id BIGINT UNSIGNED NOT NULL '项目 ID'
        fund_type VARCHAR(32) NOT NULL 'GRANT 拨款 / INCOME 到账 / EXPENSE 支出 / ADJUST 调整'
        amount DECIMAL(14,2) NOT NULL DEFAULT 0 '金额'
        fund_date DATE NOT NULL '发生日期'
        voucher_no VARCHAR(64) NOT NULL DEFAULT '' '凭证号'
        handler_id INT UNSIGNED NOT NULL DEFAULT 0 '经办人'
        """,
        indexes=[Index("idx_fund_project", ["project_id"])],
    ),
    build_table(
        "res_expense",
        "科研经费支出明细",
        "research",
        """
        project_id BIGINT UNSIGNED NOT NULL '项目 ID'
        expense_type VARCHAR(32) NOT NULL 'EQUIP 设备 / MATERIAL 材料 / TRAVEL 差旅 / LABOR 劳务 / PUBLISH 出版 / OTHER 其他'
        amount DECIMAL(14,2) NOT NULL DEFAULT 0 '支出金额'
        expense_date DATE NOT NULL '支出日期'
        voucher_no VARCHAR(64) NOT NULL DEFAULT '' '凭证号'
        auditor_id INT UNSIGNED NOT NULL DEFAULT 0 '审核人'
        status VARCHAR(32) NOT NULL DEFAULT 'PENDING' 'PENDING 待审 / APPROVED 已通过 / REJECTED 已驳回'
        """,
        indexes=[Index("idx_expense_project", ["project_id"])],
    ),
    build_table(
        "res_achievement",
        "科研成果",
        "research",
        """
        achievement_name VARCHAR(255) NOT NULL '成果名称'
        achievement_type VARCHAR(32) NOT NULL 'PAPER 论文 / PATENT 专利 / AWARD 获奖 / BOOK 著作 / STANDARD 标准 / SOFT 软著 / OTHER 其他'
        project_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '关联项目'
        first_author_id INT UNSIGNED NOT NULL DEFAULT 0 '第一作者'
        author_ids VARCHAR(1000) NOT NULL DEFAULT '' '全部作者'
        publish_date DATE NOT NULL '发表日期'
        journal_name VARCHAR(255) NOT NULL DEFAULT '' '期刊或出版社'
        level_name VARCHAR(32) NOT NULL DEFAULT '' '级别'
        status VARCHAR(32) NOT NULL DEFAULT 'CONFIRMED' 'DRAFT 草稿 / SUBMITTED 已提交 / CONFIRMED 已认定'
        """,
        indexes=[Index("idx_ach_project", ["project_id"])],
    ),
    build_table(
        "res_lab",
        "实验室与科研平台",
        "research",
        """
        lab_code VARCHAR(64) NOT NULL '平台编码'
        lab_name VARCHAR(128) NOT NULL '平台名称'
        lab_type VARCHAR(32) NOT NULL 'LAB 实验室 / CENTER 研究中心 / BASE 基地 / PLATFORM 平台'
        space_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '所在空间'
        org_id_ref BIGINT UNSIGNED NOT NULL DEFAULT 0 '依托单位'
        director_id INT UNSIGNED NOT NULL DEFAULT 0 '负责人'
        open_flag TINYINT(1) NOT NULL DEFAULT 1 '是否开放共享'
        equipment_count INT NOT NULL DEFAULT 0 '设备数量'
        status VARCHAR(32) NOT NULL DEFAULT 'ACTIVE' 'ACTIVE 开放 / CLOSED 关闭'
        """,
        unique_keys=[["customer_id", "lab_code"]],
    ),
    build_table(
        "res_supervisor",
        "导师信息",
        "research",
        """
        teacher_id INT UNSIGNED NOT NULL '导师 teacher_id'
        org_id_ref BIGINT UNSIGNED NOT NULL DEFAULT 0 '所属单位'
        title VARCHAR(64) NOT NULL DEFAULT '' '职称'
        supervisor_type VARCHAR(32) NOT NULL 'MASTER 硕士生导师 / DOCTOR 博士生导师 / SENIOR 学术带头人'
        student_capacity INT NOT NULL DEFAULT 0 '可带学生数'
        current_count INT NOT NULL DEFAULT 0 '当前带生数'
        status VARCHAR(32) NOT NULL DEFAULT 'ACTIVE' 'ACTIVE 在岗 / PAUSED 暂停'
        """,
        unique_keys=[["customer_id", "teacher_id"]],
    ),
    build_table(
        "res_thesis_topic",
        "学位论文选题",
        "research",
        """
        topic_name VARCHAR(255) NOT NULL '选题名称'
        student_id BIGINT UNSIGNED NOT NULL '学生 ID'
        supervisor_id INT UNSIGNED NOT NULL DEFAULT 0 '导师'
        org_id_ref BIGINT UNSIGNED NOT NULL DEFAULT 0 '所属单位'
        topic_type VARCHAR(32) NOT NULL DEFAULT 'UNDERGRADUATE' 'UNDERGRADUATE 本科 / MASTER 硕士 / DOCTOR 博士'
        select_date DATE NOT NULL '选题日期'
        status VARCHAR(32) NOT NULL DEFAULT 'OPEN' 'OPEN 开放 / SELECTED 已选定 / LOCKED 已锁定'
        """,
        indexes=[Index("idx_topic_student", ["student_id"])],
    ),
    build_table(
        "res_defense",
        "论文答辩",
        "research",
        """
        topic_id BIGINT UNSIGNED NOT NULL '选题 ID'
        student_id BIGINT UNSIGNED NOT NULL '学生 ID'
        defense_date DATE NOT NULL '答辩日期'
        defense_place VARCHAR(255) NOT NULL DEFAULT '' '答辩地点'
        committee_ids VARCHAR(1000) NOT NULL DEFAULT '' '答辩委员'
        score DECIMAL(6,2) NOT NULL DEFAULT 0 '答辩成绩'
        opinion VARCHAR(1000) NOT NULL DEFAULT '' '评语'
        result VARCHAR(32) NOT NULL DEFAULT 'PENDING' 'PENDING 待答辩 / PASS 通过 / FAIL 未通过'
        """,
        indexes=[Index("idx_defense_topic", ["topic_id"])],
    ),
    # ---------------- 就业 ----------------
    build_table(
        "emp_intention",
        "就业意向",
        "research",
        """
        student_id BIGINT UNSIGNED NOT NULL '学生 ID'
        job_type VARCHAR(32) NOT NULL 'EMPLOY 就业 / GRADUATE 升学 / ABROAD 出国 / ENTREPRENEUR 自主创业 / UNDECIDED 待定'
        industry VARCHAR(128) NOT NULL DEFAULT '' '意向行业'
        position VARCHAR(128) NOT NULL DEFAULT '' '意向岗位'
        city VARCHAR(64) NOT NULL DEFAULT '' '意向城市'
        salary_expect DECIMAL(12,2) NOT NULL DEFAULT 0 '期望薪资'
        unit_name VARCHAR(255) NOT NULL DEFAULT '' '意向单位'
        update_date DATE NOT NULL '更新日期'
        """,
        indexes=[Index("idx_intention_student", ["student_id"])],
    ),
    build_table(
        "emp_employment",
        "就业去向登记",
        "research",
        """
        student_id BIGINT UNSIGNED NOT NULL '学生 ID'
        unit_name VARCHAR(255) NOT NULL '单位名称'
        unit_nature VARCHAR(32) NOT NULL DEFAULT 'OTHER' 'STATE 国企 / PRIVATE 民营 / FOREIGN 外企 / PUBLIC 机关事业 / SELF 个体 / OTHER 其他'
        unit_industry VARCHAR(128) NOT NULL DEFAULT '' '所属行业'
        unit_city VARCHAR(64) NOT NULL DEFAULT '' '工作城市'
        position VARCHAR(128) NOT NULL DEFAULT '' '岗位'
        employ_date DATE NOT NULL '就业日期'
        contract_type VARCHAR(32) NOT NULL DEFAULT 'LABOR' 'LABOR 劳动合同 / AGREEMENT 三方协议 / DISPATCH 劳务派遣 / OTHER 其他'
        salary DECIMAL(12,2) NOT NULL DEFAULT 0 '薪资'
        is_matched TINYINT(1) NOT NULL DEFAULT 0 '是否专业对口'
        """,
        indexes=[Index("idx_employ_student", ["student_id"])],
    ),
    build_table(
        "emp_recruit",
        "招聘信息",
        "research",
        """
        recruit_title VARCHAR(255) NOT NULL '招聘标题'
        unit_name VARCHAR(255) NOT NULL '单位名称'
        unit_nature VARCHAR(32) NOT NULL DEFAULT 'OTHER' '单位性质'
        industry VARCHAR(128) NOT NULL DEFAULT '' '所属行业'
        city VARCHAR(64) NOT NULL DEFAULT '' '工作城市'
        position_count INT NOT NULL DEFAULT 0 '招聘人数'
        job_description TEXT NULL '岗位描述'
        salary_range VARCHAR(128) NOT NULL DEFAULT '' '薪资范围'
        publish_date DATE NOT NULL '发布日期'
        expire_date DATE NULL '截止日期'
        contact_name VARCHAR(64) NOT NULL DEFAULT '' '联系人'
        contact_phone VARCHAR(32) NOT NULL DEFAULT '' '联系电话'
        status VARCHAR(32) NOT NULL DEFAULT 'PUBLISHED' 'DRAFT 草稿 / PUBLISHED 已发布 / CLOSED 已结束'
        """,
        indexes=[Index("idx_recruit_status", ["status", "publish_date"])],
    ),
    build_table(
        "emp_agreement",
        "三方协议",
        "research",
        """
        student_id BIGINT UNSIGNED NOT NULL '学生 ID'
        recruit_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '招聘信息 ID'
        unit_name VARCHAR(255) NOT NULL '单位名称'
        agreement_no VARCHAR(64) NOT NULL DEFAULT '' '协议编号'
        sign_date DATE NOT NULL '签订日期'
        status VARCHAR(32) NOT NULL DEFAULT 'PENDING' 'PENDING 待签 / SIGNED 已签 / TERMINATED 已解约 / ARCHIVED 已归档'
        """,
        indexes=[Index("idx_agreement_student", ["student_id"])],
    ),
    build_table(
        "emp_dispatch",
        "派遣与实习管理",
        "research",
        """
        student_id BIGINT UNSIGNED NOT NULL '学生 ID'
        unit_name VARCHAR(255) NOT NULL '实习单位'
        position VARCHAR(128) NOT NULL DEFAULT '' '实习岗位'
        mentor_name VARCHAR(64) NOT NULL DEFAULT '' '企业导师'
        mentor_phone VARCHAR(32) NOT NULL DEFAULT '' '企业导师电话'
        start_date DATE NOT NULL '开始日期'
        end_date DATE NOT NULL '结束日期'
        check_status VARCHAR(32) NOT NULL DEFAULT 'PENDING' 'PENDING 待审核 / APPROVED 已通过 / REJECTED 未通过'
        check_user_id INT UNSIGNED NOT NULL DEFAULT 0 '审核人'
        """,
        indexes=[Index("idx_dispatch_student", ["student_id"])],
    ),
    # ---------------- D05 招生 ----------------
    build_table(
        "adm_plan",
        "招生计划",
        "admission",
        """
        plan_code VARCHAR(64) NOT NULL '计划编码'
        plan_name VARCHAR(128) NOT NULL '计划名称'
        plan_type VARCHAR(32) NOT NULL 'MIDDLE 中学招生 / COLLEGE 大学招生 / UPGRADE 专升本'
        stage VARCHAR(32) NOT NULL DEFAULT '' '学段'
        enroll_year INT NOT NULL '招生年份'
        org_id_ref BIGINT UNSIGNED NOT NULL DEFAULT 0 '招生单位'
        major_code VARCHAR(64) NOT NULL DEFAULT '' '专业编码'
        major_name VARCHAR(128) NOT NULL DEFAULT '' '专业名称'
        plan_count INT NOT NULL DEFAULT 0 '计划人数'
        tuition DECIMAL(12,2) NOT NULL DEFAULT 0 '学费'
        start_date DATE NOT NULL '开始日期'
        end_date DATE NOT NULL '结束日期'
        status VARCHAR(32) NOT NULL DEFAULT 'PLANNED' 'PLANNED 计划中 / PUBLISHED 已发布 / CLOSED 已结束'
        """,
        unique_keys=[["customer_id", "plan_code"]],
    ),
    build_table(
        "adm_enroll",
        "报名记录",
        "admission",
        """
        plan_id BIGINT UNSIGNED NOT NULL '招生计划 ID'
        candidate_no VARCHAR(64) NOT NULL '考生编号'
        candidate_name VARCHAR(128) NOT NULL '考生姓名'
        gender VARCHAR(8) NOT NULL DEFAULT '' '性别'
        id_card VARCHAR(64) NOT NULL DEFAULT '' '证件号'
        phone VARCHAR(32) NOT NULL DEFAULT '' '联系电话'
        source_school VARCHAR(255) NOT NULL DEFAULT '' '毕业学校'
        score DECIMAL(8,2) NOT NULL DEFAULT 0 '中考/高考成绩'
        volunteer_no INT NOT NULL DEFAULT 0 '志愿序号'
        register_date DATETIME NOT NULL '报名时间'
        status VARCHAR(32) NOT NULL DEFAULT 'SUBMITTED' 'SUBMITTED 已报名 / VERIFIED 已核验 / ADMITTED 已录取 / REJECTED 未录取'
        """,
        indexes=[
            Index("idx_enroll_plan", ["plan_id", "status"]),
            Index("idx_enroll_candidate", ["candidate_no"]),
        ],
        unique_keys=[["candidate_no", "plan_id"]],
    ),
    build_table(
        "adm_score",
        "中考成绩明细",
        "admission",
        """
        enroll_id BIGINT UNSIGNED NOT NULL '报名 ID'
        subject_name VARCHAR(64) NOT NULL '科目名称'
        score DECIMAL(8,2) NOT NULL DEFAULT 0 '成绩'
        full_score DECIMAL(8,2) NOT NULL DEFAULT 0 '满分'
        """,
        indexes=[Index("idx_admscore_enroll", ["enroll_id"])],
    ),
    build_table(
        "adm_admit",
        "录取结果",
        "admission",
        """
        enroll_id BIGINT UNSIGNED NOT NULL '报名 ID'
        plan_id BIGINT UNSIGNED NOT NULL '招生计划 ID'
        admit_no VARCHAR(64) NOT NULL DEFAULT '' '录取编号'
        admit_score DECIMAL(8,2) NOT NULL DEFAULT 0 '录取成绩'
        rank_no INT NOT NULL DEFAULT 0 '专业排名'
        class_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '录取班级'
        admit_date DATE NOT NULL '录取日期'
        status VARCHAR(32) NOT NULL DEFAULT 'ADMITTED' 'ADMITTED 已录取 / PROVISIONAL 预录取 / REVOKED 已取消'
        """,
        indexes=[Index("idx_admit_enroll", ["enroll_id"])],
    ),
    build_table(
        "adm_checkin",
        "新生报到",
        "admission",
        """
        admit_id BIGINT UNSIGNED NOT NULL '录取 ID'
        student_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '学生 ID（注册后回填）'
        checkin_date DATE NOT NULL '报到日期'
        checkin_status VARCHAR(32) NOT NULL DEFAULT 'PENDING' 'PENDING 待报到 / CHECKED 已报到 / ABSENT 未报到'
        dorm_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '分配宿舍'
        bed_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '分配床位'
        operator_id INT UNSIGNED NOT NULL DEFAULT 0 '经办人'
        """,
        indexes=[Index("idx_checkin_admit", ["admit_id"])],
    ),
    build_table(
        "adm_notice",
        "招生公告",
        "admission",
        """
        notice_title VARCHAR(255) NOT NULL '公告标题'
        plan_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '关联招生计划'
        notice_content MEDIUMTEXT NULL '公告正文'
        publish_user_id INT UNSIGNED NOT NULL DEFAULT 0 '发布人'
        publish_date DATETIME NOT NULL '发布日期'
        view_count INT NOT NULL DEFAULT 0 '浏览次数'
        status VARCHAR(32) NOT NULL DEFAULT 'PUBLISHED' 'DRAFT 草稿 / PUBLISHED 已发布 / WITHDRAWN 已撤回'
        """,
        indexes=[Index("idx_admnotice_plan", ["plan_id"])],
    ),
    # ---------------- D06 人事 ----------------
    build_table(
        "hr_employee",
        "教职工档案",
        "hr",
        """
        employee_no VARCHAR(64) NOT NULL '工号'
        employee_name VARCHAR(128) NOT NULL '姓名'
        gender VARCHAR(8) NOT NULL DEFAULT '' '性别'
        id_card VARCHAR(64) NOT NULL DEFAULT '' '证件号'
        phone VARCHAR(32) NOT NULL DEFAULT '' '联系电话'
        email VARCHAR(128) NOT NULL DEFAULT '' '电子邮箱'
        employee_type VARCHAR(32) NOT NULL 'TEACHER 教师 / ADMIN 行政 / SUPPORT 后勤 / TECHNICIAN 技工 / LEADER 领导'
        org_id_ref BIGINT UNSIGNED NOT NULL DEFAULT 0 '所属部门'
        position_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '岗位 hr_position.id'
        title VARCHAR(64) NOT NULL DEFAULT '' '职称'
        title_level VARCHAR(32) NOT NULL DEFAULT '' '职称等级'
        hire_date DATE NOT NULL '入职日期'
        work_status VARCHAR(32) NOT NULL DEFAULT 'ACTIVE' 'ACTIVE 在职 / PROBATION 试用期 / LEAVE 离职 / RETIRED 退休'
        political_status VARCHAR(32) NOT NULL DEFAULT '' '政治面貌'
        education VARCHAR(64) NOT NULL DEFAULT '' '最高学历'
        """,
        indexes=[
            Index("idx_emp_org", ["org_id_ref", "work_status"]),
            Index("idx_emp_name", ["employee_name"]),
        ],
        unique_keys=[["customer_id", "employee_no"]],
    ),
    build_table(
        "hr_position",
        "岗位编制",
        "hr",
        """
        position_code VARCHAR(64) NOT NULL '岗位编码'
        position_name VARCHAR(128) NOT NULL '岗位名称'
        org_id_ref BIGINT UNSIGNED NOT NULL DEFAULT 0 '归属部门'
        position_type VARCHAR(32) NOT NULL 'TEACHING 教学岗 / ADMIN 行政岗 / SUPPORT 后勤岗 / TECHNICIAN 技术岗 / MANAGEMENT 管理岗'
        headcount INT NOT NULL DEFAULT 0 '编制人数'
        actual_count INT NOT NULL DEFAULT 0 '实际在岗'
        position_level VARCHAR(32) NOT NULL DEFAULT '' '岗位层级'
        status VARCHAR(32) NOT NULL DEFAULT 'ACTIVE' 'ACTIVE 启用 / FROZEN 冻结'
        """,
        unique_keys=[["customer_id", "position_code"]],
    ),
    build_table(
        "hr_contract",
        "劳动合同",
        "hr",
        """
        employee_id BIGINT UNSIGNED NOT NULL '员工 ID'
        contract_no VARCHAR(64) NOT NULL DEFAULT '' '合同编号'
        contract_type VARCHAR(32) NOT NULL 'FIXED 固定期限 / OPEN 无固定期限 / TASK 劳务合同 / TEMP 临时合同'
        sign_date DATE NOT NULL '签订日期'
        start_date DATE NOT NULL '生效日期'
        end_date DATE NOT NULL '到期日期'
        trial_flag TINYINT(1) NOT NULL DEFAULT 0 '是否试用期'
        contract_file_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '合同附件'
        status VARCHAR(32) NOT NULL DEFAULT 'ACTIVE' 'ACTIVE 生效 / EXPIRED 已到期 / TERMINATED 已解除'
        """,
        indexes=[Index("idx_contract_emp", ["employee_id"])],
    ),
    build_table(
        "hr_transfer",
        "人事异动",
        "hr",
        """
        employee_id BIGINT UNSIGNED NOT NULL '员工 ID'
        change_type VARCHAR(32) NOT NULL 'PROMOTE 晋升 / DEMOTE 降级 / TRANSFER 调岗 / DEPT_CHANGE 部门调整 / LEAVE 离职 / REHIRE 返聘'
        before_org_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '原部门'
        after_org_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '新部门'
        before_position_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '原岗位'
        after_position_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '新岗位'
        before_title VARCHAR(64) NOT NULL DEFAULT '' '原职称'
        after_title VARCHAR(64) NOT NULL DEFAULT '' '新职称'
        effective_date DATE NOT NULL '生效日期'
        reason VARCHAR(500) NOT NULL DEFAULT '' '异动原因'
        flow_instance_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '流程实例 ID'
        status VARCHAR(32) NOT NULL DEFAULT 'SUBMITTED' 'SUBMITTED 已提交 / APPROVED 已通过 / REJECTED 已驳回'
        """,
        indexes=[Index("idx_transfer_emp", ["employee_id"])],
    ),
    build_table(
        "hr_attendance",
        "教职工考勤",
        "hr",
        """
        employee_id BIGINT UNSIGNED NOT NULL '员工 ID'
        attend_date DATE NOT NULL '考勤日期'
        period_seq INT NOT NULL DEFAULT 0 '节次，全天为 0'
        attend_type VARCHAR(32) NOT NULL 'PRESENT 出勤 / LATE 迟到 / EARLY 早退 / ABSENT 缺勤 / LEAVE 请假 / OVERTIME 加班'
        check_source VARCHAR(32) NOT NULL DEFAULT 'GATE' 'GATE 门禁 / MANUAL 手工 / FACE 人脸'
        work_hours DECIMAL(5,2) NOT NULL DEFAULT 0 '工时'
        """,
        indexes=[Index("idx_hratt_emp_date", ["employee_id", "attend_date"])],
    ),
    build_table(
        "hr_payroll",
        "薪酬代发",
        "hr",
        """
        employee_id BIGINT UNSIGNED NOT NULL '员工 ID'
        payroll_month VARCHAR(16) NOT NULL '发放月份 yyyy-MM'
        base_salary DECIMAL(12,2) NOT NULL DEFAULT 0 '基本工资'
        post_salary DECIMAL(12,2) NOT NULL DEFAULT 0 '岗位工资'
        performance_salary DECIMAL(12,2) NOT NULL DEFAULT 0 '绩效工资'
        allowance DECIMAL(12,2) NOT NULL DEFAULT 0 '津贴补贴'
        deduction DECIMAL(12,2) NOT NULL DEFAULT 0 '扣款项'
        tax DECIMAL(12,2) NOT NULL DEFAULT 0 '个税'
        total_amount DECIMAL(12,2) NOT NULL DEFAULT 0 '实发合计'
        pay_date DATE NULL '发放日期'
        status VARCHAR(32) NOT NULL DEFAULT 'DRAFT' 'DRAFT 草稿 / CONFIRMED 已确认 / PAID 已发放'
        """,
        indexes=[Index("idx_payroll_emp", ["employee_id", "payroll_month"])],
        unique_keys=[["employee_id", "payroll_month"]],
    ),
    build_table(
        "hr_performance",
        "考核评优",
        "hr",
        """
        employee_id BIGINT UNSIGNED NOT NULL '员工 ID'
        assess_name VARCHAR(128) NOT NULL '考核名称'
        assess_type VARCHAR(32) NOT NULL 'ANNUAL 年度考核 / QUARTER 季度 / MONTHLY 月度 / SPECIAL 专项'
        assess_date DATE NOT NULL '考核日期'
        final_score DECIMAL(6,2) NOT NULL DEFAULT 0 '考核得分'
        level_name VARCHAR(32) NOT NULL DEFAULT '' '考核等级'
        award_name VARCHAR(128) NOT NULL DEFAULT '' '评优称号'
        assessor_id INT UNSIGNED NOT NULL DEFAULT 0 '考核人'
        status VARCHAR(32) NOT NULL DEFAULT 'DRAFT' 'DRAFT 草稿 / CONFIRMED 已确认'
        """,
        indexes=[Index("idx_perf_emp", ["employee_id"])],
    ),
    build_table(
        "hr_title",
        "职称评审",
        "hr",
        """
        employee_id BIGINT UNSIGNED NOT NULL '员工 ID'
        title_level VARCHAR(32) NOT NULL '申报职称等级'
        title_name VARCHAR(64) NOT NULL '职称名称'
        apply_date DATE NOT NULL '申报日期'
        review_status VARCHAR(32) NOT NULL DEFAULT 'PENDING' 'PENDING 待审 / REVIEWING 评审中 / APPROVED 已通过 / REJECTED 未通过'
        reviewer_id INT UNSIGNED NOT NULL DEFAULT 0 '评审人'
        review_date DATE NULL '评审日期'
        flow_instance_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '流程实例 ID'
        """,
        indexes=[Index("idx_title_emp", ["employee_id"])],
    ),
    build_table(
        "hr_training",
        "培训发展",
        "hr",
        """
        training_name VARCHAR(255) NOT NULL '培训名称'
        training_type VARCHAR(32) NOT NULL 'TEACHER 教师培训 / STAFF 职工培训 / LEADERSHIP 管理研修 / OUTREACH 外出进修'
        org_id_ref BIGINT UNSIGNED NOT NULL DEFAULT 0 '组织单位'
        start_date DATE NOT NULL '开始日期'
        end_date DATE NOT NULL '结束日期'
        credit_hours DECIMAL(5,2) NOT NULL DEFAULT 0 '学时'
        participant_ids VARCHAR(2000) NOT NULL DEFAULT '' '参训人列表'
        place VARCHAR(255) NOT NULL DEFAULT '' '培训地点'
        status VARCHAR(32) NOT NULL DEFAULT 'PLANNED' 'PLANNED 计划中 / RUNNING 进行中 / FINISHED 已结束'
        """,
    ),
    build_table(
        "hr_workload",
        "教职工工作量",
        "hr",
        """
        employee_id INT UNSIGNED NOT NULL '教职工 user_id'
        term_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '学期 ID'
        workload_type VARCHAR(32) NOT NULL 'TEACHING 授课 / TUTOR 辅导 / GRADING 阅卷 / RESEARCH 科研 / SOCIAL 社会服务 / OTHER 其他'
        workload DECIMAL(10,2) NOT NULL DEFAULT 0 '工作量'
        audit_status VARCHAR(32) NOT NULL DEFAULT 'DRAFT' 'DRAFT 草稿 / SUBMITTED 已提交 / APPROVED 已审核'
        """,
        indexes=[Index("idx_hrwork_emp", ["employee_id", "term_id"])],
    ),
]

TABLES = _TABLES
