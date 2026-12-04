"""校务侧栏菜单：按 sys_menu 的 school 子树下发，组件路径取自注册表。

菜单 visible_flag 恒为 0（不串入主系统侧栏）；这里按 sub_code + status 判定可见。
前端动态路由从 componentPath 解析组件，不再手写 componentMap；
component_props 下发附加参数（如台账资源名 resource）。
"""
import json

from flask import Blueprint, g

import db
from core import i18n_store
from core.customer_context import is_platform_admin
from core.modules.system.menus import home_code_for

from ..auth import require_login
from ..common import current_customer_id
from ..responses import ok

bp = Blueprint("school_menus", __name__, url_prefix="/api/system")

SUB_CODE = "school"


def _component_props(raw):
    """附加参数按 JSON 下发；脏数据退化为 {}，不影响菜单渲染。"""
    if not raw:
        return {}
    try:
        value = json.loads(raw)
    except (TypeError, ValueError):
        return {}
    return value if isinstance(value, dict) else {}


@bp.get("/menus")
@require_login
def list_menus():
    identity_permissions = set((g.get("user") or {}).get("permissions") or [])
    # load_identity 的权限码由 auth/me 缓存下发；这里直接查身份，避免只依赖 role 快照。
    from core.rbac import load_identity
    identity_permissions = set(load_identity(g.user)["permissions"])
    # 只有平台运营方超管才豁免菜单过滤；客户方 admin 同样受本客户角色授权约束。
    is_admin = "*" in identity_permissions or is_platform_admin(g.user)

    rows = db.query(
        "SELECT m.id, m.menu_code, m.parent_id, m.menu_type, m.title, m.route_path, "
        "m.icon_key, m.permission_code, m.sort_no, m.component_props, c.component_path "
        "FROM sys_menu m LEFT JOIN sys_menu_component c "
        "ON c.sub_code = m.sub_code AND c.status = 1 "
        "AND c.component_key = COALESCE(NULLIF(m.component_key, ''), m.menu_code) "
        "WHERE m.sub_code = %s AND m.status = 1 AND m.menu_type IN ('DIR', 'MENU') "
        "ORDER BY m.sort_no, m.id",
        (SUB_CODE,),
    ) or []

    if not is_admin:
        allowed = {
            row["id"] for row in rows
            if not row["permission_code"] or row["permission_code"] in identity_permissions
        }
        rows = [row for row in rows if row["id"] in allowed]

    title_i18n = i18n_store.load_map("menu", [row["id"] for row in rows], "title")
    items = [{
        "id": row["id"],
        "code": row["menu_code"],
        "subCode": SUB_CODE,
        "parentId": row["parent_id"] or 0,
        "type": row["menu_type"],
        "title": row["title"],
        "i18n": title_i18n.get(row["id"], {}),
        "path": row["route_path"] or "",
        "componentPath": row["component_path"] or "",
        "componentProps": _component_props(row.get("component_props")),
        "icon": row["icon_key"] or "",
        "permission": row["permission_code"] or "",
        "sort": row["sort_no"],
    } for row in rows]

    by_parent = {}
    for item in items:
        by_parent.setdefault(item["parentId"], []).append(item)
    for children in by_parent.values():
        children.sort(key=lambda node: (node["sort"], node["id"]))

    def grow(parent_id):
        return [{**node, "children": grow(node["id"])} for node in by_parent.get(parent_id, [])]

    return ok({
        "items": grow(0),
        "customerId": current_customer_id(),
        "homeCode": home_code_for(SUB_CODE),
    })
