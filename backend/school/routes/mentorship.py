"""导师分配：按导师批量指派学生，解除关系只改状态不删历史。"""
from flask import Blueprint, g, request

from ..auth import require_login
from ..common import (
    current_customer_id, fetchall, fetchone, page_args, paginate,
    require_perm, serialize_row, to_int, transaction,
)
from ..responses import fail, ok

bp = Blueprint("school_mentorship", __name__, url_prefix="/api/mentorship")

VALID_TYPES = {"ACADEMIC", "THESIS", "HEAD_TEACHER", "COUNSELOR"}


@bp.get("/groups")
@require_login
def list_groups():
    cid = current_customer_id()
    page, size = page_args()
    sql = (
        "SELECT g.*, m.username AS mentor_name, u.username AS student_name "
        "FROM school_mentor_group g "
        "LEFT JOIN users m ON m.id=g.mentor_id "
        "LEFT JOIN users u ON u.id=g.student_id WHERE g.customer_id=%s"
    )
    args = [cid]
    for arg, column in (("mentorId", "g.mentor_id"), ("studentId", "g.student_id"),
                        ("mentorType", "g.mentor_type"), ("termId", "g.term_id")):
        if request.args.get(arg) not in (None, ""):
            sql += f" AND {column}=%s"
            args.append(request.args.get(arg))
    return ok(paginate(sql, args, page, size, "ORDER BY g.id DESC"))


@bp.post("/groups")
@require_login
@require_perm("school:mentor:assign")
def assign_groups():
    cid = current_customer_id()
    body = request.get_json(silent=True) or {}
    mentor_id = to_int(body.get("mentorId"))
    student_ids = body.get("studentIds") or []
    mentor_type = str(body.get("mentorType") or "ACADEMIC").upper()
    term_id = to_int(body.get("termId"))
    if not mentor_id or not isinstance(student_ids, list) or not student_ids:
        return fail("导师与学生列表必填")
    if mentor_type not in VALID_TYPES:
        return fail("导师类型不合法")
    if not fetchone("SELECT id FROM users WHERE id=%s AND customer_id=%s", (mentor_id, cid)):
        return fail("导师不存在于本学校", 404)
    created = 0
    with transaction() as conn:
        with conn.cursor() as cur:
            for raw in student_ids:
                student_id = to_int(raw)
                if not student_id or student_id == mentor_id:
                    continue
                if not fetchone("SELECT id FROM users WHERE id=%s AND customer_id=%s", (student_id, cid)):
                    continue
                cur.execute(
                    "INSERT IGNORE INTO school_mentor_group "
                    "(customer_id, term_id, mentor_id, student_id, mentor_type, status) "
                    "VALUES (%s,%s,%s,%s,%s,1)",
                    (cid, term_id, mentor_id, student_id, mentor_type),
                )
                created += cur.rowcount
    return ok({"created": created})


@bp.post("/groups/<int:group_id>/toggle")
@require_login
@require_perm("school:mentor:delete")
def toggle_group(group_id):
    cid = current_customer_id()
    row = fetchone("SELECT status FROM school_mentor_group WHERE customer_id=%s AND id=%s", (cid, group_id))
    if not row:
        return fail("关系不存在", 404)
    target = 0 if row["status"] else 1
    with transaction() as conn:
        with conn.cursor() as cur:
            cur.execute("UPDATE school_mentor_group SET status=%s WHERE customer_id=%s AND id=%s", (target, cid, group_id))
    return ok({"id": group_id, "status": bool(target)})


@bp.get("/my-students")
@require_login
def my_students():
    """导师工作台：当前导师名下学生（含姓名与组织）。"""
    cid = current_customer_id()
    rows = fetchall(
        "SELECT g.id, g.student_id, g.mentor_type, u.username AS student_name, "
        "(SELECT COUNT(*) FROM school_mentor_record r "
        "WHERE r.customer_id=g.customer_id AND r.student_id=g.student_id AND r.mentor_id=g.mentor_id) AS record_count, "
        "(SELECT COUNT(*) FROM school_alert a "
        "WHERE a.customer_id=g.customer_id AND a.student_id=g.student_id AND a.stream_status='OPEN') AS open_alerts "
        "FROM school_mentor_group g LEFT JOIN users u ON u.id=g.student_id "
        "WHERE g.customer_id=%s AND g.mentor_id=%s AND g.status=1 ORDER BY g.id DESC",
        (cid, g.user["id"]),
    )
    return ok({"items": [serialize_row(row) for row in rows]})
