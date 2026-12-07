"""全部业务表的定义汇总入口。

按域拆分为多个模块，此处聚合为统一的 `ALL_TABLES` 列表。
表清单与设计蓝图一一对应（186 张，其中 7 张复用平台已有表）。
"""
from __future__ import annotations

from . import asset, edu, ops, platform, research, service, space, student

#: 按蓝图顺序排列的域分组
DOMAIN_MODULES = (
    platform,   # D19 平台治理（school 自建部分）
    space,      # D07/D08 空间与一张图
    edu,        # D02 教务
    student,    # D03 学工与宿舍
    research,   # D04/D05/D06 科研就业 / 招生 / 人事
    asset,      # D07/D15 资产采购 / 餐饮交通 / 财务
    service,    # D09/D10/D11/D12 社区 / 图书 / 一卡通 / 安防
    ops,        # D13/D14/D16/D17/D18 流程 / 活动 / 预警 / 消息 / 资源
)

ALL_TABLES = [
    table
    for module in DOMAIN_MODULES
    for table in module.TABLES
]

#: 复用的平台已有表（不新建，仅在此登记以备查询与文档说明）
REUSED_PLATFORM_TABLES = (
    "users",
    "sys_role",
    "sys_user_role",
    "sys_menu",
    "sys_dict_type",
    "sys_dict_item",
    "sys_config",
)

#: 表名 → 表定义
TABLE_MAP = {table.name: table for table in ALL_TABLES}

#: 域 → 表列表
DOMAIN_TABLES: dict[str, list] = {}
for _table in ALL_TABLES:
    DOMAIN_TABLES.setdefault(_table.domain, []).append(_table)
