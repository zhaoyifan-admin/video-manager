"""D03 学工域：学生档案视图、考勤统计、家长端子女数据。"""
from __future__ import annotations

from datetime import date, timedelta

from flask import Blueprint, request

from ..auth import require_login
from ..core.governance import guard_write
from ..core.security import require_perm
from ..core.responses import fail, ok
from ..core.tenant import SCOPE_SELF, current_tenant, tenant_clause
from ..db import execute, query

bp = Blueprint("domain_student", __name__)


@bp.get("/stu/overview")
@require_login
@require_perm("school:stu:student:list")
def overview():
    """学工总览：学生数、男女比、在籍状态分布、今日考勤。"""
    where, params = tenant_clause()
    stats = {
        "total": query(f"SELECT COUNT(*) c FROM stu_student WHERE {where}", params, one=True)["c"],
        "male": query(
            f"SELECT COUNT(*) c FROM stu_student WHERE {where} AND gender = '男'",
            params, one=True)["c"],
        "female": query(
            f"SELECT COUNT(*) c FROM stu_student WHERE {where} AND gender = '女'",
            params, one=True)["c"],
        "boarding": query(
            f"SELECT COUNT(*) c FROM stu_student WHERE {where} AND student_type = 'BOARDING'",
            params, one=True)["c"],
    }
    by_status = query(
        f"SELECT enroll_status, COUNT(*) AS cnt FROM stu_student WHERE {where} "
        f"GROUP BY enroll_status", params)
    by_class = query(
        f"SELECT cl.id, cl.class_name, COUNT(s.id) AS cnt "
        f"FROM edu_class cl LEFT JOIN stu_student s ON s.class_id = cl.id AND s.del_flag = 0 "
        f"WHERE cl.del_flag = 0 AND cl.customer_id = %s GROUP BY cl.id, cl.class_name "
        f"ORDER BY cnt DESC LIMIT 20", (current_tenant().customer_id,))

    today = date.today()
    attendance = query(
        f"SELECT attend_type, COUNT(*) AS cnt FROM stu_attendance "
        f"WHERE customer_id = %s AND del_flag = 0 AND attend_date = %s GROUP BY attend_type",
        (current_tenant().customer_id, today))

    return ok({
        "stats": stats,
        "byStatus": by_status,
        "byClass": by_class,
        "todayAttendance": attendance,
    })


@bp.get("/stu/attendance/statistics")
@require_login
@require_perm("school:stu:attendance:list")
def attendance_statistics():
    """考勤统计：按日期区间汇总出勤率与异常明细。"""
    where, params = tenant_clause("a")
    start = request.args.get("startDate") or (date.today() - timedelta(days=30)).isoformat()
    end = request.args.get("endDate") or date.today().isoformat()
    class_id = request.args.get("classId")

    conditions = [where, "AND a.attend_date BETWEEN %s AND %s"]
    args = params + [start, end]
    if class_id:
        conditions.append("AND a.class_id = %s")
        args.append(int(class_id))

    rows = query(
        f"SELECT a.attend_type, COUNT(*) AS cnt FROM stu_attendance a "
        f"WHERE {' '.join(conditions)} GROUP BY attend_type", args)
    abnormal = query(
        f"SELECT a.id, a.student_id, s.student_name, s.student_no, a.attend_date, "
        f"a.period_seq, a.attend_type, a.check_source, cl.class_name "
        f"FROM stu_attendance a "
        f"LEFT JOIN stu_student s ON s.id = a.student_id "
        f"LEFT JOIN edu_class cl ON cl.id = a.class_id "
        f"WHERE {' '.join(conditions)} AND a.attend_type IN ('ABSENT','LATE','EARLY') "
        f"ORDER BY a.attend_date DESC LIMIT 200", args)

    summary = {"total": 0, "present": 0, "abnormal": 0}
    for row in rows:
        count = int(row["cnt"])
        summary["total"] += count
        if row["attend_type"] == "PRESENT":
            summary["present"] += count
        else:
            summary["abnormal"] += count
    summary["rate"] = round(summary["present"] / summary["total"] * 100, 2) if summary["total"] else 0
    return ok({"summary": summary, "byType": rows, "abnormal": abnormal})


@bp.get("/stu/children")
@require_login  # 豁免读权限：家长/学生本人数据，服务端按身份与绑定关系过滤
def my_children():
    """家长端：当前账号绑定的子女及其学业数据。"""
    ctx = current_tenant()
    # 学生与家长的数据范围都是 SELF，但语义相反：
    # 学生看「本人档案」，家长看「子女档案」。必须按身份区分，
    # 否则家长会拿到全体学生名单。
    if ctx.person_type == "STUDENT":
        where, params = tenant_clause()
        rows = query(
            f"SELECT id, student_no, student_name, gender, class_id FROM stu_student "
            f"WHERE {where} AND id = %s",
            params + [ctx.self_student_id],
        )
        return ok({"children": rows, "relation": "SELF"})

    where, params = tenant_clause()
    rows = query(
        f"SELECT s.id, s.student_no, s.student_name, s.gender, s.class_id, "
        f"r.relation_type, r.guardian_name, r.is_main, r.can_query_score, r.can_consume, "
        f"cl.class_name "
        f"FROM stu_guardian_relation r "
        f"JOIN stu_student s ON s.id = r.student_id "
        f"LEFT JOIN edu_class cl ON cl.id = s.class_id "
        f"WHERE r.del_flag = 0 AND s.del_flag = 0 AND r.guardian_user_id = %s "
        f"AND s.customer_id = %s",
        (ctx.user_id, ctx.customer_id))
    return ok({"children": rows, "relation": "GUARDIAN"})


@bp.get("/stu/children/<int:student_id>/scores")
@require_login  # 豁免读权限：家长按 can_query_score 服务端判定
def child_scores(student_id: int):
    """家长端：按开放范围查询子女成绩。"""
    ctx = current_tenant()
    relation = query(
        "SELECT can_query_score FROM stu_guardian_relation "
        "WHERE student_id = %s AND guardian_user_id = %s AND del_flag = 0",
        (student_id, ctx.user_id), one=True)
    if not relation or not relation.get("can_query_score"):
        return fail("无权查询该学生成绩", 403)

    rows = query(
        "SELECT sc.term_id, sc.total_score, sc.credit, sc.grade_point, sc.status, "
        "c.course_name, t.term_name "
        "FROM edu_score sc "
        "LEFT JOIN edu_course c ON c.id = sc.course_id "
        "LEFT JOIN edu_term t ON t.id = sc.term_id "
        "WHERE sc.student_id = %s AND sc.customer_id = %s AND sc.del_flag = 0 "
        "ORDER BY sc.term_id DESC",
        (student_id, ctx.customer_id))
    return ok(rows)


@bp.get("/stu/attendance/today")
@require_login
@require_perm("school:stu:attendance:list")
def today_attendance():
    """今日考勤登记：列出应到与实到学生，供班主任快速点名。"""
    where, params = tenant_clause("s")
    class_id = request.args.get("classId")
    conditions = [where]
    args = list(params)
    if class_id:
        conditions.append("AND s.class_id = %s")
        args.append(int(class_id))

    today = date.today()
    rows = query(
        f"SELECT s.id AS student_id, s.student_no, s.student_name, "
        f"a.id AS attendance_id, a.attend_type, a.check_source, a.period_seq "
        f"FROM stu_student s "
        f"LEFT JOIN stu_attendance a ON a.student_id = s.id AND a.attend_date = %s "
        f"AND a.del_flag = 0 "
        f"WHERE s.del_flag = 0 AND {' '.join(conditions)} "
        f"ORDER BY s.student_no LIMIT 300",
        [today] + args)
    return ok(rows)


@bp.post("/stu/attendance")
@require_login
@guard_write("stu_attendance", "stu", ("attendance",), "POST")
def record_attendance():
    """登记考勤（单条）。"""
    from ..core.tenant import current_tenant as _ctx
    payload = request.get_json(silent=True) or {}
    student_id = int(payload.get("student_id") or 0)
    if not student_id:
        return fail("缺少学生参数")
    ctx = _ctx()
    data = {
        "student_id": student_id,
        "class_id": int(payload.get("class_id") or 0),
        "attend_date": payload.get("attend_date") or date.today().isoformat(),
        "period_seq": int(payload.get("period_seq") or 0),
        "attend_type": payload.get("attend_type") or "PRESENT",
        "check_source": payload.get("check_source") or "MANUAL",
        "checked_by": ctx.user_id,
        "check_time": payload.get("check_time"),
        "remark": payload.get("remark") or "",
        "customer_id": ctx.customer_id,
        "campus_id": ctx.campus_id,
        "org_id": ctx.org_id,
        "create_by": ctx.user_id,
        "update_by": ctx.user_id,
        "del_flag": 0,
    }
    cols = ", ".join(f"`{k}`" for k in data)
    placeholders = ", ".join(["%s"] * len(data))
    result = execute(f"INSERT INTO stu_attendance ({cols}) VALUES ({placeholders})",
                      list(data.values()))
    return ok({"id": result["lastrowid"]})


@bp.get("/stu/mental/overview")
@require_login
@require_perm("school:stu:psych:list")
def mental_overview():
    """心理健康概览：按风险等级统计心理档案（最小授权，统计数据脱敏）。"""
    where, params = tenant_clause()
    rows = query(
        f"SELECT risk_level, COUNT(*) AS cnt FROM stu_psych_record "
        f"WHERE {where} GROUP BY risk_level", params)
    follow_ups = query(
        f"SELECT id, student_id, consult_date, risk_level, next_follow_date "
        f"FROM stu_psych_record WHERE {where} AND next_follow_date IS NOT NULL "
        f"ORDER BY next_follow_date LIMIT 50", params)
    return ok({"byLevel": rows, "followUps": follow_ups})
