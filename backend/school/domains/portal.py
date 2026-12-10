"""D01 门户与工作台：聚合首页指标、待办中心、消息聚合、公告栏。"""
from __future__ import annotations

from datetime import date, datetime

from flask import Blueprint, request

from ..auth import require_login
from ..core.responses import ok
from ..core.tenant import current_tenant, tenant_clause
from ..db import query

bp = Blueprint("domain_portal", __name__)


@bp.get("/portal/dashboard")
@require_login  # 豁免读权限：全角色个人工作台
def dashboard():
    """工作台首页：核心指标卡片 + 待办 + 最新公告 + 快捷入口统计。"""
    ctx = current_tenant()
    where, params = tenant_clause()

    stats = {
        "students": query(f"SELECT COUNT(*) c FROM stu_student WHERE {where}", params, one=True)["c"],
        "teachers": query(
            f"SELECT COUNT(*) c FROM hr_employee WHERE {where} AND employee_type = 'TEACHER'",
            params, one=True)["c"],
        "classes": query(f"SELECT COUNT(*) c FROM edu_class WHERE {where}", params, one=True)["c"],
        "spaces": query(f"SELECT COUNT(*) c FROM spc_space WHERE {where}", params, one=True)["c"],
        "schedules": query(f"SELECT COUNT(*) c FROM edu_schedule WHERE {where}", params, one=True)["c"],
        "assets": query(f"SELECT COUNT(*) c FROM ast_item WHERE {where}", params, one=True)["c"],
        "pendingRepairs": query(
            f"SELECT COUNT(*) c FROM proc_repair_order WHERE {where} "
            f"AND status IN ('PENDING','ACCEPTED','PROCESSING')", params, one=True)["c"],
        "pendingWarnings": query(
            f"SELECT COUNT(*) c FROM dwt_warn_record WHERE {where} AND handle_status = 'PENDING'",
            params, one=True)["c"],
        "todoTasks": query(
            "SELECT COUNT(*) c FROM wf_task WHERE customer_id = %s AND assignee_id = %s "
            "AND status = 'PENDING' AND del_flag = 0", (ctx.customer_id, ctx.user_id), one=True)["c"],
        "myNotices": query(
            "SELECT COUNT(*) c FROM cms_notice WHERE customer_id = %s AND del_flag = 0 "
            "AND status = 'PUBLISHED'", (ctx.customer_id,), one=True)["c"],
    }

    # 待办任务
    todos = query(
        "SELECT t.id, t.task_name, t.arrive_time, i.biz_type, i.biz_title, "
        "i.id AS instance_id FROM wf_task t JOIN wf_instance i ON i.id = t.instance_id "
        "WHERE t.customer_id = %s AND t.assignee_id = %s AND t.status = 'PENDING' "
        "AND t.del_flag = 0 AND i.status = 'RUNNING' "
        "ORDER BY t.arrive_time DESC LIMIT 10", (ctx.customer_id, ctx.user_id))

    # 最新公告
    notices = query(
        "SELECT id, notice_title, notice_type, publish_date, top_flag, view_count "
        "FROM cms_notice WHERE customer_id = %s AND del_flag = 0 AND status = 'PUBLISHED' "
        "ORDER BY top_flag DESC, publish_date DESC LIMIT 8", (ctx.customer_id,))

    # 今日课表（按当前用户角色取教师视角或班级视角）
    today = date.today()
    weekday = today.isoweekday()
    term = query(
        "SELECT id, term_name FROM edu_term WHERE customer_id = %s AND is_current = 1 "
        "AND del_flag = 0 LIMIT 1", (ctx.customer_id,), one=True)
    today_schedule = []
    if term:
        today_schedule = query(
            "SELECT s.id, s.period_seq, s.weekday, c.course_name, cl.class_name, "
            "sp.space_name, p.period_name FROM edu_schedule s "
            "LEFT JOIN edu_course c ON c.id = s.course_id "
            "LEFT JOIN edu_class cl ON cl.id = s.class_id "
            "LEFT JOIN spc_space sp ON sp.id = s.space_id "
            "LEFT JOIN edu_period p ON p.term_id = s.term_id AND p.period_seq = s.period_seq "
            "WHERE s.customer_id = %s AND s.del_flag = 0 AND s.term_id = %s AND s.weekday = %s "
            "ORDER BY s.period_seq LIMIT 12",
            (ctx.customer_id, term["id"], weekday))

    # 校园论坛热帖
    hot_topics = query(
        "SELECT t.id, t.title, t.reply_count, t.view_count, t.like_count, "
        "u.username AS author_name FROM cms_topic t "
        "LEFT JOIN users u ON u.id = t.author_id "
        "WHERE t.customer_id = %s AND t.del_flag = 0 AND t.status = 'PUBLISHED' "
        "ORDER BY t.is_top DESC, t.like_count DESC LIMIT 5", (ctx.customer_id,))

    return ok({
        "stats": stats,
        "todos": todos,
        "notices": notices,
        "todaySchedule": today_schedule,
        "hotTopics": hot_topics,
        "term": term,
    })


@bp.get("/portal/calendar")
@require_login  # 豁免读权限：全角色校历入口
def calendar():
    """校历日程：按月返回日程与节假日。"""
    ctx = current_tenant()
    month = request.args.get("month") or date.today().strftime("%Y-%m")
    start = f"{month}-01"
    end = f"{month}-31"
    schedules = query(
        "SELECT id, schedule_title, schedule_type, start_time, end_time, "
        "space_id, owner_user_id, content FROM cal_schedule "
        "WHERE customer_id = %s AND del_flag = 0 AND start_time BETWEEN %s AND %s "
        "ORDER BY start_time LIMIT 200", (ctx.customer_id, start, end))
    holidays = query(
        "SELECT holiday_name, holiday_date, holiday_type, day_type FROM cal_holiday "
        "WHERE customer_id = %s AND del_flag = 0 AND holiday_date BETWEEN %s AND %s "
        "ORDER BY holiday_date", (ctx.customer_id, start, end))
    return ok({"schedules": schedules, "holidays": holidays})


@bp.get("/portal/messages")
@require_login  # 豁免读权限：全角色个人消息
def messages():
    """消息聚合：站内消息 + 待办 + 公告未读。"""
    ctx = current_tenant()
    records = query(
        "SELECT id, title, content, send_time, read_time, status FROM msg_record "
        "WHERE customer_id = %s AND receiver_id = %s AND del_flag = 0 "
        "ORDER BY send_time DESC LIMIT 50", (ctx.customer_id, ctx.user_id))
    unread = query(
        "SELECT COUNT(*) c FROM msg_record WHERE customer_id = %s AND receiver_id = %s "
        "AND status = 'SUCCESS' AND read_time IS NULL AND del_flag = 0",
        (ctx.customer_id, ctx.user_id), one=True)
    return ok({"records": records, "unread": unread["c"]})
