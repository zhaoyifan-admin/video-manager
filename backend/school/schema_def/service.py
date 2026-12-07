"""D09 社区信息、D10 图书、D11 一卡通、D12 安防域表定义。"""
from __future__ import annotations

from ..core.meta import Index, build_table

_TABLES = [
    # ---------------- D09 校园社区与信息发布 ----------------
    build_table(
        "cms_notice",
        "校园公告",
        "cms",
        """
        notice_code VARCHAR(64) NOT NULL '公告编号'
        notice_title VARCHAR(255) NOT NULL '公告标题'
        notice_content MEDIUMTEXT NULL '公告正文'
        notice_type VARCHAR(32) NOT NULL 'NOTICE 通知 / ANNOUNCE 公告 / URGENT 紧急 / CAMPUS 校园活动'
        publish_scope VARCHAR(32) NOT NULL 'ALL 全校 / CAMPUS 校区 / ORG 组织 / CLASS 班级 / ROLE 角色 / USER 指定人员'
        org_id_ref BIGINT UNSIGNED NOT NULL DEFAULT 0 '发布组织'
        publisher_id INT UNSIGNED NOT NULL DEFAULT 0 '发布人'
        publish_date DATETIME NOT NULL '发布时间'
        top_flag TINYINT(1) NOT NULL DEFAULT 0 '是否置顶'
        need_read_confirm TINYINT(1) NOT NULL DEFAULT 0 '是否需要回执确认'
        attach_file_ids VARCHAR(1000) NOT NULL DEFAULT '' '附件 ID 列表'
        view_count INT NOT NULL DEFAULT 0 '浏览量'
        read_count INT NOT NULL DEFAULT 0 '已读数'
        status VARCHAR(32) NOT NULL DEFAULT 'PUBLISHED' 'DRAFT 草稿 / PUBLISHED 已发布 / WITHDRAWN 已撤回'
        """,
        indexes=[
            Index("idx_cmsnotice_scope", ["publish_scope", "status"]),
            Index("idx_cmsnotice_date", ["publish_date"]),
        ],
        unique_keys=[["customer_id", "notice_code"]],
    ),
    build_table(
        "cms_notice_target",
        "公告定向对象",
        "cms",
        """
        notice_id BIGINT UNSIGNED NOT NULL '公告 ID'
        target_type VARCHAR(32) NOT NULL 'USER 用户 / ROLE 角色 / ORG 组织 / CLASS 班级 / STUDENT 学生 / PARENT 家长'
        target_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '目标 ID'
        target_name VARCHAR(128) NOT NULL DEFAULT '' '目标名称快照'
        """,
        indexes=[Index("idx_cmstarget_notice", ["notice_id"])],
    ),
    build_table(
        "cms_notice_read",
        "公告回执",
        "cms",
        """
        notice_id BIGINT UNSIGNED NOT NULL '公告 ID'
        reader_id INT UNSIGNED NOT NULL '阅读人'
        read_time DATETIME NOT NULL '阅读时间'
        confirm_flag TINYINT(1) NOT NULL DEFAULT 0 '是否已确认回执'
        feedback VARCHAR(1000) NOT NULL DEFAULT '' '反馈意见'
        """,
        indexes=[Index("idx_cmsread_notice", ["notice_id"])],
        unique_keys=[["notice_id", "reader_id"]],
    ),
    build_table(
        "cms_board",
        "公告栏分组",
        "cms",
        """
        board_code VARCHAR(64) NOT NULL '分组编码'
        board_name VARCHAR(128) NOT NULL '分组名称'
        parent_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '父分组 ID'
        board_type VARCHAR(32) NOT NULL 'CAMPUS 校园 / DEPT 部门 / CLASS 班级 / CLUB 社团'
        sort_no INT NOT NULL DEFAULT 0 '排序号'
        status TINYINT(1) NOT NULL DEFAULT 1 '状态：1 启用 0 停用'
        """,
        unique_keys=[["customer_id", "board_code"]],
    ),
    build_table(
        "cms_topic",
        "论坛话题",
        "cms",
        """
        board_id BIGINT UNSIGNED NOT NULL '板块 ID'
        title VARCHAR(255) NOT NULL '话题标题'
        content MEDIUMTEXT NULL '话题正文'
        author_id INT UNSIGNED NOT NULL '作者'
        topic_type VARCHAR(32) NOT NULL 'DISCUSSION 讨论 / QUESTION 提问 / SHARE 分享 / ACTIVITY 活动'
        is_top TINYINT(1) NOT NULL DEFAULT 0 '是否置顶'
        is_essence TINYINT(1) NOT NULL DEFAULT 0 '是否精华'
        reply_count INT NOT NULL DEFAULT 0 '回复数'
        view_count INT NOT NULL DEFAULT 0 '浏览量'
        like_count INT NOT NULL DEFAULT 0 '点赞数'
        last_reply_time DATETIME NULL '最后回复时间'
        status VARCHAR(32) NOT NULL DEFAULT 'PUBLISHED' 'DRAFT 草稿 / PUBLISHED 已发布 / HIDDEN 已隐藏 / DELETED 已删除'
        """,
        indexes=[
            Index("idx_cmstopic_board", ["board_id", "status"]),
            Index("idx_cmstopic_author", ["author_id"]),
        ],
    ),
    build_table(
        "cms_comment",
        "论坛回复",
        "cms",
        """
        topic_id BIGINT UNSIGNED NOT NULL '话题 ID'
        parent_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '父回复 ID，0 为一级'
        content VARCHAR(2000) NOT NULL '回复内容'
        author_id INT UNSIGNED NOT NULL '作者'
        reply_user_id INT UNSIGNED NOT NULL DEFAULT 0 '被回复人'
        like_count INT NOT NULL DEFAULT 0 '点赞数'
        status VARCHAR(32) NOT NULL DEFAULT 'PUBLISHED' 'PUBLISHED 已发布 / HIDDEN 已隐藏 / DELETED 已删除'
        """,
        indexes=[Index("idx_cmscomment_topic", ["topic_id"])],
    ),
    build_table(
        "cms_reaction",
        "点赞记录",
        "cms",
        """
        target_type VARCHAR(32) NOT NULL 'TOPIC 话题 / COMMENT 回复'
        target_id BIGINT UNSIGNED NOT NULL '目标 ID'
        user_id INT UNSIGNED NOT NULL '用户'
        reaction_type VARCHAR(32) NOT NULL 'LIKE 点赞 / STAR 收藏'
        """,
        indexes=[Index("idx_cmsreaction_target", ["target_type", "target_id"])],
        unique_keys=[["target_type", "target_id", "user_id", "reaction_type"]],
    ),
    build_table(
        "cms_report",
        "内容举报",
        "cms",
        """
        target_type VARCHAR(32) NOT NULL 'TOPIC 话题 / COMMENT 回复 / NOTICE 公告'
        target_id BIGINT UNSIGNED NOT NULL '目标 ID'
        reporter_id INT UNSIGNED NOT NULL '举报人'
        report_reason VARCHAR(1000) NOT NULL '举报理由'
        report_type VARCHAR(32) NOT NULL 'SPAM 广告 / PORN 色情 / ILLEGAL 违法 / OTHER 其他'
        handle_result VARCHAR(500) NOT NULL DEFAULT '' '处理结果'
        handler_id INT UNSIGNED NOT NULL DEFAULT 0 '处理人'
        handle_time DATETIME NULL '处理时间'
        status VARCHAR(32) NOT NULL DEFAULT 'PENDING' 'PENDING 待处理 / ACCEPTED 已受理 / REJECTED 已驳回'
        """,
        indexes=[Index("idx_cmsreport_status", ["status"])],
    ),
    build_table(
        "cms_sensitive",
        "敏感词库",
        "cms",
        """
        word VARCHAR(128) NOT NULL '敏感词'
        word_type VARCHAR(32) NOT NULL 'POLICY 政治 / PORN 色情 / VIOLENCE 暴力 / AD 广告 / OTHER 其他'
        replace_word VARCHAR(128) NOT NULL DEFAULT '' '替换词'
        level TINYINT(1) NOT NULL DEFAULT 1 '处理级别：1 提示 2 屏蔽 3 禁止发布'
        status TINYINT(1) NOT NULL DEFAULT 1 '状态：1 启用 0 停用'
        """,
        unique_keys=[["customer_id", "word"]],
    ),
    build_table(
        "cms_alumnus",
        "校友档案",
        "cms",
        """
        alumnus_no VARCHAR(64) NOT NULL '校友编号'
        name VARCHAR(128) NOT NULL '姓名'
        gender VARCHAR(8) NOT NULL DEFAULT '' '性别'
        enroll_year INT NOT NULL '入学年份'
        graduate_year INT NOT NULL DEFAULT 0 '毕业年份'
        class_name VARCHAR(128) NOT NULL DEFAULT '' '班级'
        major_name VARCHAR(128) NOT NULL DEFAULT '' '专业'
        current_company VARCHAR(255) NOT NULL DEFAULT '' '当前单位'
        current_position VARCHAR(128) NOT NULL DEFAULT '' '现任职务'
        current_city VARCHAR(64) NOT NULL DEFAULT '' '所在城市'
        contact_phone VARCHAR(32) NOT NULL DEFAULT '' '联系电话'
        email VARCHAR(128) NOT NULL DEFAULT '' '电子邮箱'
        status VARCHAR(32) NOT NULL DEFAULT 'ACTIVE' 'ACTIVE 有效 / ARCHIVED 归档'
        """,
        unique_keys=[["customer_id", "alumnus_no"]],
    ),
    # ---------------- D10 图书 ----------------
    build_table(
        "lib_book",
        "馆藏图书",
        "library",
        """
        isbn VARCHAR(64) NOT NULL 'ISBN'
        book_name VARCHAR(255) NOT NULL '书名'
        author VARCHAR(255) NOT NULL DEFAULT '' '作者'
        publisher VARCHAR(128) NOT NULL DEFAULT '' '出版社'
        publish_date DATE NULL '出版日期'
        category_code VARCHAR(64) NOT NULL DEFAULT '' '分类号'
        category_name VARCHAR(128) NOT NULL DEFAULT '' '分类名称'
        price DECIMAL(10,2) NOT NULL DEFAULT 0 '定价'
        language VARCHAR(32) NOT NULL DEFAULT 'ZH' '语种'
        summary VARCHAR(2000) NOT NULL DEFAULT '' '简介'
        """,
        indexes=[Index("idx_libbook_name", ["book_name"])],
        unique_keys=[["customer_id", "isbn"]],
    ),
    build_table(
        "lib_copy",
        "馆藏副本",
        "library",
        """
        book_id BIGINT UNSIGNED NOT NULL '图书 ID'
        copy_no VARCHAR(64) NOT NULL '索书号'
        barcode VARCHAR(64) NOT NULL DEFAULT '' '条码'
        shelf_no VARCHAR(64) NOT NULL DEFAULT '' '馆藏位置'
        status VARCHAR(32) NOT NULL 'ON_SHELF 在架 / BORROWED 借出 / LOST 遗失 / REPAIR 维修 / SCRAPPED 报废'
        acquire_date DATE NULL '入藏日期'
        price DECIMAL(10,2) NOT NULL DEFAULT 0 '入藏价'
        """,
        indexes=[Index("idx_libcopy_book", ["book_id"])],
        unique_keys=[["customer_id", "copy_no"]],
    ),
    build_table(
        "lib_lend",
        "借阅记录",
        "library",
        """
        copy_id BIGINT UNSIGNED NOT NULL '副本 ID'
        reader_id INT UNSIGNED NOT NULL '读者 user_id'
        lend_date DATE NOT NULL '借出日期'
        due_date DATE NOT NULL '应还日期'
        return_date DATE NULL '归还日期'
        renew_count INT NOT NULL DEFAULT 0 '续借次数'
        overdue_days INT NOT NULL DEFAULT 0 '逾期天数'
        fine_amount DECIMAL(10,2) NOT NULL DEFAULT 0 '滞纳金'
        status VARCHAR(32) NOT NULL 'BORROWED 借出中 / RETURNED 已归还 / OVERDUE 逾期 / LOST 遗失'
        """,
        indexes=[
            Index("idx_liblend_reader", ["reader_id", "status"]),
            Index("idx_liblend_copy", ["copy_id"]),
        ],
    ),
    build_table(
        "lib_reserve",
        "预约记录",
        "library",
        """
        book_id BIGINT UNSIGNED NOT NULL '图书 ID'
        reader_id INT UNSIGNED NOT NULL '读者'
        reserve_date DATETIME NOT NULL '预约时间'
        queue_no INT NOT NULL DEFAULT 1 '排队序号'
        status VARCHAR(32) NOT NULL 'WAITING 等待中 / AVAILABLE 可借 / FULFILLED 已取书 / CANCELED 已取消'
        """,
        indexes=[Index("idx_libreserve_book", ["book_id"])],
    ),
    build_table(
        "lib_seat",
        "自习座位",
        "library",
        """
        seat_code VARCHAR(64) NOT NULL '座位编码'
        space_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '所在空间'
        floor_no INT NOT NULL DEFAULT 1 '楼层'
        seat_row INT NOT NULL DEFAULT 0 '排'
        seat_col INT NOT NULL DEFAULT 0 '列'
        seat_type VARCHAR(32) NOT NULL 'NORMAL 普通 / WINDOW 靠窗 / POWER 带插座 / VIP 静音区'
        has_power TINYINT(1) NOT NULL DEFAULT 0 '是否有插座'
        has_network TINYINT(1) NOT NULL DEFAULT 0 '是否覆盖网络'
        status VARCHAR(32) NOT NULL DEFAULT 'FREE' 'FREE 空闲 / OCCUPIED 占用 / MAINTENANCE 维护'
        """,
        unique_keys=[["customer_id", "seat_code"]],
    ),
    build_table(
        "lib_seat_booking",
        "座位预约",
        "library",
        """
        seat_id BIGINT UNSIGNED NOT NULL '座位 ID'
        reader_id INT UNSIGNED NOT NULL '读者'
        booking_date DATE NOT NULL '预约日期'
        start_time TIME NOT NULL '开始时间'
        end_time TIME NOT NULL '结束时间'
        status VARCHAR(32) NOT NULL 'RESERVED 已预约 / USED 已使用 / CANCELED 已取消 / NO_SHOW 未到'
        """,
        indexes=[Index("idx_libseatbk_seat", ["seat_id", "booking_date"])],
    ),
    build_table(
        "lib_reader",
        "读者证",
        "library",
        """
        reader_id INT UNSIGNED NOT NULL '读者 user_id'
        card_no VARCHAR(64) NOT NULL '读者证号'
        reader_type VARCHAR(32) NOT NULL 'STUDENT 学生 / TEACHER 教师 / STAFF 职工 / ALUM 校友 / PUBLIC 社会读者'
        max_books INT NOT NULL DEFAULT 10 '最大借阅量'
        max_days INT NOT NULL DEFAULT 30 '最长借期（天）'
        deposit_amount DECIMAL(10,2) NOT NULL DEFAULT 0 '押金'
        borrow_count INT NOT NULL DEFAULT 0 '当前借阅数'
        overdue_count INT NOT NULL DEFAULT 0 '当前逾期数'
        status VARCHAR(32) NOT NULL 'ACTIVE 正常 / SUSPENDED 暂停 / LOST 挂失 / EXPIRED 过期'
        issue_date DATE NULL '发证日期'
        expire_date DATE NULL '有效期至'
        """,
        unique_keys=[["customer_id", "card_no"]],
    ),
    build_table(
        "lib_purchase",
        "荐购与采购",
        "library",
        """
        book_name VARCHAR(255) NOT NULL '书名'
        isbn VARCHAR(64) NOT NULL DEFAULT '' 'ISBN'
        publisher VARCHAR(128) NOT NULL DEFAULT '' '出版社'
        price DECIMAL(10,2) NOT NULL DEFAULT 0 '预估价格'
        apply_user_id INT UNSIGNED NOT NULL '荐购人'
        apply_reason VARCHAR(1000) NOT NULL DEFAULT '' '荐购理由'
        apply_date DATE NOT NULL '荐购日期'
        purchase_user_id INT UNSIGNED NOT NULL DEFAULT 0 '采购人'
        purchase_date DATE NULL '采购日期'
        quantity INT NOT NULL DEFAULT 1 '数量'
        status VARCHAR(32) NOT NULL 'PENDING 待审 / APPROVED 已批准 / ORDERED 已订购 / RECEIVED 已到货 / REJECTED 已驳回'
        """,
        indexes=[Index("idx_libpurchase_status", ["status"])],
    ),
    # ---------------- D11 一卡通 ----------------
    build_table(
        "ecard_account",
        "一卡通账户",
        "ecard",
        """
        card_no VARCHAR(64) NOT NULL '卡号'
        holder_user_id INT UNSIGNED NOT NULL DEFAULT 0 '持卡人 user_id'
        holder_name VARCHAR(128) NOT NULL DEFAULT '' '持卡人姓名'
        holder_type VARCHAR(32) NOT NULL 'STUDENT 学生 / TEACHER 教职工 / STAFF 职工 / ALUM 校友'
        balance DECIMAL(14,2) NOT NULL DEFAULT 0 '账户余额'
        credit_limit DECIMAL(14,2) NOT NULL DEFAULT 0 '信用额度'
        campus_id_ref INT UNSIGNED NOT NULL DEFAULT 0 '所属校区'
        status VARCHAR(32) NOT NULL 'ACTIVE 正常 / LOST 挂失 / FROZEN 冻结 / CLOSED 销户 / EXPIRED 过期'
        open_date DATE NULL '开户日期'
        expire_date DATE NULL '有效期至'
        """,
        indexes=[Index("idx_ecard_user", ["holder_user_id"])],
        unique_keys=[["customer_id", "card_no"]],
    ),
    build_table(
        "ecard_topup",
        "充值记录",
        "ecard",
        """
        card_no VARCHAR(64) NOT NULL '卡号'
        topup_no VARCHAR(64) NOT NULL '充值流水号'
        amount DECIMAL(14,2) NOT NULL DEFAULT 0 '充值金额'
        gift_amount DECIMAL(14,2) NOT NULL DEFAULT 0 '赠送金额'
        pay_method VARCHAR(32) NOT NULL 'CASH 现金 / WECHAT 微信 / ALIPAY 支付宝 / BANK 网银 / TRANSFER 财务转账'
        topup_time DATETIME NOT NULL '充值时间'
        operator_id INT UNSIGNED NOT NULL DEFAULT 0 '操作人'
        status VARCHAR(32) NOT NULL 'SUCCESS 成功 / REFUND 已退 / FAILED 失败'
        """,
        unique_keys=[["customer_id", "topup_no"]],
    ),
    build_table(
        "ecard_txn",
        "消费流水",
        "ecard",
        """
        txn_no VARCHAR(64) NOT NULL '交易流水号'
        card_no VARCHAR(64) NOT NULL '卡号'
        merchant_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '商户'
        merchant_name VARCHAR(128) NOT NULL DEFAULT '' '商户名称快照'
        txn_type VARCHAR(32) NOT NULL 'CONSUME 消费 / REFUND 退款 / DEPOSIT 存入 / WITHDRAW 圈存 / OTHER 其他'
        amount DECIMAL(14,2) NOT NULL DEFAULT 0 '交易金额'
        balance_after DECIMAL(14,2) NOT NULL DEFAULT 0 '交易后余额'
        txn_time DATETIME NOT NULL '交易时间'
        device_no VARCHAR(64) NOT NULL DEFAULT '' '设备号'
        space_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '发生空间'
        status VARCHAR(32) NOT NULL 'SUCCESS 成功 / FAILED 失败 / REVERSED 已冲正'
        """,
        indexes=[
            Index("idx_ecardtxn_card", ["card_no", "txn_time"]),
            Index("idx_ecardtxn_merchant", ["merchant_id"]),
        ],
        unique_keys=[["customer_id", "txn_no"]],
    ),
    build_table(
        "ecard_subsidy",
        "补贴发放",
        "ecard",
        """
        card_no VARCHAR(64) NOT NULL '卡号'
        subsidy_type VARCHAR(32) NOT NULL 'MEAL 餐补 / TRAVEL 车补 / HOLIDAY 节日补助 / SPECIAL 专项补助'
        subsidy_name VARCHAR(128) NOT NULL '补贴项目名称'
        amount DECIMAL(14,2) NOT NULL DEFAULT 0 '补贴金额'
        grant_date DATE NOT NULL '发放日期'
        grant_user_id INT UNSIGNED NOT NULL DEFAULT 0 '发放人'
        valid_start DATE NULL '有效期起'
        valid_end DATE NULL '有效期止'
        status VARCHAR(32) NOT NULL 'GRANTED 已发放 / USED 已使用 / EXPIRED 已过期'
        """,
        indexes=[Index("idx_ecardsub_card", ["card_no"])],
    ),
    build_table(
        "ecard_limit",
        "消费限额规则",
        "ecard",
        """
        limit_name VARCHAR(128) NOT NULL '规则名称'
        scope_type VARCHAR(32) NOT NULL 'ALL 全体 / CARD 指定卡 / MERCHANT 指定商户 / CATEGORY 消费类别'
        scope_value VARCHAR(500) NOT NULL DEFAULT '' '范围取值'
        limit_type VARCHAR(32) NOT NULL 'PER_TXN 单笔 / PER_DAY 每日 / PER_MONTH 每月'
        limit_amount DECIMAL(14,2) NOT NULL DEFAULT 0 '限额金额'
        warn_threshold DECIMAL(5,2) NOT NULL DEFAULT 80 '预警阈值（百分比）'
        status VARCHAR(32) NOT NULL DEFAULT 'ACTIVE' 'ACTIVE 启用 / STOPPED 停用'
        """,
    ),
    build_table(
        "ecard_merchant",
        "商户",
        "ecard",
        """
        merchant_code VARCHAR(64) NOT NULL '商户编码'
        merchant_name VARCHAR(128) NOT NULL '商户名称'
        merchant_type VARCHAR(32) NOT NULL 'DINING 餐饮 / RETAIL 零售 / BOOKSTORE 书店 / CANTEEN 食堂 / SUPERMARKET 超市 / CAFE 咖啡吧 / PHARMACY 药房 / OTHER 其他'
        space_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '所在空间'
        canteen_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '所属食堂'
        manager_id INT UNSIGNED NOT NULL DEFAULT 0 '负责人'
        settle_cycle VARCHAR(32) NOT NULL DEFAULT 'DAILY' '结算周期：DAILY / WEEKLY / MONTHLY'
        status VARCHAR(32) NOT NULL 'ACTIVE 正常 / SUSPENDED 停用'
        """,
        unique_keys=[["customer_id", "merchant_code"]],
    ),
    build_table(
        "ecard_reconcile",
        "对账记录",
        "ecard",
        """
        reconcile_date DATE NOT NULL '对账日期'
        merchant_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '商户 ID'
        total_count INT NOT NULL DEFAULT 0 '交易笔数'
        total_amount DECIMAL(14,2) NOT NULL DEFAULT 0 '交易总额'
        system_amount DECIMAL(14,2) NOT NULL DEFAULT 0 '系统应结金额'
        actual_amount DECIMAL(14,2) NOT NULL DEFAULT 0 '实际结算金额'
        diff_amount DECIMAL(14,2) NOT NULL DEFAULT 0 '差异金额'
        diff_reason VARCHAR(500) NOT NULL DEFAULT '' '差异原因'
        auditor_id INT UNSIGNED NOT NULL DEFAULT 0 '对账人'
        status VARCHAR(32) NOT NULL 'PENDING 待对账 / BALANCED 已平 / DIFF 有差异 / CONFIRMED 已确认'
        """,
        indexes=[Index("idx_ecardrec_date", ["reconcile_date"])],
    ),
    # ---------------- D12 安防 ----------------
    build_table(
        "sec_device",
        "安防设备",
        "security",
        """
        device_code VARCHAR(64) NOT NULL '设备编号'
        device_name VARCHAR(128) NOT NULL '设备名称'
        device_type VARCHAR(32) NOT NULL 'CAMERA 摄像机 / ACCESS 门禁 / GATE 闸机 / ALARM 报警器 / FIRE 烟感 / PATROL 巡更点 / OTHER 其他'
        space_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '安装位置'
        vendor VARCHAR(128) NOT NULL DEFAULT '' '厂商'
        model VARCHAR(128) NOT NULL DEFAULT '' '型号'
        ip_address VARCHAR(64) NOT NULL DEFAULT '' 'IP 地址'
        online_status TINYINT(1) NOT NULL DEFAULT 1 '在线状态'
        last_heartbeat DATETIME NULL '最近心跳时间'
        install_date DATE NULL '安装日期'
        status VARCHAR(32) NOT NULL 'ACTIVE 启用 / REPAIR 维修中 / SCRAPPED 已报废'
        """,
        unique_keys=[["customer_id", "device_code"]],
    ),
    build_table(
        "sec_access_log",
        "门禁记录",
        "security",
        """
        device_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '门禁设备 ID'
        card_no VARCHAR(64) NOT NULL DEFAULT '' '卡号'
        user_id INT UNSIGNED NOT NULL DEFAULT 0 '通行人'
        user_name VARCHAR(128) NOT NULL DEFAULT '' '通行人姓名快照'
        space_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '通行空间'
        access_time DATETIME NOT NULL '通行时间'
        direction VARCHAR(16) NOT NULL 'IN 入 / OUT 出'
        access_type VARCHAR(32) NOT NULL 'CARD 卡 / FACE 人脸 / QR 二维码 / MANUAL 手动'
        access_result VARCHAR(32) NOT NULL 'ALLOW 放行 / DENY 拒绝'
        fail_reason VARCHAR(255) NOT NULL DEFAULT '' '拒绝原因'
        """,
        indexes=[
            Index("idx_seclog_time", ["access_time"]),
            Index("idx_seclog_user", ["user_id"]),
        ],
    ),
    build_table(
        "sec_visitor",
        "访客登记",
        "security",
        """
        visitor_name VARCHAR(128) NOT NULL '访客姓名'
        id_card VARCHAR(64) NOT NULL DEFAULT '' '证件号'
        phone VARCHAR(32) NOT NULL DEFAULT '' '联系电话'
        visit_reason VARCHAR(500) NOT NULL DEFAULT '' '来访事由'
        host_user_id INT UNSIGNED NOT NULL DEFAULT 0 '被访人'
        host_org_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '被访部门'
        visit_space_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '来访区域'
        arrive_time DATETIME NOT NULL '到达时间'
        leave_time DATETIME NULL '离开时间'
        plate_no VARCHAR(32) NOT NULL DEFAULT '' '车牌号'
        plate_pic_url VARCHAR(500) NOT NULL DEFAULT '' '车牌照片'
        id_pic_url VARCHAR(500) NOT NULL DEFAULT '' '证件照片'
        status VARCHAR(32) NOT NULL 'PENDING 待登记 / VISITING 在访 / LEFT 已离开 / CANCELED 已取消'
        operator_id INT UNSIGNED NOT NULL DEFAULT 0 '登记人'
        """,
        indexes=[Index("idx_visitor_time", ["arrive_time"])],
    ),
    build_table(
        "sec_patrol",
        "巡更值班",
        "security",
        """
        patrol_name VARCHAR(128) NOT NULL '巡更任务名称'
        route_name VARCHAR(255) NOT NULL DEFAULT '' '巡更路线'
        patrol_user_id INT UNSIGNED NOT NULL DEFAULT 0 '巡更人'
        shift_type VARCHAR(32) NOT NULL 'DAY 白班 / NIGHT 夜班'
        start_time DATETIME NOT NULL '开始时间'
        end_time DATETIME NULL '结束时间'
        check_point_count INT NOT NULL DEFAULT 0 '检查点数量'
        checked_count INT NOT NULL DEFAULT 0 '已检查点数'
        abnormal_count INT NOT NULL DEFAULT 0 '异常点数'
        status VARCHAR(32) NOT NULL 'PLANNED 已排班 / DOING 进行中 / DONE 已完成 / ABNORMAL 有异常'
        """,
        indexes=[Index("idx_patrol_time", ["start_time"])],
    ),
    build_table(
        "sec_hazard",
        "消防隐患",
        "security",
        """
        hazard_type VARCHAR(32) NOT NULL 'FIRE 消防 / ELECTRIC 电气 / EQUIP 设备 / STRUCTURE 建筑 / OTHER 其他'
        hazard_level VARCHAR(32) NOT NULL 'LOW 一般 / MEDIUM 较大 / HIGH 重大'
        space_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '隐患位置'
        description VARCHAR(1000) NOT NULL DEFAULT '' '隐患描述'
        discover_user_id INT UNSIGNED NOT NULL DEFAULT 0 '发现人'
        discover_date DATE NOT NULL '发现日期'
        rectify_deadline DATE NULL '整改期限'
        rectify_user_id INT UNSIGNED NOT NULL DEFAULT 0 '整改责任人'
        rectify_result VARCHAR(1000) NOT NULL DEFAULT '' '整改结果'
        rectify_date DATE NULL '整改日期'
        status VARCHAR(32) NOT NULL 'PENDING 待整改 / RECTIFYING 整改中 / RECTIFIED 已整改 / OVERDUE 已逾期'
        """,
        indexes=[Index("idx_hazard_status", ["status"])],
    ),
    build_table(
        "sec_emergency",
        "应急预案",
        "security",
        """
        emergency_name VARCHAR(255) NOT NULL '预案名称'
        emergency_type VARCHAR(32) NOT NULL 'FIRE 火灾 / EARTHQUAKE 地震 / FLOOD 洪水 / PUBLIC 公共卫生 / SECURITY 治安 / OTHER 其他'
        level_name VARCHAR(32) NOT NULL DEFAULT '' '预警级别'
        plan_content MEDIUMTEXT NULL '预案正文'
        duty_person VARCHAR(500) NOT NULL DEFAULT '' '责任人'
        duty_phone VARCHAR(128) NOT NULL DEFAULT '' '应急电话'
        drill_date DATE NULL '最近演练日期'
        next_drill_date DATE NULL '下次演练日期'
        status VARCHAR(32) NOT NULL 'ACTIVE 有效 / ARCHIVED 归档'
        """,
    ),
    build_table(
        "sec_incident",
        "安全事件",
        "security",
        """
        incident_title VARCHAR(255) NOT NULL '事件标题'
        incident_type VARCHAR(32) NOT NULL 'ACCIDENT 事故 / INJURY 伤害 / THEFT 盗窃 / FIGHT 打架 / OTHER 其他'
        incident_level VARCHAR(32) NOT NULL 'LOW 一般 / MEDIUM 较大 / HIGH 重大'
        space_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '发生位置'
        occur_time DATETIME NOT NULL '发生时间'
        reporter_id INT UNSIGNED NOT NULL DEFAULT 0 '上报人'
        description VARCHAR(2000) NOT NULL DEFAULT '' '事件描述'
        handle_result VARCHAR(2000) NOT NULL DEFAULT '' '处理结果'
        handler_id INT UNSIGNED NOT NULL DEFAULT 0 '处理人'
        handle_time DATETIME NULL '处理时间'
        flow_instance_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '流程实例 ID'
        status VARCHAR(32) NOT NULL 'REPORTED 已上报 / HANDLING 处理中 / CLOSED 已结案'
        """,
        indexes=[Index("idx_incident_time", ["occur_time"])],
    ),
]

TABLES = _TABLES
