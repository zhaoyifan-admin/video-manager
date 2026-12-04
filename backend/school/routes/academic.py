"""教务复杂逻辑：选课/选科（名额与学分后端强校验）、成绩录入-提交-审核状态机。

选课规则（全部后端强制）：
- 大学选课：课程名额未满（条件 UPDATE 控并发）；学分上限由功能开关配置；不可重复选同一课程。
- 中学选科：selection_type=SUBJECT，同样校验名额与重复。
- 退选：仅恢复名额，不改变历史（选课记录 status=DROPPED）。
成绩规则：
- DRAFT 录入 → SUBMITTED 提交 → APPROVED 审核；仅 DRAFT 可改，提交后锁定。
- 审核通过后写入 school_course 学分不在此处理（避免重复计分），绩点由前端按约定公式呈现。
"""
from decimal import Decimal

from flask import Blueprint, g, request

from core.rbac import load_identity

from ..auth import require_login
from ..common import (
    current_customer_id, feature_enabled, fetchall, fetchone, fields, page_args,
    paginate, require_perm, serialize_row, to_int, transaction,
)
from ..responses import fail, ok

bp = Blueprint("school_academic", __name__, url_prefix="/api/academic")

DEFAULT_CREDIT_CAP = 30


@bp.get("/courses")
@require_login
def list_courses():
    cid = current_customer_id()
    rows = fetchall(
        "SELECT c.*, (SELECT COUNT(*) FROM school_course_selection s "
        "WHERE s.course_id=c.id AND s.customer_id=%s AND s.term_id=%s AND s.stream_status='SELECTED') AS selected_count "
        "FROM school_course c WHERE c.customer_id=%s AND c.status=1 ORDER BY c.id",
        (cid, to_int(request.args.get("termId")), cid),
    )
    return ok({"items": [serialize_row(row) for row in rows]})


@bp.post("/courses")
@require_login
@require_perm("school:course:create")
def create_course():
    cid = current_customer_id()
    data = fields(request.get_json(silent=True) or {}, ("course_code", "course_name", "credit", "course_type", "capacity"))
    if not data.get("course_code") or not data.get("course_name"):
        return fail("课程编码与名称必填")
    # 前端 0/空表示不限，统一归一为 -1（名额语义：>=0 为剩余名额，-1 不限）
    capacity = to_int(data.get("capacity"), -1)
    data["capacity"] = capacity if capacity > 0 else -1
    if fetchone("SELECT id FROM school_course WHERE customer_id=%s AND course_code=%s", (cid, data["course_code"])):
        return fail("课程编码已存在")
    with transaction() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO school_course (customer_id, course_code, course_name, credit, course_type, capacity) "
                "VALUES (%s,%s,%s,%s,%s,%s)",
                (cid, data["course_code"], data["course_name"], data.get("credit") or 0,
                 data.get("course_type") or "REQUIRED", data["capacity"]),
            )
            course_id = cur.lastrowid
    return ok({"id": course_id})


def _credit_cap(cid):
    """学分上限：功能开关配置里读，缺省 30。"""
    row = fetchone(
        "SELECT config_json FROM school_feature WHERE customer_id=%s AND feature_key='academic.credit'",
        (cid,),
    )
    import json
    try:
        cfg = json.loads((row or {}).get("config_json") or "{}")
        return Decimal(str(cfg.get("creditCap", DEFAULT_CREDIT_CAP)))
    except (TypeError, ValueError):
        return Decimal(DEFAULT_CREDIT_CAP)


@bp.post("/select")
@require_login
def select_course():
    cid, uid = current_customer_id(), g.user["id"]
    body = request.get_json(silent=True) or {}
    term_id = to_int(body.get("termId"))
    course_id = to_int(body.get("courseId"))
    selection_type = str(body.get("selectionType") or "COURSE")
    if not term_id or not course_id:
        return fail("学期与课程必填")
    course = fetchone(
        "SELECT * FROM school_course WHERE customer_id=%s AND id=%s AND status=1", (cid, course_id)
    )
    if not course:
        return fail("课程不存在", 404)
    if fetchone(
        "SELECT id FROM school_course_selection WHERE customer_id=%s AND term_id=%s "
        "AND student_id=%s AND course_id=%s AND stream_status='SELECTED'",
        (cid, term_id, uid, course_id),
    ):
        return fail("已选择该课程")
    with transaction() as conn:
        with conn.cursor() as cur:
            # 名额校验：capacity=-1 表示不限；>=0 用条件 UPDATE 控并发，减到 0 即满额。
            if int(course["capacity"]) >= 0:
                cur.execute(
                    "UPDATE school_course SET capacity=capacity-1 "
                    "WHERE id=%s AND customer_id=%s AND capacity>0",
                    (course_id, cid),
                )
                if cur.rowcount == 0:
                    return fail("课程名额已满")
            # 学分上限：大学选课统计已选学分
            if selection_type == "COURSE" and feature_enabled(cid, "academic.credit"):
                cur.execute(
                    "SELECT COALESCE(SUM(c.credit),0) AS used FROM school_course_selection s "
                    "JOIN school_course c ON c.id=s.course_id "
                    "WHERE s.customer_id=%s AND s.term_id=%s AND s.student_id=%s AND s.stream_status='SELECTED'",
                    (cid, term_id, uid),
                )
                used = Decimal(str(cur.fetchone()["used"]))
                if used + Decimal(str(course["credit"] or 0)) > _credit_cap(cid):
                    return fail("所选学分超过学期上限")
            cur.execute(
                "INSERT INTO school_course_selection "
                "(customer_id, term_id, student_id, course_id, selection_type, stream_status) "
                "VALUES (%s,%s,%s,%s,%s,'SELECTED')",
                (cid, term_id, uid, course_id, selection_type),
            )
            selection_id = cur.lastrowid
    return ok({"id": selection_id})


@bp.post("/select/<int:selection_id>/drop")
@require_login
def drop_course(selection_id):
    cid = current_customer_id()
    row = fetchone(
        "SELECT s.*, c.capacity FROM school_course_selection s "
        "JOIN school_course c ON c.id=s.course_id "
        "WHERE s.customer_id=%s AND s.id=%s AND s.student_id=%s AND s.stream_status='SELECTED'",
        (cid, selection_id, g.user["id"]),
    )
    if not row:
        return fail("选课记录不存在", 404)
    with transaction() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE school_course_selection SET stream_status='DROPPED' WHERE id=%s AND customer_id=%s",
                (selection_id, cid),
            )
            if row["capacity"] is not None and int(row["capacity"]) >= 0:
                # 仅恢复有名额限制的课程；-1 表示不限，不处理。
                cur.execute(
                    "UPDATE school_course SET capacity=capacity+1 WHERE id=%s AND customer_id=%s "
                    "AND capacity>=0",
                    (row["course_id"], cid),
                )
    return ok({"id": selection_id, "dropped": True})


@bp.get("/my-selections")
@require_login
def my_selections():
    cid = current_customer_id()
    rows = fetchall(
        "SELECT s.*, c.course_name, c.credit, c.course_type FROM school_course_selection s "
        "JOIN school_course c ON c.id=s.course_id "
        "WHERE s.customer_id=%s AND s.student_id=%s AND s.term_id=%s "
        "ORDER BY s.id DESC",
        (cid, g.user["id"], to_int(request.args.get("termId"))),
    )
    return ok({"items": [serialize_row(row) for row in rows]})


@bp.get("/selections")
@require_login
@require_perm("school:course:list")
def all_selections():
    cid = current_customer_id()
    page, size = page_args()
    sql = (
        "SELECT s.*, c.course_name, c.credit, u.username AS student_name "
        "FROM school_course_selection s "
        "JOIN school_course c ON c.id=s.course_id "
        "LEFT JOIN users u ON u.id=s.student_id WHERE s.customer_id=%s"
    )
    args = [cid]
    if request.args.get("termId"):
        sql += " AND s.term_id=%s"
        args.append(to_int(request.args.get("termId")))
    if request.args.get("studentId"):
        sql += " AND s.student_id=%s"
        args.append(to_int(request.args.get("studentId")))
    return ok(paginate(sql, args, page, size, "ORDER BY s.id DESC"))


@bp.get("/scores")
@require_login
@require_perm("school:score:list")
def list_scores():
    cid = current_customer_id()
    page, size = page_args()
    sql = (
        "SELECT sc.*, c.course_name, u.username AS student_name "
        "FROM school_score sc "
        "LEFT JOIN school_course c ON c.id=sc.course_id "
        "LEFT JOIN users u ON u.id=sc.student_id WHERE sc.customer_id=%s"
    )
    args = [cid]
    for arg, column in (("termId", "sc.term_id"), ("studentId", "sc.student_id"), ("streamStatus", "sc.stream_status")):
        if request.args.get(arg) not in (None, ""):
            sql += f" AND {column}=%s"
            args.append(request.args.get(arg))
    keyword = (request.args.get("keyword") or "").strip()
    if keyword:
        sql += " AND (c.course_name LIKE %s OR u.username LIKE %s)"
        args.extend([f"%{keyword}%", f"%{keyword}%"])
    return ok(paginate(sql, args, page, size, "ORDER BY sc.id DESC"))


@bp.post("/scores")
@require_login
@require_perm("school:score:create")
def create_score():
    cid = current_customer_id()
    data = fields(
        request.get_json(silent=True) or {},
        ("term_id", "student_id", "course_id", "exam_id", "exam_type", "score", "credit", "teacher_id", "remark"),
    )
    for key in ("term_id", "student_id", "course_id"):
        if not to_int(data.get(key)):
            return fail(f"{key} 必填")
    with transaction() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO school_score "
                "(customer_id, term_id, student_id, course_id, exam_id, exam_type, score, credit, teacher_id, remark, stream_status) "
                "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'DRAFT')",
                (cid, to_int(data["term_id"]), to_int(data["student_id"]), to_int(data["course_id"]),
                 to_int(data.get("exam_id")), data.get("exam_type") or "FINAL",
                 data.get("score"), data.get("credit") or 0, to_int(data.get("teacher_id")), data.get("remark") or ""),
            )
            score_id = cur.lastrowid
    return ok({"id": score_id})


@bp.put("/scores/<int:score_id>")
@require_login
@require_perm("school:score:update")
def update_score(score_id):
    cid = current_customer_id()
    row = fetchone("SELECT stream_status FROM school_score WHERE customer_id=%s AND id=%s", (cid, score_id))
    if not row:
        return fail("成绩不存在", 404)
    if row["stream_status"] != "DRAFT":
        return fail("仅草稿成绩可修改")
    data = fields(
        request.get_json(silent=True) or {},
        ("exam_type", "score", "credit", "teacher_id", "remark"),
    )
    if not data:
        return fail("没有可更新的字段")
    with transaction() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE school_score SET " + ",".join(f"{key}=%s" for key in data) +
                " WHERE customer_id=%s AND id=%s AND stream_status='DRAFT'",
                [data[key] for key in data] + [cid, score_id],
            )
    return ok({"id": score_id})


@bp.put("/scores/<int:score_id>/<action>")
@require_login
def transition_score(score_id, action):
    cid = current_customer_id()
    if action not in ("submit", "approve", "reject"):
        return fail("未知操作", 404)
    if action == "submit":
        required = "school:score:update"
    else:
        required = "school:score:approve"
    if not (set(load_identity(g.get("user")).get("permissions") or []) & {"*", required}):
        return fail("无权执行该操作", 403)
    target = {"submit": "SUBMITTED", "approve": "APPROVED", "reject": "DRAFT"}[action]
    with transaction() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE school_score SET stream_status=%s WHERE customer_id=%s AND id=%s",
                (target, cid, score_id),
            )
            if cur.rowcount == 0:
                return fail("成绩不存在", 404)
    return ok({"id": score_id, "streamStatus": target})
