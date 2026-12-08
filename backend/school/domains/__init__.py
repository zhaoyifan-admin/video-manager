"""路由注册入口。

结构：
- `/api/<域>/<资源>` 由通用 CRUD 引擎按元数据自动注册（覆盖 188 张表）
- `/api/<域>/...` 下的业务专用接口由各域模块补充（如排课冲突检测、流程推进）
"""
from __future__ import annotations

from flask import Blueprint

from ..core.crud import Resource, register_resource
from ..core.routing import DOMAIN_ROUTES, _segment
from ..schema_def import ALL_TABLES
from . import (
    academic, asset, cms, databoard, ecard, finance, hr, meta, platform, portal,
    research, security, space, student, system_admin, workflow,
)

api_bp = Blueprint("school_api", __name__)

#: 各域业务专用接口蓝图
DOMAIN_BLUEPRINTS = (
    portal, platform, space, academic, student, research, hr,
    asset, cms, ecard, security, workflow, databoard, finance, meta,
)

#: 独立前缀的蓝图：(模块, url_prefix)。
#: 「子系统自有管理」走 /api/system-admin，与通用 CRUD 的 /api/<域>/<资源> 隔离，
#: 避免 /api/users、/api/menus 这类裸路径与业务资源撞名。
SYSTEM_ADMIN_BLUEPRINTS = (
    (system_admin, "/api/system-admin"),
)


def register_blueprints(app) -> None:
    """注册全部蓝图到应用。

    注意：Flask 的 `register_blueprint` 会冻结被注册的蓝图，
    因此 CRUD 蓝图与各域子蓝图分开注册，避免注册顺序相互影响。
    """
    # 通用 CRUD：覆盖全部业务表
    crud_bp = Blueprint("school_crud", __name__)
    for table in ALL_TABLES:
        prefix = DOMAIN_ROUTES.get(table.domain)
        if not prefix:
            continue
        segment = _segment(table.name)
        register_resource(crud_bp, Resource(table, prefix=prefix), f"{prefix}/{segment}")
    app.register_blueprint(crud_bp, url_prefix="/api")

    # 各域的业务专用接口
    for module in DOMAIN_BLUEPRINTS:
        app.register_blueprint(module.bp, url_prefix="/api")

    # 独立前缀的蓝图（子系统自有管理）
    for module, prefix in SYSTEM_ADMIN_BLUEPRINTS:
        app.register_blueprint(module.bp, url_prefix=prefix)
