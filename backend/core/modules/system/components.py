"""组件标识注册表：按子系统维护菜单「组件标识」下拉的候选项。

sub_code 约定与 sys_menu 一致：main=主系统，其余为 sys_subsystem.sub_code。
严格隔离：options 只返回指定系统的启用项；菜单保存时按该菜单 sub_code 校验。

component_path 是「标识 -> 前端 views 下 .vue 文件」的登记关系：平台动态路由
构建期用 import.meta.glob 发现文件，运行期按菜单节点下发的 component_path 解析，
因此新增页面只需在本页登记一次，不再手改 dynamic.ts。
"""
from flask import Blueprint, request

import db
from auth import require_login
from responses import fail, ok
from core.security import require_perm
from .support import (
    bump_permission_version, get_conn, like, normalize_sub_code, page_args, system_options,
)

bp = Blueprint("system_components", __name__)


def _normalize_sub(value) -> str:
    """空值归一到 main 后再做系统隔离。"""
    return normalize_sub_code(value)


def _item(row):
    return {
        "id": row["id"],
        "subCode": normalize_sub_code(row["sub_code"]),
        "componentKey": row["component_key"],
        "componentPath": row.get("component_path") or "",
        "label": row["label"] or row["component_key"],
        "sortNo": row["sort_no"],
        "enabled": bool(row["status"]),
    }


def _subsystems():
    """可选系统列表：主系统 + 已登记子系统。"""
    return system_options()


@bp.get("")
@require_login
@require_perm("system:component:list")
def list_components():
    page, size = page_args()
    sub_code = _normalize_sub(request.args.get("subCode"))
    has_sub = "all" not in (request.args.get("subCode") or "").lower()
    kw = like(request.args.get("keyword"))
    path_kw = like(request.args.get("componentPath"))

    where, args = ["1=1"], []
    if has_sub:
        where.append("sub_code = %s")
        args.append(sub_code)
    if path_kw:
        where.append("component_path LIKE %s")
        args.append(path_kw)
    if kw:
        where.append("(component_key LIKE %s OR label LIKE %s OR component_path LIKE %s)")
        args.extend([kw, kw, kw])
    clause = " AND ".join(where)

    total = db.query(
        f"SELECT COUNT(*) AS n FROM sys_menu_component WHERE {clause}", args, one=True
    )
    rows = db.query(
        f"SELECT * FROM sys_menu_component WHERE {clause} "
        "ORDER BY sub_code, sort_no, id LIMIT %s OFFSET %s",
        args + [size, (page - 1) * size],
    ) or []
    return ok({
        "items": [_item(row) for row in rows],
        "total": int((total or {}).get("n") or 0),
        "page": page,
        "pageSize": size,
        "subsystems": _subsystems(),
    })


@bp.get("/options")
@require_login
def component_options():
    """按 subCode 返回启用的组件标识，供菜单表单联动；不要求管理权限（菜单编辑者需可见候选）。"""
    sub_code = _normalize_sub(request.args.get("subCode"))
    rows = db.query(
        "SELECT component_key, label, component_path FROM sys_menu_component "
        "WHERE sub_code = %s AND status = 1 ORDER BY sort_no, id",
        (sub_code,),
    ) or []
    return ok({
        "items": [
            {
                "value": row["component_key"],
                "label": row["label"] or row["component_key"],
                "path": row.get("component_path") or "",
            }
            for row in rows
        ],
        "subCode": sub_code,
    })


def _payload(data, existing=None):
    old = existing or {}
    sub_code = _normalize_sub(
        data.get("subCode", old.get("sub_code", ""))
    )
    key = str(data.get("componentKey") or old.get("component_key") or "").strip()
    label = str(data.get("label") or old.get("label") or "").strip()
    if not key:
        return None, "组件标识不能为空"
    if len(key) > 64 or not all(c.isalnum() or c in "_-" for c in key):
        return None, "组件标识只能包含字母、数字、下划线和短横线（≤64 字符）"
    if not label:
        label = key
    path = str(data.get("componentPath") or old.get("component_path") or "").strip()
    path = path.replace("\\", "/").lstrip("/")
    if path.startswith("src/views/"):
        path = path[len("src/views/"):]
    if len(path) > 255 or (path and (
        not path.endswith(".vue") or ".." in path
        or not all((c.isalnum() or c in "_-/.") for c in path)
    )):
        return None, "组件路径须为 views 下的 .vue 相对路径，例如 system/UserManagePage.vue"
    try:
        sort_no = int(data.get("sortNo", old.get("sort_no", 0)) or 0)
    except (TypeError, ValueError):
        return None, "排序必须是数字"
    return {
        "sub_code": sub_code,
        "component_key": key,
        "component_path": path,
        "label": label[:100],
        "sort_no": sort_no,
        "status": 1 if data.get("enabled", old.get("status", 1)) else 0,
    }, None


@bp.post("")
@require_login
@require_perm("system:component:create")
def create_component():
    body = request.get_json(silent=True) or {}
    payload, error = _payload(body)
    if error:
        return fail(error)
    if db.query(
        "SELECT id FROM sys_menu_component WHERE sub_code = %s AND component_key = %s",
        (payload["sub_code"], payload["component_key"]), one=True,
    ):
        return fail("该系统中已存在相同组件标识")
    conn = get_conn()
    try:
        cols = ", ".join(payload)
        marks = ", ".join(["%s"] * len(payload))
        conn.execute(
            f"INSERT INTO sys_menu_component ({cols}) VALUES ({marks})",
            tuple(payload.values()),
        )
        new_id = conn.lastrowid
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    bump_permission_version()
    return ok({"id": new_id})


@bp.put("/<int:component_id>")
@require_login
@require_perm("system:component:update")
def update_component(component_id):
    existing = db.query(
        "SELECT * FROM sys_menu_component WHERE id = %s", (component_id,), one=True
    )
    if not existing:
        return fail("组件标识不存在", 404)
    body = request.get_json(silent=True) or {}
    payload, error = _payload(body, existing)
    if error:
        return fail(error)
    if db.query(
        "SELECT id FROM sys_menu_component WHERE sub_code = %s AND component_key = %s AND id <> %s",
        (payload["sub_code"], payload["component_key"], component_id), one=True,
    ):
        return fail("该系统中已存在相同组件标识")
    conn = get_conn()
    try:
        sets = ", ".join(f"{key} = %s" for key in payload)
        conn.execute(
            f"UPDATE sys_menu_component SET {sets} WHERE id = %s",
            tuple(payload.values()) + (component_id,),
        )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    bump_permission_version()
    return ok({"id": component_id})


@bp.delete("/<int:component_id>")
@require_login
@require_perm("system:component:delete")
def delete_component(component_id):
    if not db.query(
        "SELECT id FROM sys_menu_component WHERE id = %s", (component_id,), one=True
    ):
        return fail("组件标识不存在", 404)
    conn = get_conn()
    try:
        conn.execute("DELETE FROM sys_menu_component WHERE id = %s", (component_id,))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    bump_permission_version()
    return ok({"id": component_id})
