"""课程表：节次/课程字典、排课冲突强校验（409+明细）、调换留痕与三视角查看。"""
from flask import Blueprint, g, request

from ..auth import require_login
from ..common import (
    current_customer_id, fetchall, fetchone, fields, json_dump, page_args,
    paginate, require_perm, serialize_row, student_ids_of_parent, transaction,
    user_org_ids,
)
from ..responses import conflict, fail, ok

bp = Blueprint("school_schedule", __name__, url_prefix="/api/schedules")

SCHEDULE_FIELDS = (
    "term_id", "course_id", "teacher_id", "class_org_id", "room", "weekday",
    "period_id", "week_mask", "start_week", "end_week", "status",
)


def _weeks(mask, start, end):
    """把 ALL / ODD / EVEN / 1-16,18 解析为周次集合。"""
    try:
        start, end = int(start), int(end)
    except (TypeError, ValueError):
        return set()
    if start > end:
        return set()
    text = str(mask or "ALL").upper().strip()
    if text in ("ALL", ""):
        return set(range(start, end + 1))
    if text == "ODD":
        return {week for week in range(start, end + 1) if week % 2}
    if text == "EVEN":
        return {week for week in range(start, end + 1) if not week % 2}
    result = set()
    for part in text.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            try:
                a, b = part.split("-", 1)
                result.update(range(max(start, int(a)), min(end, int(b)) + 1))
            except ValueError:
                continue
        else:
            try:
                week = int(part)
                if start <= week <= end:
                    result.add(week)
            except ValueError:
                continue
    return result


def _candidates(cur, cid, term_id, weekday, period_id, exclude_id=0):
    cur.execute(
        "SELECT * FROM school_schedule WHERE customer_id=%s AND term_id=%s AND weekday=%s "
        "AND period_id=%s AND status=1 AND id<>%s",
        (cid, term_id, weekday, period_id, exclude_id),
    )
    return cur.fetchall()


def _conflicts(candidates, row):
    """同 term+weekday+period 且周次交集时检查班级/教师/教室。"""
    weeks = _weeks(row.get("week_mask"), row.get("start_week"), row.get("end_week"))
    found = []
    for item in candidates:
        other = dict(item)
        if not weeks.intersection(_weeks(other.get("week_mask"), other.get("start_week"), other.get("end_week"))):
            continue
        if row.get("class_org_id") and other["class_org_id"] == row["class_org_id"]:
            found.append({"type": "CLASS", "message": "该班级本节次已有课程", "scheduleId": other["id"]})
        if row.get("teacher_id") and other["teacher_id"] == row["teacher_id"]:
            found.append({"type": "TEACHER", "message": "该教师本节次已有课程", "scheduleId": other["id"]})
        room = str(row.get("room") or "").strip()
        if room and other["room"] == room:
            found.append({"type": "ROOM", "message": "该教室本节次已被占用", "scheduleId": other["id"]})
    return found


def _log_change(conn, schedule_id, change_type, before, after, reason=""):
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO school_schedule_change "
            "(schedule_id, change_type, before_json, after_json, reason, operator_id) VALUES (%s,%s,%s,%s,%s,%s)",
            (schedule_id, change_type, json_dump(before), json_dump(after), reason or "", g.user["id"]),
        )


def _serialize_schedule(row):
    names = {
        "courseName": row.get("course_name"), "teacherName": row.get("teacher_name"),
        "className": row.get("class_name"), "periodName": row.get("period_name"),
    }
    result = serialize_row(row, bool_fields=("status",))
    result.update(names)
    return result


def _schedule_select():
    return (
        "SELECT s.*, c.course_name, u.username AS teacher_name, o.org_name AS class_name, p.period_name "
        "FROM school_schedule s LEFT JOIN school_course c ON c.id=s.course_id "
        "LEFT JOIN users u ON u.id=s.teacher_id LEFT JOIN school_org o ON o.id=s.class_org_id "
        "LEFT JOIN school_period p ON p.id=s.period_id "
    )


@bp.get("")
@require_login
@require_perm("school:schedule:list")
def list_schedules():
    cid = current_customer_id()
    page, size = page_args()
    sql = _schedule_select() + "WHERE s.customer_id=%s"
    args = [cid]
    for key, column in (("termId", "s.term_id"), ("classOrgId", "s.class_org_id"), ("teacherId", "s.teacher_id")):
        value = request.args.get(key)
        if value:
            sql += f" AND {column}=%s"
            args.append(value)
    return ok(paginate(sql, args, page, size, "ORDER BY s.weekday, s.period_id, s.id"))


@bp.post("")
@require_login
@require_perm("school:schedule:create")
def create_schedule():
    cid = current_customer_id()
    data = fields(request.get_json(silent=True) or {}, SCHEDULE_FIELDS)
    for key in ("term_id", "course_id", "teacher_id", "period_id", "weekday"):
        if not data.get(key):
            return fail(f"缺少必填字段：{key}")
    weekday = int(data["weekday"])
    if not 1 <= weekday <= 7:
        return fail("weekday 必须在 1~7 之间")
    data["weekday"] = weekday
    data.setdefault("start_week", 1)
    data.setdefault("end_week", 20)
    data.setdefault("week_mask", "ALL")
    with transaction() as conn:
        with conn.cursor() as cur:
            found = _conflicts(_candidates(cur, cid, data["term_id"], weekday, data["period_id"]), data)
            if found:
                return conflict("排课冲突，请调整后重试", found)
            columns = [key for key in SCHEDULE_FIELDS if key in data]
            cur.execute(
                "INSERT INTO school_schedule (customer_id, " + ", ".join(columns) + ") VALUES ("
                + ",".join(["%s"] * (len(columns) + 1)) + ")",
                [cid] + [data[key] for key in columns],
            )
            schedule_id = cur.lastrowid
            _log_change(conn, schedule_id, "ADD", None, data)
    return ok({"id": schedule_id})


@bp.put("/<int:schedule_id>")
@require_login
@require_perm("school:schedule:update")
def update_schedule(schedule_id):
    cid = current_customer_id()
    row = fetchone("SELECT * FROM school_schedule WHERE customer_id=%s AND id=%s", (cid, schedule_id))
    if not row:
        return fail("排课不存在", 404)
    data = fields(request.get_json(silent=True) or {}, SCHEDULE_FIELDS)
    merged = {**row, **data}
    with transaction() as conn:
        with conn.cursor() as cur:
            found = _conflicts(
                _candidates(cur, cid, merged["term_id"], merged["weekday"], merged["period_id"], schedule_id),
                merged,
            )
            if found:
                return conflict("排课冲突，请调整后重试", found)
            updates = [key for key in SCHEDULE_FIELDS if key in data]
            if updates:
                cur.execute(
                    "UPDATE school_schedule SET " + ", ".join(f"{key}=%s" for key in updates)
                    + " WHERE id=%s AND customer_id=%s",
                    [data[key] for key in updates] + [schedule_id, cid],
                )
            _log_change(conn, schedule_id, "UPDATE", dict(row), data, str(request.args.get("reason") or ""))
    return ok({"id": schedule_id})


@bp.delete("/<int:schedule_id>")
@require_login
@require_perm("school:schedule:delete")
def delete_schedule(schedule_id):
    cid = current_customer_id()
    row = fetchone("SELECT * FROM school_schedule WHERE customer_id=%s AND id=%s", (cid, schedule_id))
    if not row:
        return fail("排课不存在", 404)
    with transaction() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM school_schedule WHERE id=%s AND customer_id=%s", (schedule_id, cid))
            cur.execute("DELETE FROM school_schedule_person WHERE schedule_id=%s", (schedule_id,))
            _log_change(conn, schedule_id, "DELETE", dict(row), None, str(request.args.get("reason") or ""))
    return ok({"id": schedule_id})


@bp.post("/swap")
@require_login
@require_perm("school:schedule:swap")
def swap_schedules():
    cid = current_customer_id()
    payload = request.get_json(silent=True) or {}
    first_id = int(payload.get("firstId") or payload.get("first_id") or 0)
    second_id = int(payload.get("secondId") or payload.get("second_id") or 0)
    reason = str(payload.get("reason") or "")
    if not first_id or not second_id or first_id == second_id:
        return fail("请选择两节不同的课程")
    rows = fetchall("SELECT * FROM school_schedule WHERE customer_id=%s AND id IN (%s,%s)", (cid, first_id, second_id))
    if len(rows) != 2:
        return fail("课程不存在", 404)
    before = {row["id"]: dict(row) for row in rows}
    a, b = before[first_id], before[second_id]
    swapped = {
        "term_id": a["term_id"], "course_id": a["course_id"], "teacher_id": a["teacher_id"],
        "class_org_id": a["class_org_id"], "room": a["room"],
        "weekday": b["weekday"], "period_id": b["period_id"],
        "week_mask": a["week_mask"], "start_week": a["start_week"], "end_week": a["end_week"],
    }
    swapped_b = {**swapped, "weekday": a["weekday"], "period_id": a["period_id"],
                 "course_id": b["course_id"], "teacher_id": b["teacher_id"],
                 "class_org_id": b["class_org_id"], "room": b["room"],
                 "week_mask": b["week_mask"], "start_week": b["start_week"], "end_week": b["end_week"]}
    with transaction() as conn:
        with conn.cursor() as cur:
            found = _conflicts(_candidates(cur, cid, a["term_id"], b["weekday"], b["period_id"], first_id), swapped)
            found += _conflicts(_candidates(cur, cid, b["term_id"], a["weekday"], a["period_id"], second_id), swapped_b)
            if found:
                return conflict("调换后存在冲突", found)
            cur.execute(
                "UPDATE school_schedule SET weekday=%s, period_id=%s WHERE id=%s",
                (b["weekday"], b["period_id"], first_id),
            )
            cur.execute(
                "UPDATE school_schedule SET weekday=%s, period_id=%s WHERE id=%s",
                (a["weekday"], a["period_id"], second_id),
            )
            _log_change(conn, first_id, "SWAP", before[first_id], swapped, reason)
            _log_change(conn, second_id, "SWAP", before[second_id], swapped_b, reason)
    return ok({"ok": True})


@bp.get("/periods")
@require_login
def list_periods():
    cid = current_customer_id()
    term_id = request.args.get("termId") or request.args.get("term_id")
    sql = "SELECT * FROM school_period WHERE customer_id=%s"
    args = [cid]
    if term_id:
        sql += " AND term_id=%s"
        args.append(term_id)
    rows = fetchall(sql + " ORDER BY sort_no, start_time, id", args)
    return ok({"items": [serialize_row(row) for row in rows]})


@bp.post("/periods")
@require_login
@require_perm("school:schedule:manage")
def create_period():
    cid = current_customer_id()
    data = fields(request.get_json(silent=True) or {}, ("term_id", "period_name", "start_time", "end_time", "sort_no"))
    if not all(data.get(key) for key in ("term_id", "period_name", "start_time", "end_time")):
        return fail("节次信息不完整")
    try:
        from ..common import transaction as _tx
        with _tx() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO school_period (customer_id, term_id, period_name, start_time, end_time, sort_no) "
                    "VALUES (%s,%s,%s,%s,%s,%s)",
                    (cid, data["term_id"], data["period_name"], data["start_time"], data["end_time"], int(data.get("sort_no") or 0)),
                )
                return ok({"id": cur.lastrowid})
    except Exception as exc:  # noqa: BLE001
        return fail(f"节次已存在或保存失败：{exc}")


@bp.get("/courses")
@require_login
def list_courses():
    rows = fetchall("SELECT * FROM school_course WHERE customer_id=%s ORDER BY id", (current_customer_id(),))
    return ok({"items": [serialize_row(row) for row in rows]})


@bp.post("/courses")
@require_login
@require_perm("school:schedule:manage")
def create_course():
    cid = current_customer_id()
    data = fields(request.get_json(silent=True) or {}, ("course_code", "course_name", "credit"))
    if not data.get("course_code") or not data.get("course_name"):
        return fail("课程编码与名称必填")
    with transaction() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO school_course (customer_id, course_code, course_name, credit) VALUES (%s,%s,%s,%s)",
                (cid, data["course_code"], data["course_name"], data.get("credit") or 0),
            )
            return ok({"id": cur.lastrowid})


def _active_term(cid):
    term_id = request.args.get("termId") or request.args.get("term_id")
    if term_id:
        return term_id
    row = fetchone("SELECT id FROM school_term WHERE customer_id=%s AND status=1 ORDER BY start_date DESC LIMIT 1", (cid,))
    return row["id"] if row else 0


def _time_text(value):
    text = str(value or "")
    parts = text.split(":")
    if len(parts) >= 2:
        return f"{int(parts[0]):02d}:{parts[1].zfill(2)}"
    return text


def _week_view(cid, term_id, where, args, days=7):
    periods = fetchall("SELECT * FROM school_period WHERE customer_id=%s AND term_id=%s ORDER BY sort_no, start_time", (cid, term_id))
    rows = fetchall(
        _schedule_select() + "WHERE s.customer_id=%s AND s.term_id=%s AND s.status=1 AND " + where + " ORDER BY s.weekday, s.period_id",
        [cid, term_id] + args,
    )
    by_slot = {}
    for row in rows:
        by_slot.setdefault((row["weekday"], row["period_id"]), []).append(_serialize_schedule(dict(row)))
    result = []
    for weekday in range(1, days + 1):
        result.append({
            "weekday": weekday,
            "periods": [{
                "periodId": period["id"], "periodName": period["period_name"],
                "startTime": _time_text(period["start_time"]),
                "endTime": _time_text(period["end_time"]),
                "items": by_slot.get((weekday, period["id"]), []),
            } for period in periods],
        })
    return result


@bp.get("/view/class")
@require_login
def view_class():
    cid = current_customer_id()
    term_id = _active_term(cid)
    org_id = request.args.get("classOrgId") or request.args.get("class_org_id")
    if not org_id:
        my_orgs = user_org_ids(cid, g.user["id"])
        row = fetchone(
            "SELECT id FROM school_org WHERE customer_id=%s AND org_type='class' AND status=1 "
            + ("AND id IN (" + ",".join(["%s"] * len(my_orgs)) + ") " if my_orgs else "")
            + "ORDER BY id LIMIT 1",
            [cid] + my_orgs,
        )
        org_id = row["id"] if row else 0
    return ok(_week_view(cid, term_id, "s.class_org_id=%s", [org_id or 0]))


@bp.get("/view/teacher")
@require_login
def view_teacher():
    cid = current_customer_id()
    teacher_id = request.args.get("teacherId") or request.args.get("teacher_id") or g.user["id"]
    return ok(_week_view(cid, _active_term(cid), "s.teacher_id=%s", [teacher_id]))


@bp.get("/view/student")
@require_login
def view_student():
    cid = current_customer_id()
    term_id = _active_term(cid)
    my_orgs = user_org_ids(cid, g.user["id"])
    class_ids = []
    if my_orgs:
        rows = fetchall(
            "SELECT id FROM school_org WHERE customer_id=%s AND org_type='class' AND id IN ("
            + ",".join(["%s"] * len(my_orgs)) + ")",
            [cid] + my_orgs,
        )
        class_ids = [row["id"] for row in rows]
    parts = ["s.class_org_id IN (" + ",".join(["%s"] * len(class_ids)) + ")"] if class_ids else ["FALSE"]
    args = list(class_ids)
    if fetchone("SELECT id FROM school_feature WHERE customer_id=%s AND feature_key='schedule.by_person' AND enabled_flag=1", (cid,)):
        parts.append("s.id IN (SELECT sp.schedule_id FROM school_schedule_person sp WHERE sp.user_id=%s)")
        args.append(g.user["id"])
    return ok(_week_view(cid, term_id, "(" + " OR ".join(parts) + ")", args))


@bp.get("/view/parent")
@require_login
def view_parent():
    cid = current_customer_id()
    student_ids = student_ids_of_parent(cid, g.user["id"])
    if not student_ids:
        return ok(_week_view(cid, _active_term(cid), "FALSE", []))
    marks = ",".join(["%s"] * len(student_ids))
    where = (
        "s.id IN (SELECT sp.schedule_id FROM school_schedule_person sp WHERE sp.user_id IN (" + marks + ")) "
        "OR s.class_org_id IN (SELECT m.org_id FROM school_org_member m "
        "WHERE m.customer_id=%s AND m.member_type='STUDENT' AND m.status=1 AND m.user_id IN (" + marks + "))"
    )
    return ok(_week_view(cid, _active_term(cid), "(" + where + ")", student_ids + [cid] + student_ids))
