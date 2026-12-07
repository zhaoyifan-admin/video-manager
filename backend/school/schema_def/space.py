"""D07/D08 空间域表定义 —— 空间主数据是全系统的强依赖底座。

层级：campus → building → floor → space（房间），四级结构统一供
排课、资产、门禁、报修、住宿、一张图引用。
"""
from __future__ import annotations

from ..core.meta import Index, build_table

_TABLES = [
    build_table(
        "spc_building",
        "楼栋档案",
        "space",
        """
        building_code VARCHAR(64) NOT NULL '楼栋编码，同校区唯一'
        building_name VARCHAR(128) NOT NULL '楼栋名称'
        campus_id_ref INT UNSIGNED NOT NULL DEFAULT 0 '所属校区 sys_campus.id'
        building_type VARCHAR(32) NOT NULL DEFAULT 'TEACHING' 'TEACHING 教学楼 / OFFICE 办公楼 / DORM 宿舍楼 / LIBRARY 图书馆 / GYM 体育馆 / LAB 实验楼 / CANTEEN 食堂 / OTHER 其他'
        floor_count INT NOT NULL DEFAULT 1 '地上楼层数'
        basement_count INT NOT NULL DEFAULT 0 '地下楼层数'
        total_area DECIMAL(12,2) NOT NULL DEFAULT 0 '建筑面积（平方米）'
        build_year INT NOT NULL DEFAULT 0 '建成年份'
        manager_user_id INT UNSIGNED NOT NULL DEFAULT 0 '楼栋负责人'
        sort_no INT NOT NULL DEFAULT 0 '排序号'
        status TINYINT(1) NOT NULL DEFAULT 1 '状态：1 启用 0 停用'
        """,
        indexes=[Index("idx_bldg_campus", ["campus_id_ref", "status"])],
        unique_keys=[["customer_id", "building_code"]],
    ),
    build_table(
        "spc_floor",
        "楼层档案",
        "space",
        """
        building_id BIGINT UNSIGNED NOT NULL '楼栋 ID'
        floor_no INT NOT NULL '楼层号，地下为负数'
        floor_name VARCHAR(64) NOT NULL DEFAULT '' '楼层名称，如 三层 / 3F'
        floor_area DECIMAL(12,2) NOT NULL DEFAULT 0 '楼层面积'
        space_count INT NOT NULL DEFAULT 0 '房间数量'
        floor_plan_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '平面图 spc_floor_plan.id'
        sort_no INT NOT NULL DEFAULT 0 '排序号'
        """,
        indexes=[Index("idx_floor_bldg", ["building_id", "floor_no"])],
        unique_keys=[["building_id", "floor_no"]],
    ),
    build_table(
        "spc_space",
        "空间主数据（教室 / 房间）",
        "space",
        """
        space_code VARCHAR(64) NOT NULL '空间编码，同租户唯一'
        space_name VARCHAR(128) NOT NULL '空间名称'
        campus_id_ref INT UNSIGNED NOT NULL DEFAULT 0 '所属校区'
        building_id BIGINT UNSIGNED NOT NULL '所属楼栋'
        floor_id BIGINT UNSIGNED NOT NULL '所属楼层'
        space_type VARCHAR(32) NOT NULL DEFAULT 'CLASSROOM' 'CLASSROOM 教室 / LAB 实验室 / OFFICE 教师办公室 / MEETING 会议室 / LIBRARY 阅览区 / GYM 运动场 / DORM 宿舍 / DINING 餐厅 / STORE 库房 / OTHER 其他'
        capacity INT NOT NULL DEFAULT 0 '容纳人数 / 座位数'
        area DECIMAL(12,2) NOT NULL DEFAULT 0 '面积（平方米）'
        seat_layout JSON NULL '座位布局：行列与座位坐标'
        teaching_stage VARCHAR(64) NOT NULL DEFAULT '' '适用学段，逗号分隔'
        is_seatable TINYINT(1) NOT NULL DEFAULT 1 '是否可选课'
        is_bookable TINYINT(1) NOT NULL DEFAULT 1 '是否可预约'
        is_reservable TINYINT(1) NOT NULL DEFAULT 1 '是否可被占用（排课）'
        has_multimedia TINYINT(1) NOT NULL DEFAULT 0 '是否含多媒体设备'
        ac_count INT NOT NULL DEFAULT 0 '空调数量'
        owner_user_id INT UNSIGNED NOT NULL DEFAULT 0 '使用负责人'
        status TINYINT(1) NOT NULL DEFAULT 1 '状态：1 启用 0 停用'
        """,
        indexes=[
            Index("idx_space_type", ["space_type", "status"]),
            Index("idx_space_floor", ["floor_id"]),
            Index("idx_space_campus", ["campus_id_ref", "status"]),
        ],
        unique_keys=[["customer_id", "space_code"]],
    ),
    build_table(
        "spc_space_equip",
        "空间设备绑定",
        "space",
        """
        space_id BIGINT UNSIGNED NOT NULL '空间 ID'
        equip_type VARCHAR(32) NOT NULL 'PROJECTOR 投影 / PC 电脑 / WHITEBOARD 白板 / MULTIMEDIA 多媒体设备 / AIRCOND 空调 / CAMERA 监控 / GATE 门禁闸机 / SEAT 座位 / OTHER 其他'
        equip_name VARCHAR(128) NOT NULL DEFAULT '' '设备名称'
        equip_code VARCHAR(64) NOT NULL DEFAULT '' '设备编号'
        quantity INT NOT NULL DEFAULT 1 '数量'
        manufacturer VARCHAR(128) NOT NULL DEFAULT '' '厂商'
        install_date DATE NULL '安装日期'
        status TINYINT(1) NOT NULL DEFAULT 1 '状态：1 正常 0 故障'
        """,
        indexes=[Index("idx_equip_space", ["space_id"])],
    ),
    build_table(
        "spc_floor_plan",
        "楼层平面图",
        "space",
        """
        building_id BIGINT UNSIGNED NOT NULL '楼栋 ID'
        floor_no INT NOT NULL '楼层号'
        plan_name VARCHAR(128) NOT NULL '平面图名称'
        plan_url VARCHAR(500) NOT NULL DEFAULT '' '平面图地址'
        svg_content MEDIUMTEXT NULL '矢量平面图内容，一张图渲染用'
        width DECIMAL(10,2) NOT NULL DEFAULT 0 '图幅宽度'
        height DECIMAL(10,2) NOT NULL DEFAULT 0 '图幅高度'
        version_no INT NOT NULL DEFAULT 1 '版本号'
        status TINYINT(1) NOT NULL DEFAULT 1 '状态：1 启用 0 停用'
        """,
        indexes=[Index("idx_plan_bldg", ["building_id", "floor_no"])],
    ),
    build_table(
        "spc_booking",
        "空间预约记录",
        "space",
        """
        booking_no VARCHAR(64) NOT NULL '预约单号'
        space_id BIGINT UNSIGNED NOT NULL '空间 ID'
        apply_user_id INT UNSIGNED NOT NULL '申请人'
        activity_title VARCHAR(255) NOT NULL DEFAULT '' '用途说明'
        booking_type VARCHAR(32) NOT NULL DEFAULT 'CLASS' 'CLASS 教学 / MEETING 会议 / ACTIVITY 活动 / EXAM 考试 / CLUB 社团 / LECTURE 讲座 / RECRUIT 招聘 / OTHER 其他'
        start_time DATETIME NOT NULL '开始时间'
        end_time DATETIME NOT NULL '结束时间'
        head_count INT NOT NULL DEFAULT 0 '参与人数'
        status VARCHAR(32) NOT NULL DEFAULT 'PENDING' 'PENDING 待审 / APPROVED 已通过 / REJECTED 已驳回 / CANCELED 已取消 / FINISHED 已完成'
        approve_user_id INT UNSIGNED NOT NULL DEFAULT 0 '审批人'
        approve_time DATETIME NULL '审批时间'
        approve_opinion VARCHAR(500) NOT NULL DEFAULT '' '审批意见'
        """,
        indexes=[
            Index("idx_booking_space", ["space_id", "start_time"]),
            Index("idx_booking_status", ["status"]),
        ],
        unique_keys=[["customer_id", "booking_no"]],
    ),
    build_table(
        "spc_booking_apply",
        "空间预约申请单",
        "space",
        """
        apply_no VARCHAR(64) NOT NULL '申请单号'
        booking_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '关联预约 ID'
        space_id BIGINT UNSIGNED NOT NULL '空间 ID'
        apply_user_id INT UNSIGNED NOT NULL '申请人'
        apply_title VARCHAR(255) NOT NULL DEFAULT '' '申请标题'
        apply_reason VARCHAR(1000) NOT NULL DEFAULT '' '申请事由'
        start_time DATETIME NOT NULL '开始时间'
        end_time DATETIME NOT NULL '结束时间'
        flow_instance_id BIGINT UNSIGNED NOT NULL DEFAULT 0 '流程实例 ID'
        status VARCHAR(32) NOT NULL DEFAULT 'DRAFT' 'DRAFT 草稿 / SUBMITTED 已提交 / APPROVED 已通过 / REJECTED 已驳回 / CANCELED 已撤销'
        """,
        unique_keys=[["customer_id", "apply_no"]],
    ),
    build_table(
        "spc_energy_reading",
        "能耗抄表记录",
        "space",
        """
        space_id BIGINT UNSIGNED NOT NULL '空间 ID'
        meter_code VARCHAR(64) NOT NULL '表计编号'
        meter_type VARCHAR(32) NOT NULL 'ELECTRIC 电 / WATER 水 / GAS 气'
        read_month DATE NOT NULL '抄表月份'
        read_value DECIMAL(14,3) NOT NULL DEFAULT 0 '抄表读数'
        unit VARCHAR(16) NOT NULL DEFAULT 'kWh' '计量单位'
        prev_value DECIMAL(14,3) NOT NULL DEFAULT 0 '上期读数'
        usage_value DECIMAL(14,3) NOT NULL DEFAULT 0 '本期用量'
        fee_amount DECIMAL(12,2) NOT NULL DEFAULT 0 '费用金额'
        status TINYINT(1) NOT NULL DEFAULT 1 '状态：1 已确认 0 待确认'
        """,
        indexes=[Index("idx_energy_month", ["read_month"])],
        unique_keys=[["customer_id", "meter_code", "read_month"]],
    ),
]

TABLES = _TABLES
