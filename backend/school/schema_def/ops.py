"""D13 流程、D14 活动社团、D16 数据预警、D17 消息、D18 在线资源、日历域表定义。"""
from __future__ import annotations

from ..core.meta import Index, build_table

_TABLES = [
    # ---------------- D13 流程引擎 ----------------
    build_table(
        "wf_definition",
        "流程定义",
        "workflow",
        """
        def_code VARCHAR(64) NOT NULL '流程编码，同租户内唯一'
        def_name VARCHAR(128) NOT NULL '流程名称'
        biz_type VARCHAR(32) NOT NULL 'LEAVE 请假 / REIMBURSE 报销 / SEAL 用章 / CERTIFICATE 证明 / CONTRACT 合同 / PURCHASE 采购 / REPAIR 报修 / BOOKING 预约 / STATUS_CHANGE 学籍异动 / HR_TRANSFER 人事调动 / OTHER 其他'
        version_no INT NOT NULL DEFAULT 1 '版本号'
        def_json JSON NULL '流程结构定义：节点、连线、条件'
        current_flag TINYINT(1) NOT NULL DEFAULT 1 '是否当前版本'
        status VARCHAR(32) NOT NULL 'ACTIVE 启用 / DISABLED 停用'
        """,
        unique_keys=[["customer_id", "def_code", "version_no"]],
    ),
    build_table(
        "wf_node",
        "流程节点",
        "workflow",
        """
        def_id BIGINT UNSIGNED NOT NULL '流程定义 ID'
        node_key VARCHAR(64) NOT NULL '节点标识'
        node_name VARCHAR(128) NOT NULL '节点名称'
        node_type VARCHAR(32) NOT NULL 'START 发起 / TASK 审批 / CONDITION 条件 / END 结束'
        approver_type VARCHAR(32) NOT NULL 'USER 指定人 / ROLE 角色 / ORG_HEAD 部门负责人 / CLASS_HEAD 班主任 / DEPT 部门 / APPLICANT 申请人'
        approver_value VARCHAR(500) NOT NULL DEFAULT '' '审批人取值'
        node_order INT NOT NULL DEFAULT 1 '节点顺序'
        condition_expr VARCHAR(500) NOT NULL DEFAULT '' '条件表达式'
        """,
        indexes=[Index("idx_wfnode_def", ["def_id"])],
    ),
    build_table(
        "wf_instance",
        "流程实例",
        "workflow",
        """
        instance_no VARCHAR(64) NOT NULL '实例编号'
        def_id BIGINT UNSIGNED NOT NULL '流程定义 ID'
        biz_type VARCHAR(32) NOT NULL '业务类型'
        biz_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '业务主键'
        biz_title VARCHAR(255) NOT NULL DEFAULT '' '业务标题'
        apply_user_id INT UNSIGNED NOT NULL '发起人'
        apply_org_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '发起部门'
        current_node_key VARCHAR(64) NOT NULL DEFAULT '' '当前节点标识'
        form_data JSON NULL '表单快照'
        start_time DATETIME NOT NULL '发起时间'
        end_time DATETIME NULL '结束时间'
        duration_minutes INT NOT NULL DEFAULT 0 '耗时（分钟）'
        status VARCHAR(32) NOT NULL 'RUNNING 进行中 / APPROVED 已通过 / REJECTED 已驳回 / CANCELED 已撤销'
        """,
        indexes=[
            Index("idx_wfinst_apply", ["apply_user_id", "status"]),
            Index("idx_wfinst_biz", ["biz_type", "biz_id"]),
        ],
        unique_keys=[["customer_id", "instance_no"]],
    ),
    build_table(
        "wf_task",
        "待办任务",
        "workflow",
        """
        instance_id BIGINT UNSIGNED NOT NULL '流程实例 ID'
        node_key VARCHAR(64) NOT NULL '节点标识'
        task_name VARCHAR(128) NOT NULL '任务名称'
        assignee_id INT UNSIGNED NOT NULL DEFAULT 0 '处理人'
        candidate_ids VARCHAR(500) NOT NULL DEFAULT '' '候选处理人'
        arrive_time DATETIME NOT NULL '到达时间'
        handle_time DATETIME NULL '处理时间'
        action VARCHAR(32) NOT NULL DEFAULT 'PENDING' 'PENDING 待办 / APPROVE 同意 / REJECT 驳回 / TRANSFER 转办 / WITHDRAW 撤回'
        opinion VARCHAR(1000) NOT NULL DEFAULT '' '处理意见'
        status VARCHAR(32) NOT NULL 'PENDING 待处理 / DONE 已处理'
        """,
        indexes=[
            Index("idx_wftask_assignee", ["assignee_id", "status"]),
            Index("idx_wftask_instance", ["instance_id"]),
        ],
    ),
    build_table(
        "wf_log",
        "流程日志",
        "workflow",
        """
        instance_id BIGINT UNSIGNED NOT NULL '流程实例 ID'
        node_key VARCHAR(64) NOT NULL DEFAULT '' '节点标识'
        operator_id INT UNSIGNED NOT NULL DEFAULT 0 '操作人'
        action VARCHAR(32) NOT NULL '操作类型'
        opinion VARCHAR(1000) NOT NULL DEFAULT '' '处理意见'
        action_time DATETIME NOT NULL '操作时间'
        """,
        indexes=[Index("idx_wflog_instance", ["instance_id"])],
    ),
    # ---------------- D14 活动与组织 ----------------
    build_table(
        "evt_activity",
        "校园活动",
        "activity",
        """
        activity_code VARCHAR(64) NOT NULL '活动编号'
        activity_title VARCHAR(255) NOT NULL '活动标题'
        activity_type VARCHAR(32) NOT NULL 'LECTURE 讲座 / COMPETITION 竞赛 / VOLUNTEER 志愿 / CLUB 社团 / SPORT 体育 / CULTURE 文化 / OTHER 其他'
        org_id_ref BIGINT UNSIGNED NOT NULL DEFAULT 0 '主办组织'
        space_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '活动地点'
        start_time DATETIME NOT NULL '开始时间'
        end_time DATETIME NOT NULL '结束时间'
        signup_start DATETIME NULL '报名开始'
        signup_end DATETIME NULL '报名截止'
        max_count INT NOT NULL DEFAULT 0 '人数上限'
        signup_count INT NOT NULL DEFAULT 0 '已报名人数'
        need_checkin TINYINT(1) NOT NULL DEFAULT 1 '是否需要签到'
        description MEDIUMTEXT NULL '活动详情'
        creator_id INT UNSIGNED NOT NULL DEFAULT 0 '创建人'
        status VARCHAR(32) NOT NULL 'DRAFT 草稿 / PUBLISHED 已发布 / ONGOING 进行中 / FINISHED 已结束 / CANCELED 已取消'
        """,
        indexes=[Index("idx_evt_time", ["start_time"])],
        unique_keys=[["customer_id", "activity_code"]],
    ),
    build_table(
        "evt_signup",
        "活动报名",
        "activity",
        """
        activity_id BIGINT UNSIGNED NOT NULL '活动 ID'
        user_id INT UNSIGNED NOT NULL '报名人'
        user_name VARCHAR(128) NOT NULL DEFAULT '' '姓名快照'
        signup_time DATETIME NOT NULL '报名时间'
        status VARCHAR(32) NOT NULL 'SIGNED 已报名 / CHECKED 已签到 / ABSENT 缺席 / CANCELED 已取消'
        """,
        indexes=[Index("idx_evtsignup_act", ["activity_id"])],
        unique_keys=[["activity_id", "user_id"]],
    ),
    build_table(
        "evt_checkin",
        "活动签到",
        "activity",
        """
        activity_id BIGINT UNSIGNED NOT NULL '活动 ID'
        user_id INT UNSIGNED NOT NULL '签到人'
        check_time DATETIME NOT NULL '签到时间'
        check_method VARCHAR(32) NOT NULL 'QR 二维码 / MANUAL 手工 / GEO 定位'
        check_address VARCHAR(255) NOT NULL DEFAULT '' '签到地点'
        """,
        indexes=[Index("idx_evtcheck_act", ["activity_id"])],
        unique_keys=[["activity_id", "user_id"]],
    ),
    build_table(
        "evt_award",
        "活动评优",
        "activity",
        """
        activity_id BIGINT UNSIGNED NOT NULL '活动 ID'
        award_name VARCHAR(128) NOT NULL '奖项名称'
        award_level VARCHAR(32) NOT NULL 'FIRST 一等奖 / SECOND 二等奖 / THIRD 三等奖 / HONOR 优秀奖 / SCHOOL 校级'
        user_id INT UNSIGNED NOT NULL DEFAULT 0 '获奖人'
        org_id_ref BIGINT UNSIGNED NOT NULL DEFAULT 0 '获奖组织'
        award_date DATE NOT NULL '获奖日期'
        certificate_url VARCHAR(500) NOT NULL DEFAULT '' '证书地址'
        """,
        indexes=[Index("idx_evtaward_act", ["activity_id"])],
    ),
    build_table(
        "vol_record",
        "志愿服务记录",
        "activity",
        """
        user_id INT UNSIGNED NOT NULL '志愿者'
        activity_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '活动 ID'
        vol_type VARCHAR(32) NOT NULL 'ACTIVITY 活动 / SERVICE 志愿服务 / SOCIAL 社会实践'
        hours DECIMAL(5,2) NOT NULL DEFAULT 0 '服务时长'
        vol_date DATE NOT NULL '服务日期'
        org_name VARCHAR(128) NOT NULL DEFAULT '' '服务机构'
        certificate_no VARCHAR(64) NOT NULL DEFAULT '' '证书编号'
        status VARCHAR(32) NOT NULL 'DRAFT 草稿 / CONFIRMED 已确认'
        """,
        indexes=[Index("idx_vol_user", ["user_id"])],
    ),
    build_table(
        "stu_union",
        "学生组织",
        "activity",
        """
        union_code VARCHAR(64) NOT NULL '组织编码'
        union_name VARCHAR(128) NOT NULL '组织名称'
        union_type VARCHAR(32) NOT NULL 'UNION 学生会 / ASSOCIATION 社团联 / CLUB 兴趣社团 / VOLUNTEER 志愿队 / OTHER 其他'
        org_id_ref BIGINT UNSIGNED NOT NULL DEFAULT 0 '挂靠组织'
        leader_id INT UNSIGNED NOT NULL DEFAULT 0 '负责人'
        member_count INT NOT NULL DEFAULT 0 '成员数'
        recruit_status VARCHAR(32) NOT NULL 'NONE 不招新 / OPEN 招新中 / CLOSED 已结束'
        description VARCHAR(1000) NOT NULL DEFAULT '' '组织简介'
        status VARCHAR(32) NOT NULL 'ACTIVE 正常 / DISBANDED 已解散'
        """,
        unique_keys=[["customer_id", "union_code"]],
    ),
    build_table(
        "club_info",
        "社团档案",
        "activity",
        """
        club_code VARCHAR(64) NOT NULL '社团编码'
        club_name VARCHAR(128) NOT NULL '社团名称'
        club_type VARCHAR(32) NOT NULL 'ACADEMIC 学术 / SPORT 体育 / ART 艺术 / SERVICE 公益 / PROFESSIONAL 专业 / OTHER 其他'
        union_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '所属学生组织'
        leader_id INT UNSIGNED NOT NULL DEFAULT 0 '社长'
        member_count INT NOT NULL DEFAULT 0 '成员数'
        max_member INT NOT NULL DEFAULT 0 '人数上限'
        recruit_start DATE NULL '招新开始'
        recruit_end DATE NULL '招新结束'
        description VARCHAR(2000) NOT NULL DEFAULT '' '社团简介'
        status VARCHAR(32) NOT NULL 'ACTIVE 正常 / RECRUITING 招新中 / SUSPENDED 停办'
        """,
        unique_keys=[["customer_id", "club_code"]],
    ),
    build_table(
        "club_member",
        "社员",
        "activity",
        """
        club_id BIGINT UNSIGNED NOT NULL '社团 ID'
        user_id INT UNSIGNED NOT NULL '成员'
        member_role VARCHAR(32) NOT NULL 'MEMBER 普通成员 / LEADER 社长 / VICE 副会长'
        join_date DATE NOT NULL '入社日期'
        status VARCHAR(32) NOT NULL 'ACTIVE 在册 / QUIT 已退社'
        """,
        indexes=[Index("idx_clubmember_club", ["club_id"])],
        unique_keys=[["club_id", "user_id"]],
    ),
    # ---------------- D16 数据预警 ----------------
    build_table(
        "dwt_indicator",
        "指标定义",
        "databoard",
        """
        indicator_code VARCHAR(64) NOT NULL '指标编码'
        indicator_name VARCHAR(128) NOT NULL '指标名称'
        domain_code VARCHAR(64) NOT NULL '所属域'
        data_source VARCHAR(64) NOT NULL DEFAULT '' '数据来源表'
        calc_type VARCHAR(32) NOT NULL 'COUNT 计数 / SUM 求和 / AVG 平均 / RATIO 比率 / CUSTOM 自定义'
        calc_expr VARCHAR(1000) NOT NULL DEFAULT '' '计算表达式'
        unit VARCHAR(32) NOT NULL DEFAULT '' '计量单位'
        compare_type VARCHAR(32) NOT NULL DEFAULT 'YOY' '同比 / 环比 / 目标值 / 无'
        target_value DECIMAL(18,4) NOT NULL DEFAULT 0 '目标值'
        warn_threshold DECIMAL(18,4) NOT NULL DEFAULT 0 '预警阈值'
        dimension VARCHAR(32) NOT NULL 'CAMPUS 校区 / ORG 组织 / CLASS 班级 / STUDENT 学生 / TEACHER 教师'
        refresh_cycle VARCHAR(32) NOT NULL DEFAULT 'DAY' '刷新周期'
        status VARCHAR(32) NOT NULL 'ACTIVE 启用 / DISABLED 停用'
        """,
        unique_keys=[["customer_id", "indicator_code"]],
    ),
    build_table(
        "dwt_report",
        "报表定义",
        "databoard",
        """
        report_code VARCHAR(64) NOT NULL '报表编码'
        report_name VARCHAR(128) NOT NULL '报表名称'
        report_type VARCHAR(32) NOT NULL 'TABLE 表格 / CHART 图表 / DASHBOARD 驾驶舱'
        domain_code VARCHAR(64) NOT NULL '所属域'
        query_config JSON NULL '查询配置：数据源、维度、度量、过滤'
        layout_json JSON NULL '布局配置'
        permission_code VARCHAR(128) NOT NULL DEFAULT '' '访问权限码'
        status VARCHAR(32) NOT NULL 'ACTIVE 启用 / DISABLED 停用'
        """,
        unique_keys=[["customer_id", "report_code"]],
    ),
    build_table(
        "dwt_warn_rule",
        "预警规则",
        "databoard",
        """
        rule_name VARCHAR(128) NOT NULL '规则名称'
        warn_type VARCHAR(32) NOT NULL 'ACADEMIC 学业 / AID 资助 / PSYCH 心理 / SAFETY 安全 / PHYSICAL 体质 / ATTENDANCE 考勤 / METRIC 指标 / EVENT 事件 / OTHER 其他'
        indicator_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '关联指标 ID'
        condition_expr VARCHAR(1000) NOT NULL DEFAULT '' '触发条件表达式'
        warn_level VARCHAR(32) NOT NULL 'LOW 提示 / MEDIUM 警告 / HIGH 严重'
        notify_channel VARCHAR(255) NOT NULL DEFAULT '' '通知渠道，逗号分隔'
        notify_role VARCHAR(255) NOT NULL DEFAULT '' '通知角色'
        status VARCHAR(32) NOT NULL 'ACTIVE 启用 / DISABLED 停用'
        """,
    ),
    build_table(
        "dwt_warn_record",
        "预警记录",
        "databoard",
        """
        rule_id BIGINT UNSIGNED NOT NULL '规则 ID'
        warn_type VARCHAR(32) NOT NULL '预警类型'
        warn_level VARCHAR(32) NOT NULL '预警级别'
        target_type VARCHAR(32) NOT NULL 'STUDENT 学生 / CLASS 班级 / TEACHER 教师 / ORG 组织'
        target_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '预警对象 ID'
        target_name VARCHAR(128) NOT NULL DEFAULT '' '对象名称快照'
        warn_content VARCHAR(1000) NOT NULL DEFAULT '' '预警内容'
        trigger_value DECIMAL(18,4) NOT NULL DEFAULT 0 '触发值'
        threshold_value DECIMAL(18,4) NOT NULL DEFAULT 0 '阈值'
        warn_date DATE NOT NULL '预警日期'
        handle_status VARCHAR(32) NOT NULL 'PENDING 待处理 / HANDLING 干预中 / CLOSED 已关闭'
        handle_user_id INT UNSIGNED NOT NULL DEFAULT 0 '干预人'
        handle_time DATETIME NULL '干预时间'
        handle_result VARCHAR(1000) NOT NULL DEFAULT '' '干预结果'
        """,
        indexes=[
            Index("idx_warnrecord_type", ["warn_type", "handle_status"]),
            Index("idx_warnrecord_target", ["target_type", "target_id"]),
        ],
    ),
    build_table(
        "dwt_dashboard",
        "驾驶舱配置",
        "databoard",
        """
        dashboard_code VARCHAR(64) NOT NULL '看板编码'
        dashboard_name VARCHAR(128) NOT NULL '看板名称'
        scope_type VARCHAR(32) NOT NULL 'CAMPUS 校区 / ORG 组织 / SCHOOL 全校 / ROLE 角色'
        scope_value VARCHAR(255) NOT NULL DEFAULT '' '范围取值'
        layout_json JSON NULL '卡片布局配置'
        role_codes VARCHAR(500) NOT NULL DEFAULT '' '可见角色，逗号分隔'
        status VARCHAR(32) NOT NULL 'ACTIVE 启用 / DISABLED 停用'
        """,
        unique_keys=[["customer_id", "dashboard_code"]],
    ),
    # ---------------- D17 消息 ----------------
    build_table(
        "msg_template",
        "消息模板",
        "message",
        """
        template_code VARCHAR(64) NOT NULL '模板编码，同租户内唯一'
        template_name VARCHAR(128) NOT NULL '模板名称'
        biz_type VARCHAR(32) NOT NULL 'NOTICE 通知 / WARN 预警 / TODO 待办 / SYSTEM 系统'
        channel_type VARCHAR(32) NOT NULL 'SMS 短信 / WECHAT 微信 / WECOM 企业微信 / DINGTALK 钉钉 / MAIL 邮件 / INAPP 站内信'
        title_tpl VARCHAR(255) NOT NULL DEFAULT '' '标题模板'
        content_tpl TEXT NULL '内容模板，支持占位符'
        status VARCHAR(32) NOT NULL 'ACTIVE 启用 / DISABLED 停用'
        """,
        unique_keys=[["customer_id", "template_code"]],
    ),
    build_table(
        "msg_channel",
        "消息通道配置",
        "message",
        """
        channel_code VARCHAR(64) NOT NULL '通道编码'
        channel_name VARCHAR(128) NOT NULL '通道名称'
        channel_type VARCHAR(32) NOT NULL 'SMS 短信 / WECHAT 微信 / WECOM 企业微信 / DINGTALK 钉钉 / MAIL 邮件 / INAPP 站内信'
        config_json JSON NULL '通道配置：账号、密钥、回调地址'
        daily_limit INT NOT NULL DEFAULT 0 '日发送上限，0 不限'
        status VARCHAR(32) NOT NULL 'ACTIVE 启用 / DISABLED 停用'
        """,
        unique_keys=[["customer_id", "channel_code"]],
    ),
    build_table(
        "msg_task",
        "消息发送任务",
        "message",
        """
        task_name VARCHAR(128) NOT NULL '任务名称'
        template_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '模板 ID'
        channel_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '通道 ID'
        biz_type VARCHAR(32) NOT NULL DEFAULT '' '业务类型'
        biz_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '业务主键'
        receiver_ids VARCHAR(2000) NOT NULL DEFAULT '' '接收人列表'
        receiver_count INT NOT NULL DEFAULT 0 '接收人数'
        title VARCHAR(255) NOT NULL DEFAULT '' '发送标题'
        content TEXT NULL '发送内容'
        send_time DATETIME NULL '发送时间'
        success_count INT NOT NULL DEFAULT 0 '成功数'
        fail_count INT NOT NULL DEFAULT 0 '失败数'
        status VARCHAR(32) NOT NULL 'PENDING 待发送 / SENDING 发送中 / SUCCESS 已完成 / PARTIAL 部分失败 / FAILED 失败'
        """,
        indexes=[Index("idx_msgtask_status", ["status"])],
    ),
    build_table(
        "msg_record",
        "消息发送记录",
        "message",
        """
        task_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '任务 ID'
        template_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '模板 ID'
        receiver_id INT UNSIGNED NOT NULL DEFAULT 0 '接收人'
        receiver_name VARCHAR(128) NOT NULL DEFAULT '' '接收人姓名'
        receiver_contact VARCHAR(128) NOT NULL DEFAULT '' '接收地址（手机号/邮箱）'
        channel_type VARCHAR(32) NOT NULL '发送渠道'
        title VARCHAR(255) NOT NULL DEFAULT '' '标题'
        content TEXT NULL '内容'
        send_time DATETIME NOT NULL '发送时间'
        read_time DATETIME NULL '阅读时间'
        status VARCHAR(32) NOT NULL 'SUCCESS 成功 / FAILED 失败 / READ 已读'
        error_msg VARCHAR(500) NOT NULL DEFAULT '' '错误信息'
        """,
        indexes=[
            Index("idx_msgrecord_receiver", ["receiver_id", "status"]),
        ],
    ),
    build_table(
        "msg_subscription",
        "消息订阅配置",
        "message",
        """
        user_id INT UNSIGNED NOT NULL '订阅人'
        biz_type VARCHAR(32) NOT NULL '订阅的业务类型'
        biz_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '订阅的业务对象 ID，0 为全部'
        channel_type VARCHAR(32) NOT NULL '订阅渠道'
        notify_level VARCHAR(32) NOT NULL DEFAULT 'ALL' '通知级别：ALL 全部 / IMPORTANT 重要'
        status VARCHAR(32) NOT NULL 'ACTIVE 启用 / PAUSED 暂停'
        """,
        indexes=[Index("idx_msgsub_user", ["user_id"])],
        unique_keys=[["user_id", "biz_type", "biz_id", "channel_type"]],
    ),
    # ---------------- D18 在线资源 ----------------
    build_table(
        "edu_resource",
        "教学资源库",
        "resource",
        """
        resource_code VARCHAR(64) NOT NULL '资源编号'
        resource_name VARCHAR(255) NOT NULL '资源名称'
        resource_type VARCHAR(32) NOT NULL 'COURSEWARE 课件 / DOC 文档 / VIDEO 视频 / AUDIO 音频 / IMAGE 图片 / LINK 链接 / OTHER 其他'
        subject VARCHAR(64) NOT NULL DEFAULT '' '学科'
        stage VARCHAR(32) NOT NULL DEFAULT '' '学段'
        grade_range VARCHAR(64) NOT NULL DEFAULT '' '适用年级'
        file_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '文件 ID'
        file_size BIGINT NOT NULL DEFAULT 0 '文件大小'
        file_ext VARCHAR(32) NOT NULL DEFAULT '' '扩展名'
        duration INT NOT NULL DEFAULT 0 '时长（秒），音视频适用'
        cover_url VARCHAR(500) NOT NULL DEFAULT '' '封面地址'
        uploader_id INT UNSIGNED NOT NULL DEFAULT 0 '上传者'
        org_id_ref BIGINT UNSIGNED NOT NULL DEFAULT 0 '所属组织'
        download_count INT NOT NULL DEFAULT 0 '下载次数'
        view_count INT NOT NULL DEFAULT 0 '浏览次数'
        share_scope VARCHAR(32) NOT NULL 'ALL 全校 / ORG 组织 / CLASS 班级 / PRIVATE 私有'
        tags VARCHAR(500) NOT NULL DEFAULT '' '标签'
        status VARCHAR(32) NOT NULL 'DRAFT 草稿 / PUBLISHED 已发布 / ARCHIVED 已归档'
        publish_time DATETIME NULL '发布时间'
        """,
        indexes=[
            Index("idx_resource_type", ["resource_type", "status"]),
            Index("idx_resource_uploader", ["uploader_id"]),
        ],
        unique_keys=[["customer_id", "resource_code"]],
    ),
    build_table(
        "edu_question_bank",
        "题库",
        "resource",
        """
        question_code VARCHAR(64) NOT NULL '题目编号'
        subject VARCHAR(64) NOT NULL DEFAULT '' '学科'
        question_type VARCHAR(32) NOT NULL 'SINGLE 单选 / MULTI 多选 / TRUE_FALSE 判断 / FILL 填空 / SHORT 简答 / ESSAY 论述 / CALC 计算'
        content TEXT NOT NULL '题干'
        options_json JSON NULL '选项列表'
        answer TEXT NULL '标准答案'
        analysis TEXT NULL '解析'
        difficulty INT NOT NULL DEFAULT 3 '难度：1 易 2 较易 3 中 4 较难 5 难'
        knowledge_point VARCHAR(255) NOT NULL DEFAULT '' '知识点'
        source VARCHAR(128) NOT NULL DEFAULT '' '来源'
        uploader_id INT UNSIGNED NOT NULL DEFAULT 0 '上传者'
        use_count INT NOT NULL DEFAULT 0 '使用次数'
        status VARCHAR(32) NOT NULL 'DRAFT 草稿 / PUBLISHED 已发布 / DISABLED 停用'
        """,
        indexes=[Index("idx_qb_subject", ["subject", "question_type"])],
        unique_keys=[["customer_id", "question_code"]],
    ),
    build_table(
        "edu_online_course",
        "在线课程",
        "resource",
        """
        course_code VARCHAR(64) NOT NULL '课程编号'
        course_name VARCHAR(255) NOT NULL '课程名称'
        teacher_id INT UNSIGNED NOT NULL DEFAULT 0 '主讲教师'
        org_id_ref BIGINT UNSIGNED NOT NULL DEFAULT 0 '开课单位'
        cover_url VARCHAR(500) NOT NULL DEFAULT '' '封面地址'
        intro VARCHAR(2000) NOT NULL DEFAULT '' '课程简介'
        outline TEXT NULL '课程大纲'
        chapter_count INT NOT NULL DEFAULT 0 '章节数'
        student_count INT NOT NULL DEFAULT 0 '学习人数'
        total_minutes INT NOT NULL DEFAULT 0 '总时长（分钟）'
        start_date DATE NULL '开课日期'
        end_date DATE NULL '结课日期'
        status VARCHAR(32) NOT NULL 'DRAFT 草稿 / PUBLISHED 已发布 / ONGOING 进行中 / FINISHED 已结束'
        """,
        unique_keys=[["customer_id", "course_code"]],
    ),
    build_table(
        "edu_homework",
        "在线作业",
        "resource",
        """
        homework_title VARCHAR(255) NOT NULL '作业标题'
        online_course_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '关联在线课程'
        class_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '布置班级'
        teacher_id INT UNSIGNED NOT NULL DEFAULT 0 '布置教师'
        content TEXT NULL '作业内容'
        resource_ids VARCHAR(2000) NOT NULL DEFAULT '' '附件资源 ID 列表'
        question_ids VARCHAR(2000) NOT NULL DEFAULT '' '关联题目 ID 列表'
        assign_date DATETIME NOT NULL '布置时间'
        due_date DATETIME NOT NULL '截止时间'
        total_score DECIMAL(6,2) NOT NULL DEFAULT 100 '满分'
        submit_count INT NOT NULL DEFAULT 0 '提交数'
        status VARCHAR(32) NOT NULL 'DRAFT 草稿 / PUBLISHED 已发布 / CLOSED 已截止'
        """,
        indexes=[Index("idx_hw_class", ["class_id"])],
    ),
    build_table(
        "edu_homework_submit",
        "作业提交",
        "resource",
        """
        homework_id BIGINT UNSIGNED NOT NULL '作业 ID'
        student_id BIGINT UNSIGNED NOT NULL '学生 ID'
        content TEXT NULL '作答内容'
        file_ids VARCHAR(2000) NOT NULL DEFAULT '' '附件 ID 列表'
        submit_time DATETIME NULL '提交时间'
        score DECIMAL(6,2) NOT NULL DEFAULT 0 '得分'
        teacher_comment VARCHAR(1000) NOT NULL DEFAULT '' '教师评语'
        review_time DATETIME NULL '批改时间'
        reviewer_id INT UNSIGNED NOT NULL DEFAULT 0 '批改人'
        status VARCHAR(32) NOT NULL 'DRAFT 草稿 / SUBMITTED 已提交 / REVIEWED 已批改'
        """,
        indexes=[Index("idx_hwsub_hw", ["homework_id"])],
        unique_keys=[["homework_id", "student_id"]],
    ),
    build_table(
        "edu_wrong_question",
        "错题本",
        "resource",
        """
        student_id BIGINT UNSIGNED NOT NULL '学生'
        question_id BIGINT UNSIGNED NOT NULL '题目 ID'
        subject VARCHAR(64) NOT NULL DEFAULT '' '学科'
        wrong_reason VARCHAR(500) NOT NULL DEFAULT '' '错因分析'
        wrong_count INT NOT NULL DEFAULT 1 '错误次数'
        last_wrong_date DATE NOT NULL '最近错误日期'
        mastered TINYINT(1) NOT NULL DEFAULT 0 '是否已掌握'
        review_count INT NOT NULL DEFAULT 0 '复习次数'
        """,
        indexes=[Index("idx_wrong_student", ["student_id"])],
        unique_keys=[["student_id", "question_id"]],
    ),
    build_table(
        "edu_qa",
        "在线答疑",
        "resource",
        """
        question_user_id INT UNSIGNED NOT NULL '提问人'
        title VARCHAR(255) NOT NULL '问题标题'
        content TEXT NOT NULL '问题内容'
        course_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '关联课程'
        teacher_id INT UNSIGNED NOT NULL DEFAULT 0 '答疑教师'
        reply_count INT NOT NULL DEFAULT 0 '回复数'
        view_count INT NOT NULL DEFAULT 0 '浏览量'
        last_reply_time DATETIME NULL '最后回复时间'
        status VARCHAR(32) NOT NULL 'OPEN 待回复 / REPLIED 已回复 / CLOSED 已关闭'
        """,
        indexes=[Index("idx_qa_status", ["status"])],
    ),
    # ---------------- 日历 ----------------
    build_table(
        "cal_holiday",
        "节假日",
        "calendar",
        """
        holiday_name VARCHAR(128) NOT NULL '节假日名称'
        holiday_date DATE NOT NULL '日期'
        holiday_type VARCHAR(32) NOT NULL 'LEGAL 法定节假日 / TRADITIONAL 传统节日 / SCHOOL 校庆 / SPECIAL 特殊安排'
        day_type VARCHAR(32) NOT NULL 'OFF 放假 / WORK 调休上班'
        days INT NOT NULL DEFAULT 1 '放假天数'
        description VARCHAR(500) NOT NULL DEFAULT '' '说明'
        """,
        indexes=[Index("idx_holiday_date", ["holiday_date"])],
    ),
    build_table(
        "cal_schedule",
        "校历日程",
        "calendar",
        """
        schedule_title VARCHAR(255) NOT NULL '日程标题'
        schedule_type VARCHAR(32) NOT NULL 'CLASS 课程 / EXAM 考试 / ACTIVITY 活动 / MEETING 会议 / DEADLINE 截止 / OTHER 其他'
        start_time DATETIME NOT NULL '开始时间'
        end_time DATETIME NOT NULL '结束时间'
        space_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '地点空间'
        owner_user_id INT UNSIGNED NOT NULL DEFAULT 0 '负责人'
        org_id_ref BIGINT UNSIGNED NOT NULL DEFAULT 0 '所属组织'
        remind_before INT NOT NULL DEFAULT 0 '提前提醒分钟数'
        content VARCHAR(2000) NOT NULL DEFAULT '' '日程内容'
        status VARCHAR(32) NOT NULL 'DRAFT 草稿 / PUBLISHED 已发布 / CANCELED 已取消'
        """,
        indexes=[Index("idx_cal_time", ["start_time"])],
    ),
    build_table(
        "cal_attendance_period",
        "考勤时段",
        "calendar",
        """
        period_name VARCHAR(64) NOT NULL '时段名称'
        stage VARCHAR(32) NOT NULL DEFAULT '' '适用学段'
        start_time TIME NOT NULL '开始时间'
        end_time TIME NOT NULL '结束时间'
        late_grace_minutes INT NOT NULL DEFAULT 0 '迟到宽限分钟'
        early_grace_minutes INT NOT NULL DEFAULT 0 '早退宽限分钟'
        check_type VARCHAR(32) NOT NULL 'GATE 门禁 / FACE 人脸 / MANUAL 手工 / MIXED 混合'
        sort_no INT NOT NULL DEFAULT 0 '排序号'
        status VARCHAR(32) NOT NULL 'ACTIVE 启用 / DISABLED 停用'
        """,
    ),
]

TABLES = _TABLES
