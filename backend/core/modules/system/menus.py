"""菜单管理：树形 CRUD。

component_key 必须落在「组件标识注册表」中，且必须与菜单所属系统（sub_code）一致，
禁止下发任意路径，避免后端被篡改后注入路由，也防止跨系统引用组件。
"""
from flask import Blueprint, request

import db
from auth import require_login
from responses import fail, ok
from core.security import require_perm
from core import i18n_store
from .support import (
    MAIN_SUBSYSTEM_CODE, bump_permission_version, get_conn, normalize_sub_code, system_options,
)

bp = Blueprint("system_menus", __name__)

MENU_TYPES = ("DIR", "MENU", "BUTTON")


def home_code_for(sub_code):
    """某系统当前主页菜单编码；未配置或旧库无列时返回空串（前端回退内置编码）。"""
    try:
        row = db.query(
            "SELECT menu_code FROM sys_menu WHERE sub_code = %s AND is_home = 1 "
            "AND status = 1 AND menu_type IN ('DIR','MENU') LIMIT 1",
            (normalize_sub_code(sub_code),), one=True,
        )
    except Exception:  # noqa: BLE001 - 迁移未执行时降级为前端内置编码
        return ""
    return (row or {}).get("menu_code") or ""


def _menu(row, title_i18n=None):
    return {
        "id": row["id"], "code": row["menu_code"], "parentId": row["parent_id"] or 0,
        "type": row["menu_type"], "title": row["title"], "i18n": title_i18n or {},
        "path": row["route_path"] or "",
        "componentKey": row["component_key"] or "", "redirectPath": row["redirect_path"] or "",
        "icon": row["icon_key"] or "", "permission": row["permission_code"] or "",
        "linkUrl": row["link_url"] or "", "visible": bool(row["visible_flag"]),
        "cache": bool(row["cache_flag"]), "sortNo": row["sort_no"],
        "enabled": bool(row["status"]), "subCode": normalize_sub_code(row.get("sub_code")),
        "isHome": bool(row.get("is_home")),
        "buttons": [], "children": [],
    }


def _tree(rows, keep=None):
    """BUTTON 行不进入菜单树，改为聚合到父菜单的 buttons 字段。

    这样菜单管理页只维护目录/菜单层级，按钮在弹窗底部以动态列表维护；
    BUTTON 行仍留在 sys_menu，角色授权（role_menus）继续按行勾选。
    """
    button_rows = [row for row in rows if row["menu_type"] == "BUTTON"]
    title_i18n = i18n_store.load_map(
        "menu", [row["id"] for row in rows if row["menu_type"] != "BUTTON"], "title"
    )
    desc_i18n = i18n_store.load_map("menu_button", [row["id"] for row in button_rows], "desc")

    nodes = {}
    buttons_by_parent = {}
    visible_ids = {row["id"] for row in rows if keep is None or keep(row)}
    for row in rows:
        if row["menu_type"] == "BUTTON":
            buttons_by_parent.setdefault(row["parent_id"], []).append({
                "id": row["id"], "code": row["permission_code"] or "",
                "desc": row["title"] or "", "i18n": desc_i18n.get(row["id"], {}),
            })
            continue
        nodes[row["id"]] = _menu(row, title_i18n.get(row["id"], {}))
    roots = []
    for row in rows:
        if row["menu_type"] == "BUTTON":
            continue
        if row["id"] not in visible_ids:
            continue
        node = nodes[row["id"]]
        node["buttons"] = buttons_by_parent.get(row["id"], [])
        parent = nodes.get(row["parent_id"] or 0)
        if parent and parent["id"] != node["id"] and parent["id"] in visible_ids:
            parent["children"].append(node)
        else:
            roots.append(node)
    return roots


# 管理列表单独挂 /tree：/api/system/menus 的 GET 已被 rbac 可见菜单树占用，
# 同路径会被前一个注册抢占，导致菜单管理页拿到的是简化结构。
@bp.get("/tree")
@require_login
@require_perm("system:menu:list")
def list_menus():
    # 按归属系统切片：前端菜单管理页用 tab 切换系统；不传或 all 时保持兼容（全量）。
    sub_code = (request.args.get("subCode") or "").strip()
    if sub_code and sub_code.lower() != "all":
        sub_code = normalize_sub_code(sub_code)
        # 带子孙的父链一并取出，避免父菜单缺行导致子树被误判为根。
        rows = db.query(
            "SELECT * FROM sys_menu WHERE sub_code = %s ORDER BY sort_no, id", (sub_code,)
        ) or []
        ids = {row["id"] for row in rows}
        parent_ids = {row["parent_id"] or 0 for row in rows} - {0}
        if parent_ids:
            marks = ",".join(["%s"] * len(parent_ids))
            ancestors = db.query(
                f"SELECT * FROM sys_menu WHERE id IN ({marks})", tuple(parent_ids)
            ) or []
            for row in ancestors:
                if row["id"] not in ids:
                    rows.append(row)
                    ids.add(row["id"])
        # 树只保留目标系统节点，父链仅用于连接，不作为根节点展示。
        tree_rows = [row for row in rows if normalize_sub_code(row.get("sub_code")) == sub_code]
    else:
        sub_code = ""
        rows = db.query("SELECT * FROM sys_menu ORDER BY sort_no, id") or []
        tree_rows = rows

    # 按系统分组下发组件标识选项，供菜单表单「归属系统」联动；保留 componentWhitelist 兼容旧调用。
    comps = db.query(
        "SELECT sub_code, component_key, label, component_path, path_type, sort_no, id "
        "FROM sys_menu_component WHERE status = 1 ORDER BY sub_code, sort_no, id"
    ) or []
    grouped = {}
    for row in comps:
        sub = normalize_sub_code(row["sub_code"])
        grouped.setdefault(sub, []).append({
            "id": row["id"],"value": row["component_key"],
            "label": row["label"] or row["component_key"],
            "path": row.get("component_path") or "",
            "pathType": row.get("path_type") or "MENU",
        })
    keep = None if not sub_code else (lambda r: normalize_sub_code(r.get("sub_code")) == sub_code)
    return ok({
        "items": _tree(rows, keep),
        "componentWhitelist": sorted({c["component_key"] for c in comps}),
        "componentOptions": grouped,
        "subsystems": system_options(),
        "menuTypes": list(MENU_TYPES),
        "homeCode": home_code_for(sub_code) if sub_code else "",
    })


@bp.get("/counts")
@require_login
@require_perm("system:menu:list")
def menu_counts():
    """按系统汇总菜单行数（目录/菜单；按钮聚合在菜单行内），供菜单管理左侧系统树计数。

    单次聚合查询替代前端按系统逐个拉取菜单树统计，幂等只读。
    """
    rows = db.query(
        "SELECT sub_code, COUNT(*) AS total FROM sys_menu "
        "WHERE menu_type IN ('DIR','MENU') GROUP BY sub_code"
    ) or []
    counts = {normalize_sub_code(row["sub_code"]): int(row["total"]) for row in rows}
    return ok({"counts": counts})


def _validate(data, existing=None):
    menu_type = str(data.get("type") or (existing or {}).get("menu_type") or "MENU")
    if menu_type not in MENU_TYPES:
        return None, "菜单类型无效"
    component = str(data.get("componentKey") or (existing or {}).get("component_key") or "")
    sub_code = normalize_sub_code(
        data.get("subCode") if data.get("subCode") is not None
        else (existing or {}).get("sub_code") or ""
    )
    if component:
        comp = db.query(
            "SELECT path_type FROM sys_menu_component WHERE sub_code = %s AND component_key = %s AND status = 1",
            (sub_code, component), one=True,
        )
        if not comp:
            sys_name = "主系统" if sub_code == MAIN_SUBSYSTEM_CODE else sub_code
            return None, f"组件标识「{component}」不在「{sys_name}」的可用标识中，请先在「组件标识管理」中登记"
        # 目录菜单选目录标识，页面菜单选页面标识；后端强校验，避免绕过前端下拉混选。
        expected = "DIR" if menu_type == "DIR" else "MENU"
        actual = comp.get("path_type") or "MENU"
        if actual != expected:
            actual_text = "目录" if actual == "DIR" else "页面"
            menu_text = "目录" if menu_type == "DIR" else "菜单"
            return None, f"组件标识「{component}」是{actual_text}类型，{menu_text}类型不能引用"
    code = str(data.get("code") or (existing or {}).get("menu_code") or "").strip()
    if not code:
        return None, "菜单编码不能为空"
    permission = str(data.get("permission") or (existing or {}).get("permission_code") or "")
    if permission and not permission.count(":") >= 1:
        return None, "权限码格式应为 模块:动作，例如 system:user:list"
    title = str(data.get("title") or (existing or {}).get("title") or "").strip()
    if not title:
        return None, "菜单名称不能为空"
    # MENU 必须有路由路径：动态路由只注册有 path 的节点，空路径菜单在侧栏可见但点不开。
    # DIR 可留空（纯分组，由子节点承载）；BUTTON 不参与路由。
    path_value = str(data.get("path") if data.get("path") is not None
                     else (existing or {}).get("route_path") or "").strip()
    if menu_type == "MENU" and not path_value:
        return None, "菜单类型必须填写路由路径，否则无法生成页面"
    is_home = bool(data.get("isHome"))
    if is_home and menu_type not in ("DIR", "MENU"):
        return None, "只有目录或菜单可以设为主页"
    return {
        "menu_code": code,
        "parent_id": int(data.get("parentId") or 0),
        "menu_type": menu_type,
        "title": str(data.get("title") or "").strip(),
        "route_path": str(data.get("path") or "").strip(),
        "component_key": component,
        "redirect_path": str(data.get("redirectPath") or "").strip(),
        "icon_key": str(data.get("icon") or "").strip(),
        "permission_code": permission,
        "link_url": str(data.get("linkUrl") or "").strip(),
        "visible_flag": 1 if data.get("visible", True) else 0,
        "cache_flag": 1 if data.get("cache") else 0,
        "sort_no": int(data.get("sortNo") or 0),
        "status": 1 if data.get("enabled", True) else 0,
        "sub_code": sub_code,
        "is_home": 1 if is_home else 0,
    }, None


def _apply_home(conn, payload, menu_id=None, old_sub_code=None):
    """同系统主页唯一：设为主页时先清除该系统其他菜单的 is_home。"""
    if not payload.get("is_home"):
        return
    codes = {payload["sub_code"]}
    if old_sub_code and normalize_sub_code(old_sub_code) != payload["sub_code"]:
        codes.add(normalize_sub_code(old_sub_code))
    for code in codes:
        if menu_id:
            conn.execute(
                "UPDATE sys_menu SET is_home = 0 WHERE sub_code = %s AND id <> %s",
                (code, menu_id),
            )
        else:
            conn.execute("UPDATE sys_menu SET is_home = 0 WHERE sub_code = %s", (code,))


def _sync_buttons(conn, menu_id, menu_type, menu_code, buttons):
    """在菜单事务内同步底部按钮列表（BUTTON 行仍参与 RBAC 授权）。

    buttons: [{"id"?: int, "code": 权限码, "desc": 描述}]；未提交到的旧按钮删除，
    并同步清理角色授权，避免出现无菜单归属的孤儿授权。
    """
    if menu_type != "MENU" and buttons:
        raise ValueError("只有菜单类型才能维护按钮")
    items = buttons if isinstance(buttons, list) else []
    seen = set()
    normalized = []
    for index, item in enumerate(items):
        if not isinstance(item, dict):
            raise ValueError("按钮格式无效")
        code = str(item.get("code") or "").strip()
        desc = str(item.get("desc") or "").strip()
        if not code:
            raise ValueError(f"第 {index + 1} 个按钮的权限码不能为空")
        if not desc:
            raise ValueError(f"第 {index + 1} 个按钮的描述不能为空")
        if code.count(":") < 1:
            raise ValueError(f"按钮权限码格式应为 模块:动作：{code}")
        if code in seen:
            raise ValueError(f"按钮权限码重复：{code}")
        seen.add(code)
        normalized.append({
            "id": int(item.get("id") or 0),
            "code": code,
            "desc": desc,
            "i18n": i18n_store.normalize_values(item.get("i18n")),
            "sort": index + 1,
        })

    existing = {
        row["id"]: row for row in conn.execute(
            "SELECT id, menu_code FROM sys_menu WHERE parent_id = %s AND menu_type = 'BUTTON'",
            (menu_id,),
        ).fetchall()
    }
    keep_ids = set()
    for item in normalized:
        if item["id"] and item["id"] not in existing:
            raise ValueError(f"按钮不存在或不归属当前菜单：{item['id']}")
        if item["id"]:
            keep_ids.add(item["id"])
            conn.execute(
                "UPDATE sys_menu SET title = %s, permission_code = %s, sort_no = %s WHERE id = %s",
                (item["desc"], item["code"], item["sort"], item["id"]),
            )
            i18n_store.save_map(conn, "menu_button", item["id"], "desc", item["i18n"])
            continue
        base = f"{menu_code}-btn-{item['code']}".replace(":", "-")
        button_code = base[:64]
        suffix = 1
        while conn.execute(
            "SELECT id FROM sys_menu WHERE menu_code = %s", (button_code,)
        ).fetchone():
            tail = f"-{suffix}"
            button_code = base[:64 - len(tail)] + tail
            suffix += 1
        conn.execute(
            "INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, permission_code, sort_no, status) "
            "VALUES (%s, %s, 'BUTTON', %s, %s, %s, 1)",
            (button_code, menu_id, item["desc"], item["code"], item["sort"]),
        )
        i18n_store.save_map(conn, "menu_button", conn.lastrowid, "desc", item["i18n"])

    for button_id in set(existing) - keep_ids:
        conn.execute("DELETE FROM sys_role_menu WHERE menu_id = %s", (button_id,))
        i18n_store.delete_refs(conn, "menu_button", [button_id])
        conn.execute("DELETE FROM sys_menu WHERE id = %s", (button_id,))


def _check_parent(payload, menu_id=None):
    """校验父级层级：父级必须存在、类型匹配、且不能是当前节点或其后代。"""
    parent_id = payload["parent_id"]
    if not parent_id:
        return None
    parent = db.query(
        "SELECT id, menu_type FROM sys_menu WHERE id = %s", (parent_id,), one=True
    )
    if not parent:
        return "父菜单不存在"
    parent_type = parent["menu_type"]
    menu_type = payload["menu_type"]
    if menu_type == "DIR" and parent_type != "DIR":
        return "目录只能挂在目录或顶级下"
    if menu_type == "MENU" and parent_type != "DIR":
        return "菜单只能挂在目录下"
    if menu_type == "BUTTON" and parent_type != "MENU":
        return "按钮只能挂在菜单下"
    # 沿父链向上遍历：若回到自身说明会形成环（包括把父级设成自己的孙子）
    seen = set()
    cursor = parent_id
    while cursor:
        if menu_id and cursor == menu_id:
            return "父菜单不能是当前菜单或其子菜单"
        if cursor in seen:
            return "菜单层级存在循环"
        seen.add(cursor)
        row = db.query("SELECT parent_id FROM sys_menu WHERE id = %s", (cursor,), one=True)
        cursor = (row or {}).get("parent_id") or 0
    return None


@bp.post("")
@require_login
@require_perm("system:menu:create")
def create_menu():
    body = request.get_json(silent=True) or {}
    payload, error = _validate(body)
    if error:
        return fail(error)
    if payload["menu_type"] == "BUTTON":
        return fail("按钮请在菜单弹窗底部的按钮列表维护")
    if db.query("SELECT id FROM sys_menu WHERE menu_code = %s", (payload["menu_code"],), one=True):
        return fail("菜单编码已存在")
    error = _check_parent(payload)
    if error:
        return fail(error)
    conn = get_conn()
    try:
        columns = ", ".join(payload)
        marks = ", ".join(["%s"] * len(payload))
        conn.execute(f"INSERT INTO sys_menu ({columns}) VALUES ({marks})", tuple(payload.values()))
        menu_id = conn.lastrowid
        _apply_home(conn, payload, menu_id)
        i18n_store.save_map(conn, "menu", menu_id, "title", body.get("i18n"))
        _sync_buttons(conn, menu_id, payload["menu_type"], payload["menu_code"], body.get("buttons"))
        bump_permission_version(conn)
        conn.commit()
    except ValueError as exc:
        conn.rollback()
        return fail(str(exc))
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    return ok({"id": menu_id})


@bp.put("/<int:menu_id>")
@require_login
@require_perm("system:menu:update")
def update_menu(menu_id):
    existing = db.query("SELECT * FROM sys_menu WHERE id = %s", (menu_id,), one=True)
    if not existing:
        return fail("菜单不存在", 404)
    body = request.get_json(silent=True) or {}
    payload, error = _validate(body, existing)
    if error:
        return fail(error)
    if payload["menu_type"] == "BUTTON":
        return fail("按钮请在菜单弹窗底部的按钮列表维护")
    if db.query("SELECT id FROM sys_menu WHERE menu_code = %s AND id <> %s",
                (payload["menu_code"], menu_id), one=True):
        return fail("菜单编码已存在")
    error = _check_parent(payload, menu_id)
    if error:
        return fail(error)
    conn = get_conn()
    try:
        assignments = ", ".join(f"{key} = %s" for key in payload)
        conn.execute(f"UPDATE sys_menu SET {assignments} WHERE id = %s",
                     tuple(payload.values()) + (menu_id,))
        _apply_home(conn, payload, menu_id, existing.get("sub_code"))
        if "i18n" in body:
            i18n_store.save_map(conn, "menu", menu_id, "title", body["i18n"])
        if "buttons" in body:
            _sync_buttons(conn, menu_id, payload["menu_type"], payload["menu_code"], body["buttons"])
        elif existing["menu_type"] == "MENU" and payload["menu_type"] != "MENU":
            _sync_buttons(conn, menu_id, payload["menu_type"], payload["menu_code"], [])
        bump_permission_version(conn)
        conn.commit()
    except ValueError as exc:
        conn.rollback()
        return fail(str(exc))
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    return ok({"id": menu_id})


@bp.delete("/<int:menu_id>")
@require_login
@require_perm("system:menu:delete")
def delete_menu(menu_id):
    if not db.query("SELECT id FROM sys_menu WHERE id = %s", (menu_id,), one=True):
        return fail("菜单不存在", 404)
    child = db.query(
        "SELECT id, menu_type FROM sys_menu WHERE parent_id = %s LIMIT 1", (menu_id,), one=True
    )
    if child and child["menu_type"] != "BUTTON":
        return fail("存在子菜单，请先删除子项")
    conn = get_conn()
    try:
        button_ids = [
            row["id"] for row in conn.execute(
                "SELECT id FROM sys_menu WHERE parent_id = %s AND menu_type = 'BUTTON'", (menu_id,)
            ).fetchall()
        ]
        for button_id in button_ids:
            conn.execute("DELETE FROM sys_role_menu WHERE menu_id = %s", (button_id,))
            i18n_store.delete_refs(conn, "menu_button", [button_id])
            conn.execute("DELETE FROM sys_menu WHERE id = %s", (button_id,))
        conn.execute("DELETE FROM sys_role_menu WHERE menu_id = %s", (menu_id,))
        i18n_store.delete_refs(conn, "menu", [menu_id])
        conn.execute("DELETE FROM sys_menu WHERE id = %s", (menu_id,))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    bump_permission_version()
    return ok({"id": menu_id})
