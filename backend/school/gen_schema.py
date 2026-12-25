"""由表元数据生成 DDL 与回滚脚本。

用法：
    python3 -m school.gen_schema            # 生成 backend/sql/school/schema_school.sql
    python3 -m school.gen_schema --check    # 只校验，不写文件
"""
from __future__ import annotations

import os
import sys

from .core.meta import render_ddl, render_rollback
from .schema_def import ALL_TABLES, DOMAIN_TABLES, REUSED_PLATFORM_TABLES

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCHEMA_PATH = os.path.join(BACKEND_DIR, "sql", "school", "schema_school.sql")
ROLLBACK_PATH = os.path.join(BACKEND_DIR, "sql", "school", "rollback_school.sql")

#: 域 → 中文名，用于 DDL 分组注释
DOMAIN_LABELS = {
    "platform": "D19 平台治理（school 自建）",
    "space": "D07/D08 空间主数据与一张图",
    "academic": "D02 教务管理",
    "student": "D03 学工与学生管理",
    "dormitory": "D03 宿舍住宿",
    "research": "D04 科研与导师制",
    "admission": "D05 招生与入学",
    "hr": "D06 人事与师资",
    "asset": "D07 资产管理",
    "procurement": "D07 采购与报修",
    "catering": "D07 餐饮管理",
    "traffic": "D07 交通班车",
    "finance": "D15 财务与收费",
    "cms": "D09 校园社区与信息发布",
    "library": "D10 图书与文献",
    "ecard": "D11 一卡通与支付",
    "security": "D12 安防与应急",
    "workflow": "D13 流程引擎",
    "activity": "D14 活动与组织",
    "databoard": "D16 数据中心与预警",
    "message": "D17 消息中心",
    "resource": "D18 教学资源与在线学习",
    "calendar": "校历与日历",
}

HEADER = """-- 智慧校园平台（school 子系统）全量幂等建表脚本
-- 由 backend/school/schema_def 元数据自动生成，请勿手工编辑。
-- 重新生成：cd backend && python3 -m school.gen_schema
-- 执行：mysql -u<user> -p<db> < backend/sql/school/schema_school.sql
--
-- 表总数：{table_count} 张（另复用平台已有表 {reused_count} 张：{reused}）
-- 租户键：customer_id，对齐 sys_customer.id，与 platform/video/property 三个子系统一致
-- 公共字段：id / customer_id / campus_id / org_id / create_by / create_time /
--           update_by / update_time / del_flag / remark / ext_json
"""


def build_sql() -> str:
    parts = [HEADER.format(
        table_count=len(ALL_TABLES),
        reused_count=len(REUSED_PLATFORM_TABLES),
        reused=", ".join(REUSED_PLATFORM_TABLES),
    )]
    parts.append("SET FOREIGN_KEY_CHECKS = 0;\n")
    for domain, tables in DOMAIN_TABLES.items():
        label = DOMAIN_LABELS.get(domain, domain)
        parts.append(f"\n-- ==================== {label}（{len(tables)} 张） ====================\n")
        for table in tables:
            parts.append(render_ddl(table))
            parts.append("\n")
    parts.append("SET FOREIGN_KEY_CHECKS = 1;\n")
    return "\n".join(parts)


def build_rollback() -> str:
    lines = [
        "-- 智慧校园平台（school 子系统）回滚脚本",
        "-- 由 backend/school/schema_def 元数据自动生成。",
        "-- 注意：执行后 school 全部业务数据将不可恢复，仅用于开发环境重置。",
        "",
        "SET FOREIGN_KEY_CHECKS = 0;",
        "",
    ]
    for table in reversed(ALL_TABLES):
        lines.append(render_rollback(table))
    lines.append("")
    lines.append("SET FOREIGN_KEY_CHECKS = 1;")
    return "\n".join(lines)


def main() -> int:
    check_only = "--check" in sys.argv
    sql = build_sql()
    rollback = build_rollback()
    if check_only:
        print(f"DDL 校验通过：{len(ALL_TABLES)} 张表，{len(sql)} 字符")
        return 0
    with open(SCHEMA_PATH, "w", encoding="utf-8") as handle:
        handle.write(sql)
    with open(ROLLBACK_PATH, "w", encoding="utf-8") as handle:
        handle.write(rollback)
    print(f"已生成 {SCHEMA_PATH}")
    print(f"已生成 {ROLLBACK_PATH}")
    print(f"表数量：{len(ALL_TABLES)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
