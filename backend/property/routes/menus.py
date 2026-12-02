"""物业子系统侧栏菜单：从 sys_menu 读取，按当前用户权限过滤。

物业菜单的 visible_flag 恒为 0（避免串入平台侧栏的 rbac.load_menus），
因此这里按 sub_code + status 判定可见，不使用 visible_flag。
"""
from flask import Blueprint, g

import db
from ..auth import require_login
from core import i18n_store
from core.rbac import load_identity
from responses import ok

bp = Blueprint("property_menus", __name__, url_prefix="/api/system")

SUB_CODE = "property"


@bp.get("/menus")
@require_login
def list_menus():
    """返回当前用户可见的物业菜单树（DIR/MENU，BUTTON 由前端权限码控制）。"""
    user = g.property_user
    identity = load_identity(user)
    permissions = set(identity.get("permissions") or [])
    is_admin = "*" in permissions or (user.get("role") or "") == "admin"

    rows = db.query(
        "SELECT id, menu_code, parent_id, menu_type, title, route_path, icon_key, "
        "permission_code, sort_no FROM sys_menu "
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
    items = [{
        "id": row["id"],
        "code": row["menu_code"],
        "parentId": row["parent_id"] or 0,
        "type": row["menu_type"],
        "title": row["title"],
        "i18n": title_i18n.get(row["id"], {}),
        "path": row["route_path"] or "",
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
        return [
            {**node, "children": grow(node["id"])}
            for node in by_parent.get(parent_id, [])
        ]

    return ok({"items": grow(0)})
