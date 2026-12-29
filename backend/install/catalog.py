# -*- coding: utf-8 -*-
"""装机脚本归类清单（单一真源）。

所有 SQL 源文件已按系统物理归档到 backend/sql/<分组>/：
- common：涉及每个系统的公共预设基线、跨系统表结构与公共治理脚本
- main / video / property / school：各系统专属脚本（前滚与回滚同目录成对存放）

本文件定义分组与执行顺序，由 build_bundles.py 生成合并后的可执行脚本，
由根目录 install.py 读取并驱动交互式装机确认。

分组原则：
- 顺序与 backend/INSTALL.md §三（新装库执行顺序）保持一致，不颠倒依赖。
- 新增脚本须先放进 backend/sql/<分组>/，再登记到本清单并重新生成合并文件。
"""

from __future__ import annotations

from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
ROOT_DIR = BACKEND_DIR.parent
BUNDLE_DIR = Path(__file__).resolve().parent / "bundles"
SQL_DIR = BACKEND_DIR / "sql"
DB_NAME = "video_manager"

# 公共预设：全系统共享基线 + 跨系统结构/治理脚本 + B 类公共补丁
COMMON_SOURCES = [
    "sql/common/base_schema.sql",             # 1  建库与全系统公共基线（含视频/物业历史表）
    "sql/common/schema_customer.sql",         # 2  多客户基座
    "sql/common/schema_customer_role.sql",    # 3  角色模型
    "sql/common/schema_menu_component.sql",   # 4  组件标识注册表
    "sql/common/schema_component_path.sql",   # 5  组件路径登记
    "sql/common/schema_component_path_type.sql",  # 6  组件路径分类
    "sql/common/schema_menu_home.sql",        # 7  菜单主页
    "sql/common/schema_notice_scope.sql",     # 8  通知客户/系统隔离
    "sql/common/schema_audit_switch.sql",     # 9  审计总开关
    "sql/common/schema_customer_zero_traceable.sql",  # 11 有迹可查铁律
    "sql/common/schema_main_code.sql",        # 12 主系统标识统一 main
    "sql/common/schema_remove_console_subsystem.sql",  # 13 删除 console 占位登记
    "sql/common/schema_subsystem_admin.sql",  # 18 子系统自有管理基座
    "sql/common/schema_subsystem_admin_v2.sql",  # 19 用户账号归属与模板角色
    "sql/common/schema_role_created_scope.sql",  # 23 角色创建来源
    "sql/common/schema_user_preferences.sql", # 24 用户偏好
    "sql/common/schema_orphan_menu_cleanup.sql",  # 25 孤儿菜单清理
    "sql/common/schema_option_file.sql",      # 26 option 配置文件存储
    "sql/common/schema_option_file_menu.sql", # 27 配置文件管理入口
    "sql/common/schema_option_file_edit.sql", # 28 配置文件编辑权限
    "sql/common/schema_component_option_key.sql",  # 29 页面配置标识统一管理
    "sql/common/schema_menu_icons.sql",       # B 类公共补丁：三端菜单图标补齐
]

# 系统分组：key -> 分组元数据
SYSTEMS = {
    "main": {
        "label": "平台（主系统）",
        "code": "main",
        "url": "/",
        "description": "统一登录、动态菜单、RBAC、多客户与审计；公共基线已建立全部基础表",
        "sources": [
            "sql/main/schema_log_clear.sql",          # 10 平台日志清空权限按钮
            "sql/main/schema_blind_box_catalog.sql",  # 30 盲盒图鉴（泡泡玛特 / TNTSPACE）
        ],
        "post_commands": [
            {"label": "盲盒图鉴数据源导入（catalog_series / catalog_style）",
             "module": "scripts.import_blind_box_catalog", "cwd": "backend"},
        ],
    },
    "video": {
        "label": "视频子系统",
        "code": "video",
        "url": "/video/",
        "description": "视频业务表与菜单种子已包含在公共基线 sql/common/base_schema.sql 中，无独立增量 SQL",
        "sources": [],
        "post_commands": [],
    },
    "property": {
        "label": "物业子系统",
        "code": "property",
        "url": "/property/",
        "description": "物业侧栏、菜单目录层级与路由后端化",
        "sources": [
            "sql/property/schema_property_menu.sql",          # 14
            "sql/property/schema_property_menu_dir.sql",      # 15
            "sql/property/schema_property_menu_children.sql", # 16
            "sql/property/schema_property_route.sql",         # 17
        ],
        "post_commands": [],
    },
    "school": {
        "label": "智慧校园子系统",
        "code": "school",
        "url": "/school/",
        "description": "校务账号权限管理、188 张业务表（生成物）与菜单/演示种子",
        "sources": [
            "sql/school/schema_school_system_admin.sql",      # 20
            "sql/school/schema_school.sql",                   # 21 生成物，勿手改
        ],
        "post_commands": [
            {
                "label": "校务种子数据（python3 -m school.seed）",
                "module": "school.seed",
                "cwd": str(BACKEND_DIR),
                "seedOnly": True,
            },
        ],
    },
}

SYSTEM_KEYS = tuple(SYSTEMS.keys())

# 全部前滚源文件，用于校验清单与 backend/sql/ 实际脚本一一对应（无遗漏、无重复）
ALL_SOURCES = (tuple(COMMON_SOURCES) +
               tuple(src for meta in SYSTEMS.values() for src in meta["sources"]))


def rollback_of(source: str) -> str | None:
    """返回前滚脚本对应的回滚脚本相对路径；公共基线无配套回滚。"""
    if source.endswith("base_schema.sql"):
        return None
    path = Path(source)
    if path.name.startswith("schema_") and path.name.endswith(".sql"):
        return str(path.with_name("rollback_" + path.name[len("schema_"):]))
    return None


def group_sources(group: str) -> list[str]:
    """返回分组的前滚源文件列表，group 取 'common' 或系统 key。"""
    if group == "common":
        return list(COMMON_SOURCES)
    if group in SYSTEMS:
        return list(SYSTEMS[group]["sources"])
    raise KeyError(f"未知分组：{group}")


def group_rollbacks(group: str) -> list[str]:
    """返回分组的回滚源文件列表（按前滚逆序，保证依赖安全）。"""
    rollbacks = [rollback_of(src) for src in reversed(group_sources(group))]
    return [item for item in rollbacks if item]
