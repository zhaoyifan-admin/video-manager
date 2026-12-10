"""D02 教务域：课表网格、冲突检测、调课换课、成绩统计。

排课是本域最关键的业务，沿用设计蓝图的硬约束先行原则：
教师、班级、空间三类占用在同一时段互斥，冲突检测在写入前强制校验。
"""
from __future__ import annotations

from datetime import date, datetime

from flask import Blueprint, request

from ..auth import require_login
from ..core.governance import guard_write
from ..core.security import require_perm
from ..core.responses import fail, ok
from ..core.tenant import current_tenant, tenant_clause
from ..db import execute, query

bp = Blueprint("domain_academic", __name__)


@bp.get("/edu/schedule/grid")
@require_login
@require_perm("school:edu:schedule:list")
def schedule_grid():
    """课表网格：按班级 / 教师 / 空间三个视角取一周课表。

    返回结构：periods 为节次头，rows 为「行 = 星期，格 = 课次列表」。
    """
    where, params = tenant_clause("s")
    term_id = request.args.get("termId")
    class_id = request.args.get("classId")
    teacher_id = request.args.get("teacherId")
    space_id = request.args.get("spaceId")
    view = request.args.get("view") or "class"

    conditions = [where]
    args = list(params)
    if term_id:
        conditions.append("AND s.term_id = %s")
        args.append(int(term_id))
    if class_id:
        conditions.append("AND s.class_id = %s")
        args.append(int(class_id))
    if teacher_id:
        conditions.append("AND s.teacher_id = %s")
        args.append(int(teacher_id))
    if space_id:
        conditions.append("AND s.space_id = %s")
        args.append(int(space_id))

    rows = query(
        f"SELECT s.id, s.term_id, s.class_id, s.course_id, s.teacher_id, s.space_id, "
        f"s.period_seq, s.weekday, s.week_start, s.week_end, s.status, "
        f"c.course_name, c.course_code, cl.class_name, u.username AS teacher_name, "
        f"sp.space_name, sp.space_code, sp.capacity "
        f"FROM edu_schedule s "
        f"LEFT JOIN edu_course c ON c.id = s.course_id "
        f"LEFT JOIN edu_class cl ON cl.id = s.class_id "
        f"LEFT JOIN users u ON u.id = s.teacher_id "
        f"LEFT JOIN spc_space sp ON sp.id = s.space_id "
        f"WHERE {' '.join(conditions)} ORDER BY s.weekday, s.period_seq", args)

    periods = query(
        "SELECT period_seq, period_name, start_time, end_time FROM edu_period "
        "WHERE del_flag = 0 ORDER BY period_seq")

    grid: dict[int, dict[int, list]] = {}
    for row in rows:
        weekday = int(row["weekday"])
        period = int(row["period_seq"])
        grid.setdefault(weekday, {}).setdefault(period, []).append(row)

    return ok({
        "view": view,
        "periods": periods,
        "grid": {str(k): {str(p): v for p, v in cells.items()} for k, cells in grid.items()},
        "total": len(rows),
    })


@bp.get("/edu/schedule/conflicts")
@require_login
@require_perm("school:edu:schedule:list")
def schedule_conflicts():
    """冲突检测：教师 / 班级 / 空间在同一时段重复占用。

    这是排课写入前的硬校验来源，也是排课引擎的诊断入口。
    """
    where, params = tenant_clause("s")
    term_id = request.args.get("termId")
    conditions = [where]
    args = list(params)
    if term_id:
        conditions.append("AND s.term_id = %s")
        args.append(int(term_id))

    rows = query(
        f"SELECT s.id, s.term_id, s.class_id, s.course_id, s.teacher_id, s.space_id, "
        f"s.period_seq, s.weekday, s.week_start, s.week_end, "
        f"c.course_name, cl.class_name, u.username AS teacher_name, sp.space_name "
        f"FROM edu_schedule s "
        f"LEFT JOIN edu_course c ON c.id = s.course_id "
        f"LEFT JOIN edu_class cl ON cl.id = s.class_id "
        f"LEFT JOIN users u ON u.id = s.teacher_id "
        f"LEFT JOIN spc_space sp ON sp.id = s.space_id "
        f"WHERE {' '.join(conditions)} "
        f"ORDER BY s.weekday, s.period_seq, s.id", args)

    conflicts: list[dict] = []
    index: dict[tuple, dict] = {}

    for row in rows:
        # 教学周区间有交集才算冲突
        for key, kind, label in (
            (("teacher", row["teacher_id"]), "TEACHER", row.get("teacher_name") or ""),
            (("class", row["class_id"]), "CLASS", row.get("class_name") or ""),
            (("space", row["space_id"]), "SPACE", row.get("space_name") or ""),
        ):
            if not key[1]:
                continue
            weekday = int(row["weekday"])
            period = int(row["period_seq"])
            slot = (key[0], key[1], weekday, period)
            previous = index.get(slot)
            if previous is None:
                index[slot] = row
                continue
            # 周次重叠判断
            if int(row["week_start"]) > int(previous["week_end"]) \
                    or int(previous["week_start"]) > int(row["week_end"]):
                continue
            conflicts.append({
                "type": kind,
                "label": label,
                "weekday": weekday,
                "periodSeq": period,
                "scheduleIds": [previous["id"], row["id"]],
                "courseNames": [previous.get("course_name"), row.get("course_name")],
                "message": f"{kind}「{label}」在周{weekday}第{period}节存在重复占用",
            })

    return ok({"conflicts": conflicts, "total": len(conflicts)})


def _check_conflicts(term_id: int, weekday: int, period: int, teacher_id: int,
                     class_id: int, space_id: int, exclude_id: int = 0) -> list[str]:
    """写入前冲突检查，返回冲突提示列表。"""
    messages: list[str] = []
    for column, value, label in (
        ("teacher_id", teacher_id, "教师"),
        ("class_id", class_id, "班级"),
        ("space_id", space_id, "空间"),
    ):
        if not value:
            continue
        rows = query(
            f"SELECT id, week_start, week_end FROM edu_schedule "
            f"WHERE del_flag = 0 AND term_id = %s AND weekday = %s AND period_seq = %s "
            f"AND {column} = %s AND id <> %s",
            (term_id, weekday, period, value, exclude_id))
        for row in rows:
            messages.append(f"{label}已被占用（课表 #{row['id']}）")
            break
    return messages


@bp.post("/edu/schedule")
@require_login
@guard_write("edu_schedule", "edu", ("schedule",), "POST")
def create_schedule():
    """新增课表：先做冲突校验，通过后写入。"""
    payload = request.get_json(silent=True) or {}
    required = ("term_id", "weekday", "period_seq", "class_course_id")
    for key in required:
        if not payload.get(key):
            return fail(f"缺少必要参数：{key}")

    term_id = int(payload["term_id"])
    weekday = int(payload["weekday"])
    period = int(payload["period_seq"])
    teacher_id = int(payload.get("teacher_id") or 0)
    class_id = int(payload.get("class_id") or 0)
    space_id = int(payload.get("space_id") or 0)

    conflicts = _check_conflicts(term_id, weekday, period, teacher_id, class_id, space_id)
    if conflicts:
        return fail("排课冲突：" + "；".join(conflicts))

    ctx = current_tenant()
    data = {
        "class_course_id": int(payload["class_course_id"]),
        "term_id": term_id,
        "space_id": space_id,
        "period_seq": period,
        "weekday": weekday,
        "week_start": int(payload.get("week_start") or 1),
        "week_end": int(payload.get("week_end") or 1),
        "single_week": 1 if payload.get("single_week") else 0,
        "teacher_id": teacher_id,
        "course_id": int(payload.get("course_id") or 0),
        "class_id": class_id,
        "status": payload.get("status") or "NORMAL",
        "customer_id": ctx.customer_id,
        "campus_id": ctx.campus_id,
        "org_id": ctx.org_id,
        "create_by": ctx.user_id,
        "update_by": ctx.user_id,
        "del_flag": 0,
    }
    cols = ", ".join(f"`{k}`" for k in data)
    placeholders = ", ".join(["%s"] * len(data))
    result = execute(
        f"INSERT INTO edu_schedule ({cols}) VALUES ({placeholders})", list(data.values()))
    return ok({"id": result["lastrowid"]})


@bp.post("/edu/schedule/<int:schedule_id>/adjust")
@require_login
@guard_write("edu_schedule", "edu", ("schedule",), "PUT")
def adjust_schedule(schedule_id: int):
    """调课：改星期 / 节次 / 空间，并留痕到 edu_schedule_change。"""
    payload = request.get_json(silent=True) or {}
    change_type = payload.get("change_type") or "MOVE"

    where, params = tenant_clause()
    origin = query(
        f"SELECT * FROM edu_schedule WHERE {where} AND id = %s", params + [schedule_id], one=True)
    if not origin:
        return fail("课表不存在", 404)

    target_weekday = int(payload.get("target_weekday") or origin["weekday"])
    target_period = int(payload.get("target_period_seq") or origin["period_seq"])
    target_space = int(payload.get("target_space_id") or origin["space_id"])

    conflicts = _check_conflicts(
        int(origin["term_id"]), target_weekday, target_period,
        int(origin["teacher_id"] or 0), int(origin["class_id"] or 0), target_space,
        exclude_id=schedule_id)
    if conflicts:
        return fail("调课冲突：" + "；".join(conflicts))

    ctx = current_tenant()
    execute(
        "UPDATE edu_schedule SET weekday = %s, period_seq = %s, space_id = %s, "
        "status = 'MOVED', update_by = %s WHERE id = %s",
        (target_weekday, target_period, target_space, ctx.user_id, schedule_id))

    execute(
        "INSERT INTO edu_schedule_change (schedule_id, change_type, origin_period_seq, "
        "origin_weekday, target_period_seq, target_weekday, target_space_id, apply_user_id, "
        "change_reason, change_date, customer_id, campus_id, org_id, create_by, update_by, del_flag) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 0)",
        (schedule_id, change_type, origin["period_seq"], origin["weekday"],
         target_period, target_weekday, target_space, ctx.user_id,
         payload.get("change_reason") or "", date.today(),
         ctx.customer_id, ctx.campus_id, ctx.org_id, ctx.user_id, ctx.user_id))
    return ok({"id": schedule_id})


@bp.post("/edu/schedule/swap")
@require_login
@guard_write("edu_schedule", "edu", ("schedule",), "PUT")
def swap_schedule():
    """调换两节课：互换星期与节次，双方都需通过冲突校验。"""
    payload = request.get_json(silent=True) or {}
    first_id = int(payload.get("scheduleId") or 0)
    second_id = int(payload.get("targetScheduleId") or 0)
    if not first_id or not second_id:
        return fail("缺少课表参数")

    where, params = tenant_clause()
    first = query(f"SELECT * FROM edu_schedule WHERE {where} AND id = %s",
                  params + [first_id], one=True)
    second = query(f"SELECT * FROM edu_schedule WHERE {where} AND id = %s",
                   params + [second_id], one=True)
    if not first or not second:
        return fail("课表不存在", 404)

    term_id = int(first["term_id"])
    conflicts = _check_conflicts(
        term_id, int(second["weekday"]), int(second["period_seq"]),
        int(first["teacher_id"] or 0), int(first["class_id"] or 0),
        int(first["space_id"] or 0), exclude_id=first_id)
    conflicts += _check_conflicts(
        term_id, int(first["weekday"]), int(first["period_seq"]),
        int(second["teacher_id"] or 0), int(second["class_id"] or 0),
        int(second["space_id"] or 0), exclude_id=second_id)
    if conflicts:
        return fail("调课冲突：" + "；".join(conflicts))

    ctx = current_tenant()
    execute(
        "UPDATE edu_schedule SET weekday = %s, period_seq = %s, update_by = %s WHERE id = %s",
        (second["weekday"], second["period_seq"], ctx.user_id, first_id))
    execute(
        "UPDATE edu_schedule SET weekday = %s, period_seq = %s, update_by = %s WHERE id = %s",
        (first["weekday"], first["period_seq"], ctx.user_id, second_id))

    for origin, target in ((first, second), (second, first)):
        execute(
            "INSERT INTO edu_schedule_change (schedule_id, change_type, target_schedule_id, "
            "origin_period_seq, origin_weekday, target_period_seq, target_weekday, "
            "apply_user_id, change_reason, change_date, customer_id, campus_id, org_id, "
            "create_by, update_by, del_flag) VALUES (%s, 'SWAP', %s, %s, %s, %s, %s, %s, %s, %s, "
            "%s, %s, %s, %s, %s, 0)",
            (origin["id"], target["id"], origin["period_seq"], origin["weekday"],
             target["period_seq"], target["weekday"], ctx.user_id,
             payload.get("change_reason") or "", date.today(),
             ctx.customer_id, ctx.campus_id, ctx.org_id, ctx.user_id, ctx.user_id))
    return ok({"id": first_id, "targetId": second_id})


@bp.get("/edu/score/statistics")
@require_login
@require_perm("school:edu:score:list")
def score_statistics():
    """成绩统计：按课程汇总平均分、及格率、优秀率与分数段分布。"""
    where, params = tenant_clause("sc")
    term_id = request.args.get("termId")
    class_id = request.args.get("classId")
    conditions = [where]
    args = list(params)
    if term_id:
        conditions.append("AND sc.term_id = %s")
        args.append(int(term_id))
    if class_id:
        conditions.append("AND sc.class_id = %s")
        args.append(int(class_id))

    rows = query(
        f"SELECT sc.id, sc.total_score, sc.credit, sc.grade_point, sc.status, "
        f"c.course_name, cl.class_name "
        f"FROM edu_score sc "
        f"LEFT JOIN edu_course c ON c.id = sc.course_id "
        f"LEFT JOIN edu_class cl ON cl.id = sc.class_id "
        f"WHERE {' '.join(conditions)}", args)

    summary = {
        "total": len(rows),
        "passed": 0,
        "excellent": 0,
        "avgScore": 0.0,
        "avgGradePoint": 0.0,
    }
    buckets = {"0-59": 0, "60-69": 0, "70-79": 0, "80-89": 0, "90-100": 0}
    score_sum = 0.0
    gp_sum = 0.0
    for row in rows:
        score = float(row.get("total_score") or 0)
        score_sum += score
        gp_sum += float(row.get("grade_point") or 0)
        if score >= 60:
            summary["passed"] += 1
        if score >= 85:
            summary["excellent"] += 1
        if score < 60:
            buckets["0-59"] += 1
        elif score < 70:
            buckets["60-69"] += 1
        elif score < 80:
            buckets["70-79"] += 1
        elif score < 90:
            buckets["80-89"] += 1
        else:
            buckets["90-100"] += 1

    if rows:
        summary["avgScore"] = round(score_sum / len(rows), 2)
        summary["avgGradePoint"] = round(gp_sum / len(rows), 2)
        summary["passRate"] = round(summary["passed"] / len(rows) * 100, 2)
        summary["excellentRate"] = round(summary["excellent"] / len(rows) * 100, 2)
    else:
        summary["passRate"] = 0
        summary["excellentRate"] = 0

    return ok({"summary": summary, "buckets": buckets, "records": rows[:200]})


@bp.get("/edu/term/current")
@require_login  # 豁免读权限：页面渲染元数据，各教学页学期筛选公共依赖
def current_term():
    """当前学期。"""
    where, params = tenant_clause()
    term = query(
        f"SELECT * FROM edu_term WHERE {where} AND is_current = 1 ORDER BY id DESC LIMIT 1",
        params, one=True)
    if not term:
        term = query(
            f"SELECT * FROM edu_term WHERE {where} AND status = 'ACTIVE' ORDER BY id DESC LIMIT 1",
            params, one=True)
    if not term:
        term = query(
            f"SELECT * FROM edu_term WHERE {where} ORDER BY id DESC LIMIT 1", params, one=True)
    return ok(term)


@bp.get("/edu/teaching/overview")
@require_login
@require_perm("school:edu:course:list")
def teaching_overview():
    """教学概览：课程数、班级数、课表数、授课教师数。"""
    where, params = tenant_clause()
    stats = {
        "courses": query(f"SELECT COUNT(*) c FROM edu_course WHERE {where}", params, one=True)["c"],
        "classes": query(f"SELECT COUNT(*) c FROM edu_class WHERE {where}", params, one=True)["c"],
        "schedules": query(f"SELECT COUNT(*) c FROM edu_schedule WHERE {where}", params, one=True)["c"],
        "teachers": query(
            f"SELECT COUNT(DISTINCT teacher_id) c FROM edu_class_course WHERE {where}",
            params, one=True)["c"],
    }
    return ok(stats)
