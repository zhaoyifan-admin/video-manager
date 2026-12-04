"""物业子系统侧栏菜单：从 sys_menu 读取，按当前用户权限过滤。

物业菜单的 visible_flag 恒为 0（避免串入平台侧栏的 rbac.load_menus），
因此这里按 sub_code + status 判定可见，不使用 visible_flag。
"""
import json

from flask import Blueprint, g

import db
from ..auth import require_login
from core import i18n_store
from core.customer_context import is_platform_admin
from core.rbac import load_identity
from core.modules.system.menus import home_code_for
from responses import ok

bp = Blueprint("property_menus", __name__, url_prefix="/api/system")

SUB_CODE = "property"


def _component_paths():
    """物业组件标识 -> views 相对路径；与 rbac._component_paths 同口径，按系统隔离。"""
    rows = db.query(
        "SELECT component_key, component_path FROM sys_menu_component "
        "WHERE sub_code = %s AND status = 1",
        (SUB_CODE,),
    ) or []
    return {row["component_key"]: row["component_path"] or "" for row in rows}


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
    """返回当前用户可见的物业菜单树（DIR/MENU，BUTTON 由前端权限码控制）。"""
    user = g.property_user
    identity = load_identity(user)
    permissions = set(identity.get("permissions") or [])
    # 只有平台运营方超管才豁免菜单过滤；客户方 admin 同样受本客户角色授权约束。
    is_admin = "*" in permissions or is_platform_admin(user)

    rows = db.query(
        "SELECT id, menu_code, parent_id, menu_type, title, route_path, icon_key, "
        "component_key, component_props, route_hidden, permission_code, sort_no FROM sys_menu "
        "WHERE sub_code = %s AND status = 1 AND menu_type IN ('DIR', 'MENU') "
        "ORDER BY sort_no, id",
        (SUB_CODE,),
    ) or []

    if not is_admin:
        # 无权限码的目录由可见子节点决定；有权限码的菜单必须已授权。
        allowed = {
            row["id"] for row in rows
            if not row["permission_code"] or row["permission_code"] in permissions
        }
        rows = [row for row in rows if row["id"] in allowed]

    title_i18n = i18n_store.load_map("menu", [row["id"] for row in rows], "title")
    component_paths = _component_paths()
    items = []
    for row in rows:
        key = (row.get("component_key") or "").strip() or row["menu_code"]
        items.append({
            "id": row["id"],
            "code": row["menu_code"],
            "parentId": row["parent_id"] or 0,
            "type": row["menu_type"],
            "title": row["title"],
            "i18n": title_i18n.get(row["id"], {}),
            "path": row["route_path"] or "",
            "componentKey": row.get("component_key") or "",
            "componentPath": component_paths.get(key, ""),
            "componentProps": _component_props(row.get("component_props")),
            "hidden": bool(row.get("route_hidden")),
            "icon": row["icon_key"] or "",
            "permission": row["permission_code"] or "",
            "sort": row["sort_no"],
        })

    by_parent = {}
    for item in items:
        by_parent.setdefault(item["parentId"], []).append(item)
    for children in by_parent.values():
        children.sort(key=lambda node: (node["sort"], node["id"]))

    def grow(parent_id):
        return [
            {**node, "children": grow(node["id"])}
            for node in by_parent.get(parent_id, [])
        ]

    return ok({"items": grow(0), "homeCode": home_code_for(SUB_CODE)})
