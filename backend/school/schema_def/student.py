"""D03 学工域表定义 —— 中学重心域。

覆盖：学生档案、家长绑定、学籍异动、班级成员、考勤、请假、奖惩、申诉、
资助、心理、综合素质评价；以及 D07 的宿舍住宿部分。
"""
from __future__ import annotations

from ..core.meta import Index, build_table

_TABLES = [
    build_table(
        "stu_student",
        "学生档案",
        "student",
        """
        student_no VARCHAR(64) NOT NULL '学号'
        student_name VARCHAR(128) NOT NULL '姓名'
        gender VARCHAR(8) NOT NULL DEFAULT '' '性别'
        birthday DATE NULL '出生日期'
        id_card VARCHAR(64) NOT NULL DEFAULT '' '证件号'
        id_card_masked TINYINT(1) NOT NULL DEFAULT 1 '是否脱敏展示'
        student_type VARCHAR(32) NOT NULL DEFAULT 'REGULAR' 'REGULAR 普通生 / BOARDING 住校生 / DAY 走读生 / EXCHANGE 交换生'
        stage VARCHAR(32) NOT NULL DEFAULT '' '所属学段'
        org_id_ref BIGINT UNSIGNED NOT NULL DEFAULT 0 '所属组织'
        class_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '所属班级 edu_class.id'
        enroll_date DATE NULL '入学日期'
        enroll_grade VARCHAR(64) NOT NULL DEFAULT '' '入学年级'
        enroll_status VARCHAR(32) NOT NULL DEFAULT 'ENROLLED' 'ENROLLED 在籍 / SUSPENDED 休学 / TRANSFERRED 转学 / GRADUATED 毕业 / DROPPED 退学'
        supervisor_id INT UNSIGNED NOT NULL DEFAULT 0 '导师 user_id，大学使用'
        dorm_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '宿舍 drm_room.id'
        bed_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '床位 drm_bed.id'
        phone VARCHAR(32) NOT NULL DEFAULT '' '联系电话'
        email VARCHAR(128) NOT NULL DEFAULT '' '电子邮箱'
        address VARCHAR(255) NOT NULL DEFAULT '' '家庭住址'
        nation VARCHAR(32) NOT NULL DEFAULT '' '民族'
        political_status VARCHAR(32) NOT NULL DEFAULT '' '政治面貌'
        health_note VARCHAR(500) NOT NULL DEFAULT '' '健康备注，特殊体质登记'
        """,
        indexes=[
            Index("idx_stu_class", ["class_id", "enroll_status"]),
            Index("idx_stu_name", ["student_name"]),
            Index("idx_stu_no", ["student_no"]),
        ],
        unique_keys=[["customer_id", "student_no"]],
    ),
    build_table(
        "stu_guardian_relation",
        "家长绑定关系",
        "student",
        """
        student_id BIGINT UNSIGNED NOT NULL '学生 ID'
        guardian_user_id INT UNSIGNED NOT NULL '家长平台用户 ID'
        relation_type VARCHAR(32) NOT NULL 'FATHER 父亲 / MOTHER 母亲 / GRANDFATHER 祖父 / GRANDMOTHER 祖母 / OTHER 其他'
        guardian_name VARCHAR(128) NOT NULL DEFAULT '' '家长姓名'
        guardian_phone VARCHAR(32) NOT NULL DEFAULT '' '家长电话'
        is_main TINYINT(1) NOT NULL DEFAULT 0 '是否主联系人'
        can_query_score TINYINT(1) NOT NULL DEFAULT 1 '是否可查成绩'
        can_consume TINYINT(1) NOT NULL DEFAULT 1 '是否可查消费'
        """,
        indexes=[
            Index("idx_guard_student", ["student_id"]),
            Index("idx_guard_user", ["guardian_user_id"]),
        ],
        unique_keys=[["student_id", "guardian_user_id"]],
    ),
    build_table(
        "stu_status_change",
        "学籍异动记录",
        "student",
        """
        student_id BIGINT UNSIGNED NOT NULL '学生 ID'
        change_type VARCHAR(32) NOT NULL 'TRANSFER 转学 / SUSPEND 休学 / REINSTATE 复学 / GRADUATE 毕业 / WITHDRAW 退学 / PROMOTE 升级 / DEMOTE 降级'
        before_value VARCHAR(500) NOT NULL DEFAULT '' '变动前'
        after_value VARCHAR(500) NOT NULL DEFAULT '' '变动后'
        reason VARCHAR(1000) NOT NULL DEFAULT '' '异动原因'
        effective_date DATE NOT NULL '生效日期'
        flow_instance_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '流程实例 ID'
        apply_user_id INT UNSIGNED NOT NULL DEFAULT 0 '申请人'
        status VARCHAR(32) NOT NULL DEFAULT 'SUBMITTED' 'SUBMITTED 已提交 / APPROVED 已通过 / REJECTED 已驳回'
        """,
        indexes=[Index("idx_status_student", ["student_id"])],
    ),
    build_table(
        "stu_class",
        "班级成员",
        "student",
        """
        class_id BIGINT UNSIGNED NOT NULL '班级 ID'
        student_id BIGINT UNSIGNED NOT NULL '学生 ID'
        seat_no INT NOT NULL DEFAULT 0 '座位号'
        join_date DATE NULL '加入日期'
        is_leader TINYINT(1) NOT NULL DEFAULT 0 '是否班干部'
        duty VARCHAR(64) NOT NULL DEFAULT '' '职务名称'
        status VARCHAR(32) NOT NULL DEFAULT 'ACTIVE' 'ACTIVE 在班 / TRANSFERRED 已转出'
        """,
        indexes=[
            Index("idx_stuclass_class", ["class_id"]),
            Index("idx_stuclass_student", ["student_id"]),
        ],
        unique_keys=[["class_id", "student_id"]],
    ),
    build_table(
        "stu_attendance",
        "考勤记录",
        "student",
        """
        student_id BIGINT UNSIGNED NOT NULL '学生 ID'
        class_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '班级 ID'
        attend_date DATE NOT NULL '考勤日期'
        period_seq INT NOT NULL DEFAULT 0 '节次，全天为 0'
        attend_type VARCHAR(32) NOT NULL 'PRESENT 出勤 / LATE 迟到 / EARLY 早退 / ABSENT 缺勤 / LEAVE 请假 / EXEMPT 免修'
        check_source VARCHAR(32) NOT NULL DEFAULT 'MANUAL' 'MANUAL 手工 / GATE 门禁 / FACE 人脸识别 / TEACHER 教师端 / AUTO 规则判定'
        leave_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '关联请假 ID'
        course_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '课程 ID'
        checked_by INT UNSIGNED NOT NULL DEFAULT 0 '登记人'
        check_time DATETIME NULL '登记时间'
        """,
        indexes=[
            Index("idx_att_student_date", ["student_id", "attend_date"]),
            Index("idx_att_class_date", ["class_id", "attend_date"]),
        ],
    ),
    build_table(
        "stu_leave",
        "请假记录",
        "student",
        """
        leave_no VARCHAR(64) NOT NULL '请假单号'
        student_id BIGINT UNSIGNED NOT NULL '学生 ID'
        leave_type VARCHAR(32) NOT NULL 'SICK 病假 / PERSONAL 事假 / AFFAIR 公假 / HOME 回家 / CAMP 活动 / OTHER 其他'
        start_time DATETIME NOT NULL '开始时间'
        end_time DATETIME NOT NULL '结束时间'
        leave_days DECIMAL(5,1) NOT NULL DEFAULT 0 '请假天数'
        reason VARCHAR(1000) NOT NULL DEFAULT '' '请假事由'
        approver_id INT UNSIGNED NOT NULL DEFAULT 0 '审批人'
        approve_status VARCHAR(32) NOT NULL DEFAULT 'PENDING' 'PENDING 待审 / APPROVED 已通过 / REJECTED 已驳回'
        approve_time DATETIME NULL '审批时间'
        flow_instance_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '流程实例 ID'
        """,
        indexes=[
            Index("idx_leave_student", ["student_id"]),
            Index("idx_leave_status", ["approve_status"]),
        ],
        unique_keys=[["customer_id", "leave_no"]],
    ),
    build_table(
        "stu_award",
        "奖励记录",
        "student",
        """
        student_id BIGINT UNSIGNED NOT NULL '学生 ID'
        award_name VARCHAR(128) NOT NULL '奖项名称'
        award_level VARCHAR(32) NOT NULL DEFAULT 'SCHOOL' 'SCHOOL 校级 / DISTRICT 区级 / CITY 市级 / PROVINCIAL 省级 / NATIONAL 国家级'
        award_level_code VARCHAR(32) NOT NULL DEFAULT '' '奖励级别编码，兼容字典'
        award_type VARCHAR(32) NOT NULL DEFAULT 'HONOR' 'HONOR 荣誉称号 / SCHOLARSHIP 奖学金 / COMPETITION 竞赛 / VOLUNTEER 志愿 / NATIONAL 国家级 / SCHOOL 校级 / OTHER 其他'
        award_date DATE NOT NULL '获奖日期'
        issuer VARCHAR(128) NOT NULL DEFAULT '' '颁发单位'
        award_grade VARCHAR(128) NOT NULL DEFAULT '' '获奖等级或等次'
        certificate_no VARCHAR(64) NOT NULL DEFAULT '' '证书编号'
        status VARCHAR(32) NOT NULL DEFAULT 'CONFIRMED' 'DRAFT 草稿 / CONFIRMED 已确认 / REVOKED 已撤销'
        """,
        indexes=[Index("idx_award_student", ["student_id"])],
    ),
    build_table(
        "stu_punish",
        "处分记录",
        "student",
        """
        student_id BIGINT UNSIGNED NOT NULL '学生 ID'
        punish_name VARCHAR(128) NOT NULL '处分名称'
        punish_type VARCHAR(32) NOT NULL 'WARNING 警告 / NOTICE 严重警告 / DEMOTION 记过 / DEMOTION2 留校察看 / EXPULSION 开除'
        punish_level VARCHAR(32) NOT NULL DEFAULT '' '处分级别'
        punish_date DATE NOT NULL '处分日期'
        effective_date DATE NULL '生效日期'
        issuer VARCHAR(128) NOT NULL DEFAULT '' '处分单位'
        reason VARCHAR(1000) NOT NULL DEFAULT '' '处分事由'
        revoke_date DATE NULL '撤销日期'
        revoke_reason VARCHAR(500) NOT NULL DEFAULT '' '撤销原因'
        status VARCHAR(32) NOT NULL DEFAULT 'ACTIVE' 'ACTIVE 生效 / REVOKED 已撤销'
        """,
        indexes=[Index("idx_punish_student", ["student_id"])],
    ),
    build_table(
        "stu_appeal",
        "处分申诉",
        "student",
        """
        punish_id BIGINT UNSIGNED NOT NULL '处分 ID'
        student_id BIGINT UNSIGNED NOT NULL '学生 ID'
        appeal_reason VARCHAR(1000) NOT NULL '申诉理由'
        evidence_url VARCHAR(500) NOT NULL DEFAULT '' '佐证材料地址'
        flow_instance_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '流程实例 ID'
        appeal_status VARCHAR(32) NOT NULL DEFAULT 'PENDING' 'PENDING 待审 / ACCEPTED 受理 / REJECTED 驳回 / REVOKED 撤销处分'
        result_opinion VARCHAR(1000) NOT NULL DEFAULT '' '处理意见'
        """,
        indexes=[Index("idx_appeal_punish", ["punish_id"])],
    ),
    build_table(
        "stu_aid_family",
        "家庭情况档案",
        "student",
        """
        student_id BIGINT UNSIGNED NOT NULL '学生 ID'
        family_code VARCHAR(64) NOT NULL DEFAULT '' '家庭档案编号'
        household_type VARCHAR(32) NOT NULL DEFAULT 'GENERAL' 'GENERAL 一般 / POVER 低保 / REVOLUTIONARY 革命 / DISABLED 残疾 / SINGLE 单亲 / ORPHAN 孤儿'
        annual_income DECIMAL(12,2) NOT NULL DEFAULT 0 '家庭年收入'
        household_size INT NOT NULL DEFAULT 0 '家庭人口'
        parent_employed TINYINT(1) NOT NULL DEFAULT 1 '父母是否在业'
        is_poverty TINYINT(1) NOT NULL DEFAULT 0 '是否建档立卡'
        verify_level VARCHAR(32) NOT NULL DEFAULT '' '认定等级'
        verify_date DATE NULL '认定日期'
        verify_user_id INT UNSIGNED NOT NULL DEFAULT 0 '认定人'
        """,
        unique_keys=[["student_id"]],
    ),
    build_table(
        "stu_aid_grant",
        "资助发放记录",
        "student",
        """
        student_id BIGINT UNSIGNED NOT NULL '学生 ID'
        aid_type VARCHAR(32) NOT NULL 'SCHOLARSHIP 奖学金 / SUBSIDY 助学金 / TUITION 学费减免 / LOAN 助学贷款 / MATERIAL 教材补助 / OTHER 其他'
        aid_name VARCHAR(128) NOT NULL '资助项目名称'
        grant_amount DECIMAL(12,2) NOT NULL DEFAULT 0 '发放金额'
        grant_date DATE NOT NULL '发放日期'
        grant_user_id INT UNSIGNED NOT NULL DEFAULT 0 '发放人'
        grade_name VARCHAR(64) NOT NULL DEFAULT '' '等级'
        status VARCHAR(32) NOT NULL DEFAULT 'GRANTED' 'PENDING 待发 / GRANTED 已发放 / REVOKED 已撤销'
        """,
        indexes=[Index("idx_aidgrant_student", ["student_id"])],
    ),
    build_table(
        "stu_aid_work",
        "资助工作过程记录",
        "student",
        """
        student_id BIGINT UNSIGNED NOT NULL '学生 ID'
        work_type VARCHAR(32) NOT NULL 'VISIT 家访 / INTERVIEW 谈心 / REVIEW 民主评议 / PUBLICITY 公示 / APPROVAL 审批'
        work_content VARCHAR(1000) NOT NULL DEFAULT '' '工作内容'
        work_date DATE NOT NULL '工作日期'
        worker_id INT UNSIGNED NOT NULL DEFAULT 0 '工作人员'
        participator VARCHAR(500) NOT NULL DEFAULT '' '参与人'
        """,
        indexes=[Index("idx_aidwork_student", ["student_id"])],
    ),
    build_table(
        "stu_psych_record",
        "心理健康档案",
        "student",
        """
        student_id BIGINT UNSIGNED NOT NULL '学生 ID'
        record_type VARCHAR(32) NOT NULL 'CONSULT 咨询 / SCREEN 筛查 / CRISIS 危机干预 / FOLLOW 跟踪'
        consult_date DATE NOT NULL '记录日期'
        consult_user_id INT UNSIGNED NOT NULL DEFAULT 0 '咨询师'
        risk_level VARCHAR(32) NOT NULL DEFAULT 'LOW' 'LOW 低 / MEDIUM 中 / HIGH 高 / CRITICAL 危机'
        content VARCHAR(2000) NOT NULL DEFAULT '' '咨询记录内容'
        advice VARCHAR(1000) NOT NULL DEFAULT '' '建议措施'
        next_follow_date DATE NULL '下次跟踪日期'
        is_confidential TINYINT(1) NOT NULL DEFAULT 1 '是否保密'
        """,
        indexes=[Index("idx_psych_student", ["student_id"])],
    ),
    build_table(
        "stu_psych_assess",
        "心理测评结果",
        "student",
        """
        student_id BIGINT UNSIGNED NOT NULL '学生 ID'
        assess_name VARCHAR(128) NOT NULL '测评名称'
        assess_date DATE NOT NULL '测评日期'
        total_score DECIMAL(8,2) NOT NULL DEFAULT 0 '总分'
        level_name VARCHAR(32) NOT NULL DEFAULT '' '等级结论'
        dimension_result JSON NULL '各维度得分'
        suggest VARCHAR(1000) NOT NULL DEFAULT '' '测评建议'
        """,
        indexes=[Index("idx_psychassess_student", ["student_id"])],
    ),
    build_table(
        "stu_moral_score",
        "德育量化评分",
        "student",
        """
        student_id BIGINT UNSIGNED NOT NULL '学生 ID'
        term_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '学期 ID'
        score_date DATE NOT NULL '评分日期'
        dimension VARCHAR(64) NOT NULL '评分维度'
        item_name VARCHAR(128) NOT NULL '评分项'
        score_value DECIMAL(6,2) NOT NULL DEFAULT 0 '分值'
        recorder_id INT UNSIGNED NOT NULL DEFAULT 0 '记录人'
        evidence_url VARCHAR(500) NOT NULL DEFAULT '' '佐证材料'
        """,
        indexes=[Index("idx_moral_student", ["student_id", "term_id"])],
    ),
    build_table(
        "stu_evaluation",
        "综合素质评价",
        "student",
        """
        student_id BIGINT UNSIGNED NOT NULL '学生 ID'
        term_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '学期 ID'
        eval_date DATE NOT NULL '评价日期'
        dimension VARCHAR(64) NOT NULL '评价维度'
        self_score DECIMAL(6,2) NOT NULL DEFAULT 0 '自评分'
        peer_score DECIMAL(6,2) NOT NULL DEFAULT 0 '互评分'
        teacher_score DECIMAL(6,2) NOT NULL DEFAULT 0 '教师评分'
        final_score DECIMAL(6,2) NOT NULL DEFAULT 0 '最终得分'
        comment_text VARCHAR(1000) NOT NULL DEFAULT '' '评语'
        evaluator_id INT UNSIGNED NOT NULL DEFAULT 0 '评价人'
        """,
        indexes=[Index("idx_eval_student", ["student_id", "term_id"])],
    ),
    # ---------------- 宿舍住宿 ----------------
    build_table(
        "drm_building",
        "宿舍楼",
        "dormitory",
        """
        dorm_code VARCHAR(64) NOT NULL '宿舍楼编码'
        dorm_name VARCHAR(128) NOT NULL '宿舍楼名称'
        campus_id_ref INT UNSIGNED NOT NULL DEFAULT 0 '所属校区'
        gender_type VARCHAR(16) NOT NULL DEFAULT 'MALE' 'MALE 男生 / FEMALE 女生 / MIXED 混合'
        floor_count INT NOT NULL DEFAULT 1 '楼层数'
        room_count INT NOT NULL DEFAULT 0 '房间数'
        bed_count INT NOT NULL DEFAULT 0 '床位数'
        manager_user_id INT UNSIGNED NOT NULL DEFAULT 0 '宿管员'
        sort_no INT NOT NULL DEFAULT 0 '排序号'
        status TINYINT(1) NOT NULL DEFAULT 1 '状态：1 启用 0 停用'
        """,
        unique_keys=[["customer_id", "dorm_code"]],
    ),
    build_table(
        "drm_room",
        "宿舍房间",
        "dormitory",
        """
        dorm_id BIGINT UNSIGNED NOT NULL '宿舍楼 ID'
        room_no VARCHAR(32) NOT NULL '房间号'
        room_name VARCHAR(128) NOT NULL DEFAULT '' '房间名称'
        floor_no INT NOT NULL DEFAULT 1 '楼层号'
        capacity INT NOT NULL DEFAULT 4 '床位容量'
        bed_count INT NOT NULL DEFAULT 0 '实际床位数'
        room_type VARCHAR(32) NOT NULL DEFAULT 'STANDARD' 'STANDARD 普通间 / DELUXE 空调间 / SUITE 套间'
        has_aircon TINYINT(1) NOT NULL DEFAULT 0 '是否带空调'
        has_bathroom TINYINT(1) NOT NULL DEFAULT 0 '是否独卫'
        status VARCHAR(32) NOT NULL DEFAULT 'AVAILABLE' 'AVAILABLE 可入住 / FULL 已满 / MAINTENANCE 维修中'
        """,
        indexes=[Index("idx_drmroom_dorm", ["dorm_id"])],
        unique_keys=[["dorm_id", "room_no"]],
    ),
    build_table(
        "drm_bed",
        "床位",
        "dormitory",
        """
        room_id BIGINT UNSIGNED NOT NULL '房间 ID'
        bed_no VARCHAR(32) NOT NULL '床位号'
        occupant_student_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '当前入住学生 ID'
        status VARCHAR(32) NOT NULL DEFAULT 'FREE' 'FREE 空闲 / OCCUPIED 已占用 / RESERVED 已预留 / BROKEN 损坏'
        """,
        indexes=[Index("idx_bed_room", ["room_id"])],
        unique_keys=[["room_id", "bed_no"]],
    ),
    build_table(
        "stu_checkin",
        "住宿登记",
        "dormitory",
        """
        student_id BIGINT UNSIGNED NOT NULL '学生 ID'
        bed_id BIGINT UNSIGNED NOT NULL '床位 ID'
        room_id BIGINT UNSIGNED NOT NULL '房间 ID'
        checkin_date DATE NOT NULL '入住日期'
        checkout_date DATE NULL '退房日期'
        checkin_type VARCHAR(32) NOT NULL DEFAULT 'MOVE_IN' 'MOVE_IN 入住 / MOVE_OUT 退宿 / TRANSFER 调宿'
        operator_id INT UNSIGNED NOT NULL DEFAULT 0 '经办人'
        status VARCHAR(32) NOT NULL DEFAULT 'ACTIVE' 'ACTIVE 在住 / CHECKED_OUT 已退宿'
        """,
        indexes=[Index("idx_checkin_student", ["student_id"])],
    ),
    build_table(
        "drm_leave_apply",
        "留宿申请",
        "dormitory",
        """
        student_id BIGINT UNSIGNED NOT NULL '学生 ID'
        start_date DATE NOT NULL '开始日期'
        end_date DATE NOT NULL '结束日期'
        reason VARCHAR(1000) NOT NULL DEFAULT '' '申请事由'
        flow_instance_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '流程实例 ID'
        status VARCHAR(32) NOT NULL DEFAULT 'PENDING' 'PENDING 待审 / APPROVED 已通过 / REJECTED 已驳回'
        """,
        indexes=[Index("idx_drmleave_student", ["student_id"])],
    ),
]

TABLES = _TABLES
