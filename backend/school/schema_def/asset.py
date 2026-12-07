"""D07 资产采购、D14 餐饮交通、D15 财务域表定义。"""
from __future__ import annotations

from ..core.meta import Index, build_table

_TABLES = [
    # ---------------- 资产 ----------------
    build_table(
        "ast_category",
        "资产分类",
        "asset",
        """
        category_code VARCHAR(64) NOT NULL '分类编码'
        category_name VARCHAR(128) NOT NULL '分类名称'
        parent_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '父分类 ID'
        fixed_flag TINYINT(1) NOT NULL DEFAULT 1 '是否固定资产'
        depreciation_years INT NOT NULL DEFAULT 0 '折旧年限'
        salvage_rate DECIMAL(5,2) NOT NULL DEFAULT 0 '残值率（百分比）'
        ancestor_path VARCHAR(500) NOT NULL DEFAULT '' '祖级路径'
        sort_no INT NOT NULL DEFAULT 0 '排序号'
        status TINYINT(1) NOT NULL DEFAULT 1 '状态：1 启用 0 停用'
        """,
        unique_keys=[["customer_id", "category_code"]],
    ),
    build_table(
        "ast_item",
        "资产台账",
        "asset",
        """
        asset_code VARCHAR(64) NOT NULL '资产编号'
        asset_name VARCHAR(255) NOT NULL '资产名称'
        category_id BIGINT UNSIGNED NOT NULL '资产分类 ID'
        org_id_ref BIGINT UNSIGNED NOT NULL DEFAULT 0 '使用部门'
        space_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '存放空间'
        brand VARCHAR(128) NOT NULL DEFAULT '' '品牌'
        model VARCHAR(128) NOT NULL DEFAULT '' '规格型号'
        serial_no VARCHAR(128) NOT NULL DEFAULT '' '序列号'
        price DECIMAL(14,2) NOT NULL DEFAULT 0 '资产原值'
        net_value DECIMAL(14,2) NOT NULL DEFAULT 0 '资产净值'
        unit VARCHAR(32) NOT NULL DEFAULT '' '计量单位'
        quantity DECIMAL(12,2) NOT NULL DEFAULT 0 '数量'
        purchase_date DATE NULL '购置日期'
        start_use_date DATE NULL '启用日期'
        custodian_id INT UNSIGNED NOT NULL DEFAULT 0 '保管人'
        fund_source VARCHAR(32) NOT NULL DEFAULT '' '经费来源'
        depreciation_method VARCHAR(32) NOT NULL DEFAULT 'STRAIGHT' '折旧方法'
        status VARCHAR(32) NOT NULL DEFAULT 'IN_USE' 'IN_USE 在用 / IDLE 闲置 / REPAIR 维修中 / SCRAPPED 报废 / LOST 遗失'
        """,
        indexes=[
            Index("idx_ast_cat", ["category_id", "status"]),
            Index("idx_ast_space", ["space_id"]),
            Index("idx_ast_org", ["org_id_ref"]),
        ],
        unique_keys=[["customer_id", "asset_code"]],
    ),
    build_table(
        "ast_transaction",
        "资产变动事务",
        "asset",
        """
        asset_id BIGINT UNSIGNED NOT NULL '资产 ID'
        txn_type VARCHAR(32) NOT NULL 'IN  入库 / OUT 领用 / TRANSFER 调拨 / RETURN 退库 / REPAIR 送修 / SCRAP 报废 / LOST 遗失'
        from_org_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '原使用部门'
        to_org_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '新使用部门'
        from_space_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '原存放位置'
        to_space_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '新存放位置'
        handler_id INT UNSIGNED NOT NULL DEFAULT 0 '经办人'
        txn_date DATE NOT NULL '变动日期'
        reason VARCHAR(500) NOT NULL DEFAULT '' '变动原因'
        flow_instance_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '流程实例 ID'
        """,
        indexes=[Index("idx_asttxn_asset", ["asset_id"])],
    ),
    build_table(
        "ast_check",
        "资产盘点",
        "asset",
        """
        check_code VARCHAR(64) NOT NULL '盘点单号'
        check_name VARCHAR(128) NOT NULL '盘点名称'
        org_id_ref BIGINT UNSIGNED NOT NULL DEFAULT 0 '盘点范围（部门）'
        check_date DATE NOT NULL '盘点日期'
        total_count INT NOT NULL DEFAULT 0 '应盘总数'
        checked_count INT NOT NULL DEFAULT 0 '已盘数'
        normal_count INT NOT NULL DEFAULT 0 '正常数'
        profit_count INT NOT NULL DEFAULT 0 '盘盈数'
        loss_count INT NOT NULL DEFAULT 0 '盘亏数'
        checker_id INT UNSIGNED NOT NULL DEFAULT 0 '盘点负责人'
        status VARCHAR(32) NOT NULL DEFAULT 'DRAFT' 'DRAFT 草稿 / RUNNING 进行中 / FINISHED 已完成'
        """,
        unique_keys=[["customer_id", "check_code"]],
    ),
    build_table(
        "ast_maintain",
        "资产维保",
        "asset",
        """
        asset_id BIGINT UNSIGNED NOT NULL '资产 ID'
        maintain_type VARCHAR(32) NOT NULL 'DAILY 日常保养 / REPAIR 维修 / UPGRADE 升级改造'
        plan_date DATE NOT NULL '计划日期'
        start_date DATE NULL '开始日期'
        end_date DATE NULL '结束日期'
        vendor_name VARCHAR(255) NOT NULL DEFAULT '' '服务商'
        cost DECIMAL(14,2) NOT NULL DEFAULT 0 '费用'
        maintainer_id INT UNSIGNED NOT NULL DEFAULT 0 '执行人'
        content VARCHAR(1000) NOT NULL DEFAULT '' '维保内容'
        status VARCHAR(32) NOT NULL DEFAULT 'PLANNED' 'PLANNED 计划中 / DOING 进行中 / DONE 已完成'
        """,
        indexes=[Index("idx_astmaint_asset", ["asset_id"])],
    ),
    # ---------------- 采购 ----------------
    build_table(
        "proc_supplier",
        "供应商",
        "procurement",
        """
        supplier_code VARCHAR(64) NOT NULL '供应商编码'
        supplier_name VARCHAR(255) NOT NULL '供应商名称'
        contact_name VARCHAR(64) NOT NULL DEFAULT '' '联系人'
        contact_phone VARCHAR(32) NOT NULL DEFAULT '' '联系电话'
        address VARCHAR(255) NOT NULL DEFAULT '' '地址'
        supplier_type VARCHAR(32) NOT NULL 'GOODS 货物 / SERVICE 服务 / ENGINEERING 工程 / OTHER 其他'
        tax_no VARCHAR(64) NOT NULL DEFAULT '' '纳税人识别号'
        bank_account VARCHAR(128) NOT NULL DEFAULT '' '银行账号'
        credit_level VARCHAR(32) NOT NULL DEFAULT '' '信用等级'
        cooperation_count INT NOT NULL DEFAULT 0 '合作次数'
        status VARCHAR(32) NOT NULL DEFAULT 'ACTIVE' 'ACTIVE 合作中 / BLACKLIST 黑名单 / SUSPENDED 暂停'
        """,
        unique_keys=[["customer_id", "supplier_code"]],
    ),
    build_table(
        "proc_requirement",
        "采购需求",
        "procurement",
        """
        req_code VARCHAR(64) NOT NULL '需求单号'
        req_title VARCHAR(255) NOT NULL '需求标题'
        apply_user_id INT UNSIGNED NOT NULL '申请人'
        org_id_ref BIGINT UNSIGNED NOT NULL DEFAULT 0 '需求部门'
        category_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '采购分类'
        budget_amount DECIMAL(14,2) NOT NULL DEFAULT 0 '预算金额'
        expect_date DATE NOT NULL '期望交付日期'
        demand_desc VARCHAR(1000) NOT NULL DEFAULT '' '需求说明'
        flow_instance_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '流程实例 ID'
        status VARCHAR(32) NOT NULL DEFAULT 'DRAFT' 'DRAFT 草稿 / SUBMITTED 已提交 / APPROVED 已批准 / REJECTED 已驳回'
        """,
        unique_keys=[["customer_id", "req_code"]],
    ),
    build_table(
        "proc_purchase",
        "采购订单",
        "procurement",
        """
        purchase_no VARCHAR(64) NOT NULL '采购单号'
        requirement_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '来源需求 ID'
        supplier_id BIGINT UNSIGNED NOT NULL '供应商 ID'
        org_id_ref BIGINT UNSIGNED NOT NULL DEFAULT 0 '采购部门'
        total_amount DECIMAL(14,2) NOT NULL DEFAULT 0 '订单金额'
        order_date DATE NOT NULL '下单日期'
        expect_date DATE NULL '期望到货日期'
        purchase_type VARCHAR(32) NOT NULL DEFAULT 'DIRECT' 'DIRECT 直接采购 / BID 招标 / COMPETITION 竞价 / EQUIPMENT 设备'
        contract_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '关联合同'
        status VARCHAR(32) NOT NULL DEFAULT 'DRAFT' 'DRAFT 草稿 / APPROVED 已审批 / ORDERED 已下单 / PARTIAL 部分到货 / FINISHED 已完成 / CANCELED 已取消'
        """,
        unique_keys=[["customer_id", "purchase_no"]],
    ),
    build_table(
        "proc_receipt",
        "采购到货验收",
        "procurement",
        """
        purchase_id BIGINT UNSIGNED NOT NULL '采购订单 ID'
        receipt_no VARCHAR(64) NOT NULL '验收单号'
        goods_name VARCHAR(255) NOT NULL '货物名称'
        spec VARCHAR(255) NOT NULL DEFAULT '' '规格'
        unit VARCHAR(32) NOT NULL DEFAULT '' '单位'
        quantity DECIMAL(12,2) NOT NULL DEFAULT 0 '数量'
        unit_price DECIMAL(14,2) NOT NULL DEFAULT 0 '单价'
        amount DECIMAL(14,2) NOT NULL DEFAULT 0 '金额'
        receipt_date DATE NOT NULL '验收日期'
        receiver_id INT UNSIGNED NOT NULL DEFAULT 0 '验收人'
        quality_status VARCHAR(32) NOT NULL DEFAULT 'PASS' 'PASS 合格 / PARTIAL 部分合格 / FAIL 不合格'
        """,
        indexes=[Index("idx_receipt_purchase", ["purchase_id"])],
    ),
    build_table(
        "proc_contract",
        "采购合同",
        "procurement",
        """
        contract_no VARCHAR(64) NOT NULL '合同编号'
        contract_name VARCHAR(255) NOT NULL '合同名称'
        supplier_id BIGINT UNSIGNED NOT NULL '供应商 ID'
        purchase_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '关联采购单'
        amount DECIMAL(14,2) NOT NULL DEFAULT 0 '合同金额'
        sign_date DATE NOT NULL '签订日期'
        start_date DATE NULL '生效日期'
        end_date DATE NULL '到期日期'
        contract_file_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '合同附件'
        flow_instance_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '流程实例 ID'
        status VARCHAR(32) NOT NULL DEFAULT 'DRAFT' 'DRAFT 草稿 / APPROVED 已审批 / ACTIVE 履约中 / DONE 已完成 / TERMINATED 已终止'
        """,
        unique_keys=[["customer_id", "contract_no"]],
    ),
    build_table(
        "proc_repair_order",
        "报修工单",
        "procurement",
        """
        order_no VARCHAR(64) NOT NULL '工单号'
        title VARCHAR(255) NOT NULL '故障标题'
        space_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '报修空间'
        asset_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '关联资产'
        repair_type VARCHAR(32) NOT NULL 'ELECTRIC 电气 / PLUMBING 水暖 / FURNITURE 家具 / NETWORK 网络 / AIRCOND 空调 / STRUCTURE 土建 / OTHER 其他'
        urgency VARCHAR(32) NOT NULL DEFAULT 'NORMAL' 'LOW 一般 / NORMAL 正常 / URGENT 紧急 / CRITICAL 特急'
        apply_user_id INT UNSIGNED NOT NULL '报修人'
        contact_phone VARCHAR(32) NOT NULL DEFAULT '' '联系电话'
        description VARCHAR(1000) NOT NULL DEFAULT '' '故障描述'
        report_time DATETIME NOT NULL '报修时间'
        dispatcher_id INT UNSIGNED NOT NULL DEFAULT 0 '调度人'
        worker_id INT UNSIGNED NOT NULL DEFAULT 0 '维修工'
        accept_time DATETIME NULL '接单时间'
        finish_time DATETIME NULL '完工时间'
        duration_minutes INT NOT NULL DEFAULT 0 '耗时（分钟）'
        cost DECIMAL(12,2) NOT NULL DEFAULT 0 '维修费用'
        material_cost DECIMAL(12,2) NOT NULL DEFAULT 0 '材料费用'
        rating_score DECIMAL(5,2) NOT NULL DEFAULT 0 '评价分数'
        rating_comment VARCHAR(500) NOT NULL DEFAULT '' '评价内容'
        status VARCHAR(32) NOT NULL DEFAULT 'PENDING' 'PENDING 待受理 / ACCEPTED 已受理 / PROCESSING 处理中 / FINISHED 已完工 / CONFIRMED 已验收 / CANCELED 已取消'
        flow_instance_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '流程实例 ID'
        """,
        indexes=[
            Index("idx_repair_status", ["status", "urgency"]),
            Index("idx_repair_space", ["space_id"]),
            Index("idx_repair_worker", ["worker_id"]),
        ],
        unique_keys=[["customer_id", "order_no"]],
    ),
    build_table(
        "proc_repair_log",
        "工单处理日志",
        "procurement",
        """
        order_id BIGINT UNSIGNED NOT NULL '工单 ID'
        action_type VARCHAR(32) NOT NULL 'REPORT 报修 / DISPATCH 派单 / ACCEPT 接单 / PROCESS 处理 / FINISH 完工 / CONFIRM 验收 / EVALUATE 评价 / CANCEL 取消'
        operator_id INT UNSIGNED NOT NULL DEFAULT 0 '操作人'
        action_content VARCHAR(1000) NOT NULL DEFAULT '' '操作说明'
        action_time DATETIME NOT NULL '操作时间'
        """,
        indexes=[Index("idx_repairlog_order", ["order_id"])],
    ),
    build_table(
        "proc_repair_plan",
        "维修保养计划",
        "procurement",
        """
        plan_name VARCHAR(255) NOT NULL '计划名称'
        plan_type VARCHAR(32) NOT NULL 'PERIODIC 定期保养 / INSPECT 巡检 / PREVENT 预防性维护'
        target_type VARCHAR(32) NOT NULL 'CATEGORY 分类 / SPACE 空间 / ASSET 资产 / ALL 全部'
        target_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '目标对象 ID'
        cycle_type VARCHAR(32) NOT NULL 'DAILY 日 / WEEKLY 周 / MONTHLY 月 / QUARTERLY 季 / YEARLY 年'
        cycle_value INT NOT NULL DEFAULT 1 '周期数值'
        executor_id INT UNSIGNED NOT NULL DEFAULT 0 '执行人'
        start_date DATE NOT NULL '开始日期'
        end_date DATE NULL '结束日期'
        status VARCHAR(32) NOT NULL DEFAULT 'ACTIVE' 'ACTIVE 启用 / STOPPED 停用'
        """,
    ),
    build_table(
        "proc_clean",
        "保洁记录",
        "procurement",
        """
        clean_area VARCHAR(255) NOT NULL '保洁区域'
        space_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '关联空间'
        cleaner_id INT UNSIGNED NOT NULL DEFAULT 0 '保洁员'
        clean_date DATE NOT NULL '保洁日期'
        clean_type VARCHAR(32) NOT NULL 'DAILY 日常 / DEEP 深度 / SPECIAL 专项'
        work_hours DECIMAL(5,2) NOT NULL DEFAULT 0 '工时'
        check_score DECIMAL(5,2) NOT NULL DEFAULT 0 '验收评分'
        check_user_id INT UNSIGNED NOT NULL DEFAULT 0 '验收人'
        status VARCHAR(32) NOT NULL DEFAULT 'DONE' 'PENDING 待执行 / DONE 已完成'
        """,
        indexes=[Index("idx_clean_date", ["clean_date"])],
    ),
    build_table(
        "proc_green",
        "绿化养护",
        "procurement",
        """
        green_area VARCHAR(255) NOT NULL '绿化区域'
        space_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '关联空间'
        plant_name VARCHAR(128) NOT NULL DEFAULT '' '植物名称'
        care_type VARCHAR(32) NOT NULL 'WATER 浇水 / FERTILIZE 施肥 / PRUNE 修剪 / PEST 病虫防治 / OTHER 其他'
        care_date DATE NOT NULL '养护日期'
        keeper_id INT UNSIGNED NOT NULL DEFAULT 0 '养护人'
        work_content VARCHAR(1000) NOT NULL DEFAULT '' '养护内容'
        """,
        indexes=[Index("idx_green_date", ["care_date"])],
    ),
    # ---------------- 餐饮 ----------------
    build_table(
        "cat_canteen",
        "食堂",
        "catering",
        """
        canteen_code VARCHAR(64) NOT NULL '食堂编码'
        canteen_name VARCHAR(128) NOT NULL '食堂名称'
        campus_id_ref INT UNSIGNED NOT NULL DEFAULT 0 '所属校区'
        space_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '所在空间'
        manager_id INT UNSIGNED NOT NULL DEFAULT 0 '负责人'
        stall_count INT NOT NULL DEFAULT 0 '档口数'
        seat_count INT NOT NULL DEFAULT 0 '餐位数'
        business_hours VARCHAR(64) NOT NULL DEFAULT '' '营业时间'
        status TINYINT(1) NOT NULL DEFAULT 1 '状态：1 营业 0 停业'
        """,
        unique_keys=[["customer_id", "canteen_code"]],
    ),
    build_table(
        "cat_stall",
        "档口",
        "catering",
        """
        canteen_id BIGINT UNSIGNED NOT NULL '食堂 ID'
        stall_name VARCHAR(128) NOT NULL '档口名称'
        stall_type VARCHAR(32) NOT NULL 'RICE 米饭 / NOODLE 面食 / SOUPS 汤类 / BBQ 烧烤 / SNACK 小吃 / DRINK 饮品 / OTHER 其他'
        merchant_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '对应一卡通商户 ecard_merchant.id'
        operator_name VARCHAR(64) NOT NULL DEFAULT '' '经营人'
        capacity INT NOT NULL DEFAULT 0 '供餐能力'
        status TINYINT(1) NOT NULL DEFAULT 1 '状态：1 营业 0 停业'
        """,
        indexes=[Index("idx_stall_canteen", ["canteen_id"])],
    ),
    build_table(
        "cat_dish",
        "菜品",
        "catering",
        """
        dish_name VARCHAR(128) NOT NULL '菜品名称'
        stall_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '所属档口'
        price DECIMAL(10,2) NOT NULL DEFAULT 0 '售价'
        cost DECIMAL(10,2) NOT NULL DEFAULT 0 '成本'
        dish_type VARCHAR(32) NOT NULL 'STAPLE 主食 / MEAT 荤菜 / VEG 素菜 / SOUP 汤 / FRUIT 水果 / DRINK 饮品'
        allergens VARCHAR(255) NOT NULL DEFAULT '' '过敏原提示'
        nutrition JSON NULL '营养成分'
        sales_count INT NOT NULL DEFAULT 0 '累计销量'
        status TINYINT(1) NOT NULL DEFAULT 1 '状态：1 在售 0 停售'
        """,
        indexes=[Index("idx_dish_stall", ["stall_id"])],
    ),
    build_table(
        "cat_menu",
        "每日菜单",
        "catering",
        """
        canteen_id BIGINT UNSIGNED NOT NULL '食堂 ID'
        menu_date DATE NOT NULL '菜单日期'
        meal_type VARCHAR(32) NOT NULL 'BREAKFAST 早餐 / LUNCH 午餐 / DINNER 晚餐 / SUPPER 夜宵'
        stall_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '档口 ID'
        dish_ids VARCHAR(2000) NOT NULL DEFAULT '' '菜品 ID 列表'
        total_price DECIMAL(10,2) NOT NULL DEFAULT 0 '套餐价'
        publish_status VARCHAR(32) NOT NULL DEFAULT 'DRAFT' 'DRAFT 草稿 / PUBLISHED 已发布'
        """,
        indexes=[Index("idx_menu_date", ["canteen_id", "menu_date"])],
    ),
    build_table(
        "cat_safety",
        "食品安全检查",
        "catering",
        """
        canteen_id BIGINT UNSIGNED NOT NULL '食堂 ID'
        stall_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '档口 ID'
        check_date DATE NOT NULL '检查日期'
        inspector_id INT UNSIGNED NOT NULL DEFAULT 0 '检查人'
        check_score DECIMAL(5,2) NOT NULL DEFAULT 0 '检查评分'
        issue_desc VARCHAR(1000) NOT NULL DEFAULT '' '问题描述'
        rectify_deadline DATE NULL '整改期限'
        rectify_result VARCHAR(1000) NOT NULL DEFAULT '' '整改结果'
        status VARCHAR(32) NOT NULL DEFAULT 'PENDING' 'PENDING 待整改 / RECTIFIED 已整改 / CLOSED 已关闭'
        """,
        indexes=[Index("idx_catsafe_date", ["check_date"])],
    ),
    # ---------------- 交通班车 ----------------
    build_table(
        "traf_line",
        "班车线路",
        "traffic",
        """
        line_code VARCHAR(64) NOT NULL '线路编码'
        line_name VARCHAR(128) NOT NULL '线路名称'
        line_type VARCHAR(32) NOT NULL 'FIXED 定班线 / CUSTOM 定制线'
        campus_id_ref INT UNSIGNED NOT NULL DEFAULT 0 '所属校区'
        start_point VARCHAR(128) NOT NULL DEFAULT '' '起点'
        end_point VARCHAR(128) NOT NULL DEFAULT '' '终点'
        stop_ids VARCHAR(2000) NOT NULL DEFAULT '' '站点 ID 列表'
        total_distance DECIMAL(10,2) NOT NULL DEFAULT 0 '总里程（公里）'
        status VARCHAR(32) NOT NULL DEFAULT 'ACTIVE' 'ACTIVE 运营中 / SUSPENDED 停运'
        """,
        unique_keys=[["customer_id", "line_code"]],
    ),
    build_table(
        "traf_stop",
        "班车站点",
        "traffic",
        """
        stop_code VARCHAR(64) NOT NULL '站点编码'
        stop_name VARCHAR(128) NOT NULL '站点名称'
        longitude DECIMAL(10,6) NOT NULL DEFAULT 0 '经度'
        latitude DECIMAL(10,6) NOT NULL DEFAULT 0 '纬度'
        address VARCHAR(255) NOT NULL DEFAULT '' '地址'
        stop_type VARCHAR(32) NOT NULL 'CAMPUS 校园 / COMMUNITY 社区 / TRANSFER 换乘 / CUSTOM 需求点'
        sort_no INT NOT NULL DEFAULT 0 '排序号'
        status TINYINT(1) NOT NULL DEFAULT 1 '状态：1 启用 0 停用'
        """,
        unique_keys=[["customer_id", "stop_code"]],
    ),
    build_table(
        "traf_vehicle",
        "班车车辆",
        "traffic",
        """
        plate_no VARCHAR(32) NOT NULL '车牌号'
        vehicle_type VARCHAR(32) NOT NULL 'BUS 大巴 / MINIBUS 中巴 / CAR 小车'
        brand VARCHAR(64) NOT NULL DEFAULT '' '品牌'
        seat_count INT NOT NULL DEFAULT 0 '核定载客'
        driver_name VARCHAR(64) NOT NULL DEFAULT '' '司机姓名'
        driver_phone VARCHAR(32) NOT NULL DEFAULT '' '司机电话'
        driver_user_id INT UNSIGNED NOT NULL DEFAULT 0 '司机平台账号'
        purchase_date DATE NULL '购置日期'
        insurance_expire DATE NULL '保险到期日'
        inspect_expire DATE NULL '年检到期日'
        status VARCHAR(32) NOT NULL DEFAULT 'ACTIVE' 'ACTIVE 正常 / REPAIR 维修中 / SCRAPPED 已报废'
        """,
        unique_keys=[["customer_id", "plate_no"]],
    ),
    build_table(
        "traf_trip",
        "班次行程",
        "traffic",
        """
        line_id BIGINT UNSIGNED NOT NULL '线路 ID'
        vehicle_id BIGINT UNSIGNED NOT NULL '车辆 ID'
        trip_no VARCHAR(64) NOT NULL '班次编号'
        depart_time DATETIME NOT NULL '发车时间'
        arrive_time DATETIME NOT NULL '到达时间'
        driver_id INT UNSIGNED NOT NULL DEFAULT 0 '司机'
        seat_total INT NOT NULL DEFAULT 0 '总座位'
        seat_used INT NOT NULL DEFAULT 0 '已用座位'
        status VARCHAR(32) NOT NULL DEFAULT 'PLANNED' 'PLANNED 已排班 / RUNNING 运行中 / FINISHED 已完成 / CANCELED 已取消'
        """,
        indexes=[Index("idx_trip_line", ["line_id", "depart_time"])],
    ),
    build_table(
        "traf_apply",
        "乘车申请",
        "traffic",
        """
        apply_user_id INT UNSIGNED NOT NULL '申请人'
        trip_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '班次 ID'
        line_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '线路 ID'
        start_stop_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '上车站点'
        end_stop_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '下车站点'
        apply_date DATE NOT NULL '乘车日期'
        reason VARCHAR(500) NOT NULL DEFAULT '' '申请事由'
        status VARCHAR(32) NOT NULL DEFAULT 'PENDING' 'PENDING 待审 / APPROVED 已通过 / REJECTED 已驳回 / CANCELED 已取消'
        """,
        indexes=[Index("idx_trafapply_user", ["apply_user_id"])],
    ),
    # ---------------- 财务 ----------------
    build_table(
        "fin_fee_item",
        "收费项目",
        "finance",
        """
        fee_code VARCHAR(64) NOT NULL '收费编码'
        fee_name VARCHAR(128) NOT NULL '收费名称'
        fee_type VARCHAR(32) NOT NULL 'TUITION 学费 / ACCOMMODATION 住宿费 / MEAL 餐费 / MATERIAL 教材费 / ACTIVITY 活动费 / OTHER 其他'
        amount DECIMAL(12,2) NOT NULL DEFAULT 0 '标准金额'
        unit VARCHAR(32) NOT NULL DEFAULT '' '计费单位'
        applicable_stage VARCHAR(64) NOT NULL DEFAULT '' '适用学段'
        charge_cycle VARCHAR(32) NOT NULL DEFAULT 'TERM' '学期 / MONTH 月 / YEAR 年 / ONCE 一次性'
        is_optional TINYINT(1) NOT NULL DEFAULT 0 '是否可自愿选择'
        status TINYINT(1) NOT NULL DEFAULT 1 '状态：1 启用 0 停用'
        """,
        unique_keys=[["customer_id", "fee_code"]],
    ),
    build_table(
        "fin_fee_bill",
        "账单",
        "finance",
        """
        bill_no VARCHAR(64) NOT NULL '账单编号'
        student_id BIGINT UNSIGNED NOT NULL '学生 ID'
        fee_item_id BIGINT UNSIGNED NOT NULL '收费项目 ID'
        term_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '学期 ID'
        amount DECIMAL(12,2) NOT NULL DEFAULT 0 '应收金额'
        discount DECIMAL(12,2) NOT NULL DEFAULT 0 '减免金额'
        actual_amount DECIMAL(12,2) NOT NULL DEFAULT 0 '实收金额'
        bill_date DATE NOT NULL '账单日期'
        due_date DATE NULL '截止日期'
        status VARCHAR(32) NOT NULL DEFAULT 'UNPAID' 'UNPAID 未缴 / PARTIAL 部分缴 / PAID 已缴 / VOID 已作废'
        """,
        indexes=[
            Index("idx_bill_student", ["student_id", "status"]),
            Index("idx_bill_term", ["term_id"]),
        ],
        unique_keys=[["customer_id", "bill_no"]],
    ),
    build_table(
        "fin_payment",
        "缴费记录",
        "finance",
        """
        payment_no VARCHAR(64) NOT NULL '缴费流水号'
        bill_id BIGINT UNSIGNED NOT NULL '账单 ID'
        student_id BIGINT UNSIGNED NOT NULL '学生 ID'
        amount DECIMAL(12,2) NOT NULL DEFAULT 0 '缴费金额'
        pay_method VARCHAR(32) NOT NULL 'CASH 现金 / BANK 银行转账 / ECARD 一卡通 / WECHAT 微信 / ALIPAY 支付宝 / ONLINE 网银'
        pay_time DATETIME NOT NULL '缴费时间'
        cashier_id INT UNSIGNED NOT NULL DEFAULT 0 '收费人'
        receipt_no VARCHAR(64) NOT NULL DEFAULT '' '收据号'
        status VARCHAR(32) NOT NULL DEFAULT 'SUCCESS' 'SUCCESS 成功 / REFUND 已退费 / FAILED 失败'
        """,
        indexes=[Index("idx_payment_bill", ["bill_id"])],
        unique_keys=[["customer_id", "payment_no"]],
    ),
    build_table(
        "fin_arrears",
        "欠费台账",
        "finance",
        """
        student_id BIGINT UNSIGNED NOT NULL '学生 ID'
        bill_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '关联账单 ID'
        total_amount DECIMAL(12,2) NOT NULL DEFAULT 0 '欠费金额'
        overdue_days INT NOT NULL DEFAULT 0 '逾期天数'
        first_overdue_date DATE NULL '首次逾期日'
        level_name VARCHAR(32) NOT NULL DEFAULT 'LOW' '欠费等级：LOW / MEDIUM / HIGH'
        notify_count INT NOT NULL DEFAULT 0 '催缴次数'
        last_notify_date DATE NULL '最近催缴日期'
        status VARCHAR(32) NOT NULL DEFAULT 'OPEN' 'OPEN 未结清 / CLEARED 已结清 / WAIVED 已免除'
        """,
        indexes=[Index("idx_arrears_student", ["student_id"])],
    ),
    build_table(
        "fin_voucher",
        "财务凭证",
        "finance",
        """
        voucher_no VARCHAR(64) NOT NULL '凭证号'
        voucher_date DATE NOT NULL '记账日期'
        voucher_type VARCHAR(32) NOT NULL 'RECEIPT 收款 / PAYMENT 付款 / TRANSFER 转账 / OTHER 其他'
        summary VARCHAR(255) NOT NULL DEFAULT '' '摘要'
        debit_amount DECIMAL(14,2) NOT NULL DEFAULT 0 '借方金额'
        credit_amount DECIMAL(14,2) NOT NULL DEFAULT 0 '贷方金额'
        source_type VARCHAR(32) NOT NULL DEFAULT '' '来源业务类型'
        source_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '来源业务 ID'
        creator_id INT UNSIGNED NOT NULL DEFAULT 0 '制单人'
        auditor_id INT UNSIGNED NOT NULL DEFAULT 0 '审核人'
        status VARCHAR(32) NOT NULL DEFAULT 'DRAFT' 'DRAFT 草稿 / POSTED 已记账 / AUDITED 已审核'
        """,
        unique_keys=[["customer_id", "voucher_no"]],
    ),
    build_table(
        "fin_budget",
        "预算",
        "finance",
        """
        budget_code VARCHAR(64) NOT NULL '预算编码'
        budget_name VARCHAR(128) NOT NULL '预算名称'
        org_id_ref BIGINT UNSIGNED NOT NULL DEFAULT 0 '预算部门'
        budget_year INT NOT NULL '预算年度'
        budget_type VARCHAR(32) NOT NULL 'INCOME 收入 / EXPENSE 支出'
        total_amount DECIMAL(14,2) NOT NULL DEFAULT 0 '预算总额'
        used_amount DECIMAL(14,2) NOT NULL DEFAULT 0 '已使用金额'
        status VARCHAR(32) NOT NULL DEFAULT 'ACTIVE' 'DRAFT 草稿 / ACTIVE 执行中 / CLOSED 已结束'
        """,
        unique_keys=[["customer_id", "budget_code"]],
    ),
    build_table(
        "fin_reimburse",
        "经费报销",
        "finance",
        """
        reimburse_no VARCHAR(64) NOT NULL '报销单号'
        apply_user_id INT UNSIGNED NOT NULL '申请人'
        org_id_ref BIGINT UNSIGNED NOT NULL DEFAULT 0 '报销部门'
        expense_type VARCHAR(32) NOT NULL 'TRAVEL 差旅 / OFFICE 办公 / MEAL 餐饮 / RESEARCH 科研 / OTHER 其他'
        amount DECIMAL(14,2) NOT NULL DEFAULT 0 '报销金额'
        invoice_count INT NOT NULL DEFAULT 0 '发票张数'
        cost_center VARCHAR(64) NOT NULL DEFAULT '' '成本中心'
        flow_instance_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '流程实例 ID'
        status VARCHAR(32) NOT NULL DEFAULT 'DRAFT' 'DRAFT 草稿 / SUBMITTED 已提交 / APPROVED 已通过 / REJECTED 已驳回 / PAID 已报销'
        """,
        unique_keys=[["customer_id", "reimburse_no"]],
    ),
]

TABLES = _TABLES
