"""学校组织架构：统一自关联树 + sys_dept 同事务映射 + 成员与学期管理。"""
from datetime import date

from flask import Blueprint, g, request

from ..auth import require_login
from ..common import (
    current_customer_id, fetchall, fetchone, fields, page_args, require_perm,
    serialize_row, transaction,
)
from ..responses import fail, ok

bp = Blueprint("school_organization", __name__, url_prefix="/api")

ORG_TYPES = {"college", "major", "grade", "class", "dept"}
MEMBER_TYPES = {"STUDENT", "TEACHER", "ADMIN"}
ORG_FIELDS = ("org_type", "parent_id", "org_name", "org_code", "sort_no", "status")


def _dept_path(conn, dept_id):
    if not dept_id:
        return "/"
    with conn.cursor() as cur:
        cur.execute("SELECT ancestor_path FROM sys_dept WHERE id = %s", (dept_id,))
        row = cur.fetchone()
    if not row:
        return "/"
    base = row["ancestor_path"] if isinstance(row, dict) else row[0]
    return f"{base or '/'}{dept_id}/"


def _validate_parent(cid, parent_id):
    if not parent_id:
        return None
    row = fetchone("SELECT id, dept_id FROM school_org WHERE customer_id=%s AND id=%s AND status=1", (cid, parent_id))
    return row


@bp.get("/orgs")
@require_login
@require_perm("school:org:list")
def list_orgs():
    cid = current_customer_id()
    org_type = request.args.get("orgType") or request.args.get("org_type") or ""
    keyword = (request.args.get("keyword") or "").strip()
    sql = (
        "SELECT o.*, (SELECT COUNT(*) FROM school_org_member m "
        "WHERE m.org_id=o.id AND m.status=1) AS member_count "
        "FROM school_org o WHERE o.customer_id=%s"
    )
    args = [cid]
    if org_type in ORG_TYPES:
        sql += " AND o.org_type=%s"
        args.append(org_type)
    if keyword:
        sql += " AND (o.org_name LIKE %s OR o.org_code LIKE %s)"
        args.extend([f"%{keyword}%", f"%{keyword}%"])
    sql += " ORDER BY o.sort_no, o.id"
    rows = fetchall(sql, args)
    items = []
    for row in rows:
        item = serialize_row(row)
        item["memberCount"] = int(row.get("member_count") or 0)
        items.append(item)
    by_parent = {}
    for item in items:
        by_parent.setdefault(item["parentId"], []).append(item)

    def grow(parent_id):
        return [{**node, "children": grow(node["id"])} for node in by_parent.get(parent_id, [])]

    # 只按 org_type 过滤时，保留被过滤节点的父链以便前端树形展示。
    roots = by_parent.get(0, []) if not org_type else items
    return ok({"items": roots if not org_type else items, "tree": grow(0)})


@bp.post("/orgs")
@require_login
@require_perm("school:org:create")
def create_org():
    cid = current_customer_id()
    data = fields(request.get_json(silent=True) or {}, ORG_FIELDS)
    org_type = data.get("org_type")
    org_name = str(data.get("org_name") or "").strip()
    if org_type not in ORG_TYPES or not org_name:
        return fail("组织类型或名称不合法")
    parent_id = int(data.get("parent_id") or 0)
    parent = _validate_parent(cid, parent_id)
    if parent_id and not parent:
        return fail("上级组织不存在")
    org_code = str(data.get("org_code") or "").strip() or f"ORG-{org_type.upper()}"
    if fetchone("SELECT id FROM school_org WHERE customer_id=%s AND org_code=%s", (cid, org_code)):
        return fail("组织编码已存在")
    dept_code = f"SCHOOL-{cid}-{org_code}"[:64]
    with transaction() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO sys_dept (dept_code, parent_id, ancestor_path, dept_name, category, sort_no, enabled_flag) "
                "VALUES (%s,%s,%s,%s,%s,%s,%s)",
                (dept_code, int(parent["dept_id"] or 0) if parent else 0,
                 _dept_path(conn, int(parent["dept_id"] or 0) if parent else 0),
                 org_name[:64], "school", int(data.get("sort_no") or 0), int(data.get("status", 1))),
            )
            dept_id = cur.lastrowid
            path = _dept_path(conn, int(parent["id"] or 0)) if parent else "/"
            if parent:
                path = f"{parent.get('ancestor_path') or '/'}{parent['id']}/"
            cur.execute(
                "INSERT INTO school_org "
                "(customer_id, org_type, parent_id, ancestor_path, org_name, org_code, dept_id, sort_no, status) "
                "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                (cid, org_type, parent_id, path, org_name, org_code, dept_id,
                 int(data.get("sort_no") or 0), int(data.get("status", 1))),
            )
            org_id = cur.lastrowid
    return ok({"id": org_id, "deptId": dept_id})


@bp.put("/orgs/<int:org_id>")
@require_login
@require_perm("school:org:update")
def update_org(org_id):
    cid = current_customer_id()
    row = fetchone("SELECT * FROM school_org WHERE customer_id=%s AND id=%s", (cid, org_id))
    if not row:
        return fail("组织不存在", 404)
    data = fields(request.get_json(silent=True) or {}, ("org_name", "org_code", "sort_no", "status"))
    updates = [key for key in data if key in ("org_name", "sort_no", "status")]
    with transaction() as conn:
        with conn.cursor() as cur:
            if updates:
                cur.execute(
                    "UPDATE school_org SET " + ", ".join(f"{key}=%s" for key in updates) + " WHERE id=%s AND customer_id=%s",
                    [data[key] for key in updates] + [org_id, cid],
                )
            if "org_name" in data:
                cur.execute("UPDATE sys_dept SET dept_name=%s WHERE id=%s", (str(data["org_name"])[:64], row["dept_id"]))
    return ok({"id": org_id})


@bp.delete("/orgs/<int:org_id>")
@require_login
@require_perm("school:org:delete")
def delete_org(org_id):
    cid = current_customer_id()
    row = fetchone("SELECT * FROM school_org WHERE customer_id=%s AND id=%s", (cid, org_id))
    if not row:
        return fail("组织不存在", 404)
    if fetchone("SELECT id FROM school_org WHERE parent_id=%s AND status=1 LIMIT 1", (org_id,)):
        return fail("存在子组织，不能删除")
    if fetchone("SELECT id FROM school_org_member WHERE org_id=%s LIMIT 1", (org_id,)):
        return fail("组织下仍有成员，不能删除")
    with transaction() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM school_org WHERE id=%s AND customer_id=%s", (org_id, cid))
            if row["dept_id"]:
                cur.execute("DELETE FROM sys_dept WHERE id=%s", (row["dept_id"],))
    return ok({"id": org_id})


@bp.get("/orgs/<int:org_id>/members")
@require_login
@require_perm("school:org:list")
def list_members(org_id):
    cid = current_customer_id()
    rows = fetchall(
        "SELECT m.id, m.org_id, m.user_id, m.member_type, m.status, u.username "
        "FROM school_org_member m LEFT JOIN users u ON u.id=m.user_id "
        "WHERE m.customer_id=%s AND m.org_id=%s ORDER BY m.id",
        (cid, org_id),
    )
    return ok({"items": [serialize_row(row) for row in rows]})


@bp.post("/orgs/<int:org_id>/members")
@require_login
@require_perm("school:org:member")
def assign_members(org_id):
    cid = current_customer_id()
    if not fetchone("SELECT id FROM school_org WHERE customer_id=%s AND id=%s", (cid, org_id)):
        return fail("组织不存在", 404)
    payload = request.get_json(silent=True) or {}
    user_ids = payload.get("userIds") or payload.get("user_ids") or []
    member_type = str(payload.get("memberType") or payload.get("member_type") or "STUDENT").upper()
    if member_type not in MEMBER_TYPES:
        return fail("成员类型不合法")
    try:
        user_ids = [int(value) for value in user_ids]
    except (TypeError, ValueError):
        return fail("成员列表不合法")
    if user_ids:
        marks = ",".join(["%s"] * len(user_ids))
        valid = fetchall(
            f"SELECT id FROM users WHERE customer_id=%s AND id IN ({marks})",
            [cid] + user_ids,
        )
        valid_ids = {row["id"] for row in valid}
        if len(valid_ids) != len(set(user_ids)):
            return fail("部分用户不属于本学校")
    with transaction() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "DELETE FROM school_org_member WHERE customer_id=%s AND org_id=%s AND member_type=%s",
                (cid, org_id, member_type),
            )
            for user_id in set(user_ids):
                cur.execute(
                    "INSERT IGNORE INTO school_org_member (customer_id, org_id, user_id, member_type, status) "
                    "VALUES (%s,%s,%s,%s,1)",
                    (cid, org_id, user_id, member_type),
                )
    return ok({"orgId": org_id, "count": len(set(user_ids))})


@bp.get("/orgs/user-options")
@require_login
@require_perm("school:org:list")
def user_options():
    cid = current_customer_id()
    keyword = (request.args.get("keyword") or "").strip()
    rows = fetchall(
        "SELECT id, username FROM users WHERE customer_id=%s AND status=1 "
        + ("AND username LIKE %s " if keyword else "") + "ORDER BY id LIMIT 200",
        [cid] + ([f"%{keyword}%"] if keyword else []),
    )
    return ok({"items": [{"value": row["id"], "label": row["username"]} for row in rows]})


@bp.get("/parents")
@require_login
@require_perm("school:org:list")
def list_parents():
    cid = current_customer_id()
    rows = fetchall(
        "SELECT p.id, p.parent_user_id, p.student_user_id, p.relation, p.status, "
        "pu.username AS parent_name, su.username AS student_name "
        "FROM school_parent_student p "
        "LEFT JOIN users pu ON pu.id=p.parent_user_id LEFT JOIN users su ON su.id=p.student_user_id "
        "WHERE p.customer_id=%s ORDER BY p.id",
        (cid,),
    )
    return ok({"items": [serialize_row(row) for row in rows]})


@bp.post("/parents")
@require_login
@require_perm("school:org:member")
def create_parent():
    cid = current_customer_id()
    data = fields(request.get_json(silent=True) or {}, ("parent_user_id", "student_user_id", "relation", "status"))
    parent_id = int(data.get("parent_user_id") or 0)
    student_id = int(data.get("student_user_id") or 0)
    if not parent_id or not student_id or parent_id == student_id:
        return fail("请选择不同的家长与学生账号")
    marks = ",".join(["%s"] * 2)
    valid = fetchall(f"SELECT id FROM users WHERE customer_id=%s AND id IN ({marks})", (cid, parent_id, student_id))
    if len(valid) != 2:
        return fail("家长或学生不属于本学校")
    with transaction() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT IGNORE INTO school_parent_student "
                "(customer_id, parent_user_id, student_user_id, relation, status) VALUES (%s,%s,%s,%s,%s)",
                (cid, parent_id, student_id, str(data.get("relation") or "parent")[:32], int(data.get("status", 1))),
            )
            link_id = cur.lastrowid
    return ok({"id": link_id})


@bp.delete("/parents/<int:link_id>")
@require_login
@require_perm("school:org:member")
def delete_parent(link_id):
    cid = current_customer_id()
    with transaction() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM school_parent_student WHERE customer_id=%s AND id=%s", (cid, link_id))
    return ok({"id": link_id})


@bp.get("/terms")
@require_login
def list_terms():
    rows = fetchall("SELECT * FROM school_term WHERE customer_id=%s ORDER BY start_date DESC, id DESC", (current_customer_id(),))
    return ok({"items": [serialize_row(row) for row in rows]})


@bp.post("/terms")
@require_login
@require_perm("school:term:manage")
def create_term():
    cid = current_customer_id()
    data = fields(request.get_json(silent=True) or {}, ("term_name", "start_date", "end_date", "status"))
    term_name = str(data.get("term_name") or "").strip()
    if not term_name or not data.get("start_date") or not data.get("end_date"):
        return fail("学期名称与起止日期必填")
    if str(data["end_date"]) < str(data["start_date"]):
        return fail("结束日期不能早于开始日期")
    try:
        from ..responses import ok as _ok
        from ..common import transaction as _tx
        with _tx() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO school_term (customer_id, term_name, start_date, end_date, status) VALUES (%s,%s,%s,%s,%s)",
                    (cid, term_name, data["start_date"], data["end_date"], int(data.get("status", 1))),
                )
                term_id = cur.lastrowid
        return _ok({"id": term_id})
    except Exception as exc:  # noqa: BLE001 - 唯一键冲突给出明确提示
        return fail(f"学期保存失败：{exc}")


@bp.put("/terms/<int:term_id>")
@require_login
@require_perm("school:term:manage")
def update_term(term_id):
    cid = current_customer_id()
    data = fields(request.get_json(silent=True) or {}, ("term_name", "start_date", "end_date", "status"))
    updates = [key for key in data if key in ("term_name", "start_date", "end_date", "status")]
    if not updates:
        return ok({"id": term_id})
    with transaction() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE school_term SET " + ", ".join(f"{key}=%s" for key in updates)
                + " WHERE customer_id=%s AND id=%s",
                [data[key] for key in updates] + [cid, term_id],
            )
    return ok({"id": term_id})
