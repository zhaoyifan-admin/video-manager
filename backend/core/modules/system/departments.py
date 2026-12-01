"""部门管理：树形 CRUD + ancestor_path 维护。

ancestor_path 形如 /1/3/，用 LIKE '/1/3/%' 可一次性查出所有后代部门（P3 数据范围消费）。
"""
from flask import Blueprint, g, request

import db
from auth import require_login
from responses import fail, ok
from core.security import can_assign_dept, dept_scope, require_perm
from .support import get_conn
from .support import  page_args

bp = Blueprint("system_departments", __name__)

# 部门详情字段：JSON key -> sys_dept 列名。树结构字段（parentId/ancestorPath）单独处理。
DETAIL_FIELDS = (
    ("shortName", "short_name"),
    ("category", "category"),
    ("nature", "nature"),
    ("deptLevel", "dept_level"),
    ("region", "region"),
    ("contact", "contact"),
    ("phone", "phone"),
    ("email", "email"),
    ("fax", "fax"),
    ("zipCode", "zip_code"),
    ("icon", "icon"),
    ("address", "address"),
    ("remark", "remark"),
)
DETAIL_COLUMNS = tuple(column for _, column in DETAIL_FIELDS)
BASE_COLUMNS = (
    "dept_code", "parent_id", "ancestor_path", "dept_name",
    "leader_user_id", "sort_no", "enabled_flag",
)
UPDATE_COLUMNS = (
    "dept_code", "parent_id", "dept_name",
    "leader_user_id", "sort_no", "enabled_flag",
) + DETAIL_COLUMNS


def _text(value: object, limit: int | None = None) -> str:
    text = str(value or "").strip()
    return text[:limit] if limit else text


def _detail_values(data: dict, existing: dict | None = None) -> tuple[str, ...]:
    """新增时取 data；编辑时缺失字段沿用 existing，避免误清空。"""
    return tuple(
        _text(data[key] if key in data else (existing or {}).get(column, ""),
              200 if key == "remark" else None)
        for key, column in DETAIL_FIELDS
    )


def _dept(row):
    detail = {key: _text(row.get(column)) for key, column in DETAIL_FIELDS}
    return {
        "id": row["id"], "code": row["dept_code"], "parentId": row["parent_id"] or 0,
        "ancestorPath": row["ancestor_path"], "name": row["dept_name"],
        "leaderUserId": row["leader_user_id"] or 0, "sortNo": row["sort_no"],
        "enabled": bool(row["enabled_flag"]), "userCount": row.get("user_count", 0),
        **detail,
        "children": [],
    }


def _tree(rows):
    nodes = {row["id"]: _dept(row) for row in rows}
    roots = []
    for row in rows:
        node = nodes[row["id"]]
        parent = nodes.get(row["parent_id"])
        if parent and parent["id"] != node["id"]:
            parent["children"].append(node)
        else:
            roots.append(node)
    return roots


def _path(conn, parent_id):
    """由父部门推导新部门的 ancestor_path。"""
    if not parent_id:
        return "/"
    parent = conn.execute("SELECT ancestor_path FROM sys_dept WHERE id = %s", (parent_id,)).fetchone()
    if not parent:
        raise ValueError("父部门不存在")
    return f"{parent['ancestor_path']}{parent_id}/"


@bp.get("")
@require_login
@require_perm("system:dept:list")
@dept_scope()
def list_departments():
    where, args = "", []
    if not g.scope_dept_all:
        ids = g.scope_dept_ids or [0]
        where = f"WHERE d.id IN ({','.join(['%s'] * len(ids))})"
        args = ids
    rows = db.query(
        "SELECT d.*, (SELECT COUNT(*) FROM sys_user_profile p WHERE p.dept_id = d.id) user_count "
        f"FROM sys_dept d {where} ORDER BY d.sort_no, d.id", args
    )
    return ok({"items": _tree(rows)})


@bp.post("")
@require_login
@require_perm("system:dept:create")
def create_department():
    data = request.get_json(silent=True) or {}
    code = str(data.get("code") or "").strip()
    name = str(data.get("name") or "").strip()
    if not code or not name:
        return fail("部门编码与名称不能为空")
    if db.query("SELECT id FROM sys_dept WHERE dept_code = %s", (code,), one=True):
        return fail("部门编码已存在")
    conn = get_conn()
    try:
        parent_id = int(data.get("parentId") or 0)
        if not can_assign_dept(g.user, parent_id):
            return fail("父部门不在当前数据范围内")
        path = _path(conn, parent_id)
        base_values = (
            code, parent_id, path, name,
            int(data.get("leaderUserId") or 0), int(data.get("sortNo") or 0),
            1 if data.get("enabled", True) else 0,
        )
        columns = BASE_COLUMNS + DETAIL_COLUMNS
        marks = ", ".join(["%s"] * len(columns))
        result = conn.execute(
            f"INSERT INTO sys_dept ({', '.join(columns)}) VALUES ({marks})",
            base_values + _detail_values(data),
        )
        conn.commit()
    except ValueError as exc:
        conn.rollback()
        return fail(str(exc))
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    return ok({"id": result.lastrowid})


def _descendant_ids(conn, dept_id):
    """含自身的所有后代 ID。"""
    row = conn.execute("SELECT ancestor_path FROM sys_dept WHERE id = %s", (dept_id,)).fetchone()
    if not row:
        return []
    path = f"{row['ancestor_path']}{dept_id}/%"
    return [r["id"] for r in conn.execute(
        "SELECT id FROM sys_dept WHERE ancestor_path LIKE %s", (path,)
    ).fetchall()]


@bp.put("/<int:dept_id>")
@require_login
@require_perm("system:dept:update")
def update_department(dept_id):
    data = request.get_json(silent=True) or {}
    existing = db.query("SELECT * FROM sys_dept WHERE id = %s", (dept_id,), one=True)
    if not existing:
        return fail("部门不存在", 404)
    if not can_assign_dept(g.user, dept_id):
        return fail("无权操作该部门", 403)
    parent_id = int(data.get("parentId") or 0)
    if not can_assign_dept(g.user, parent_id):
        return fail("父部门不在当前数据范围内")
    check_conn = get_conn()
    try:
        descendants = _descendant_ids(check_conn, dept_id)
    finally:
        check_conn.close()
    if parent_id == dept_id or parent_id in descendants:
        return fail("父部门不能是自己或后代部门")
    code = str(data.get("code") or existing["dept_code"]).strip()
    if db.query("SELECT id FROM sys_dept WHERE dept_code = %s AND id <> %s", (code, dept_id), one=True):
        return fail("部门编码已存在")
    conn = get_conn()
    try:
        path = _path(conn, parent_id)
        base_values = (
            code, parent_id, str(data.get("name") or existing["dept_name"]).strip(),
            int(data.get("leaderUserId") or existing["leader_user_id"]),
            int(data.get("sortNo") or existing["sort_no"]),
            1 if data.get("enabled", True) else 0,
        )
        assignments = ", ".join(f"{column} = %s" for column in UPDATE_COLUMNS)
        conn.execute(
            f"UPDATE sys_dept SET {assignments} WHERE id = %s",
            base_values + _detail_values(data, existing) + (dept_id,),
        )
        # 父链变化后同步刷新所有后代的 ancestor_path。
        descendants = _descendant_ids(conn, dept_id)
        old_prefix = f"{existing['ancestor_path']}{dept_id}/"
        new_prefix = f"{path}{dept_id}/"
        for child in descendants:
            row = conn.execute("SELECT ancestor_path FROM sys_dept WHERE id = %s", (child,)).fetchone()
            if row and row["ancestor_path"].startswith(old_prefix):
                updated = new_prefix + row["ancestor_path"][len(old_prefix):]
                conn.execute("UPDATE sys_dept SET ancestor_path = %s WHERE id = %s", (updated, child))
        conn.commit()
    except ValueError as exc:
        conn.rollback()
        return fail(str(exc))
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    return ok({"id": dept_id})


@bp.delete("/<int:dept_id>")
@require_login
@require_perm("system:dept:delete")
def delete_department(dept_id):
    if not can_assign_dept(g.user, dept_id):
        return fail("无权操作该部门", 403)
    conn = get_conn()
    try:
        if conn.execute("SELECT id FROM sys_dept WHERE parent_id = %s LIMIT 1", (dept_id,)).fetchone():
            return fail("存在子部门，请先删除子项")
        if conn.execute("SELECT user_id FROM sys_user_profile WHERE dept_id = %s LIMIT 1",
                        (dept_id,)).fetchone():
            return fail("部门下仍有用户，请先调整用户部门")
        conn.execute("DELETE FROM sys_role_dept WHERE dept_id = %s", (dept_id,))
        conn.execute("DELETE FROM sys_dept WHERE id = %s", (dept_id,))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    return ok({"id": dept_id})
