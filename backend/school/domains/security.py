"""D12 安防域：访客登记、门禁记录、巡更值班、隐患与事件。"""
from __future__ import annotations

from datetime import datetime

from flask import Blueprint, request

from ..auth import require_login
from ..core.governance import guard_write
from ..core.security import require_perm
from ..core.responses import fail, ok
from ..core.tenant import current_tenant, tenant_clause
from ..db import execute, query

bp = Blueprint("domain_security", __name__)


@bp.get("/sec/overview")
@require_login
@require_perm("school:sec:device:list")
def overview():
    """安防总览：设备在线数、今日门禁通行、在访访客、待整改隐患。"""
    ctx = current_tenant()
    stats = {
        "devices": query(
            "SELECT COUNT(*) c FROM sec_device WHERE customer_id = %s AND del_flag = 0",
            (ctx.customer_id,), one=True)["c"],
        "online": query(
            "SELECT COUNT(*) c FROM sec_device WHERE customer_id = %s AND del_flag = 0 "
            "AND online_status = 1", (ctx.customer_id,), one=True)["c"],
        "todayAccess": query(
            "SELECT COUNT(*) c FROM sec_access_log WHERE customer_id = %s AND del_flag = 0 "
            "AND access_time >= CURDATE()", (ctx.customer_id,), one=True)["c"],
        "visiting": query(
            "SELECT COUNT(*) c FROM sec_visitor WHERE customer_id = %s AND del_flag = 0 "
            "AND status = 'VISITING'", (ctx.customer_id,), one=True)["c"],
        "pendingHazard": query(
            "SELECT COUNT(*) c FROM sec_hazard WHERE customer_id = %s AND del_flag = 0 "
            "AND status IN ('PENDING','RECTIFYING')", (ctx.customer_id,), one=True)["c"],
    }
    by_type = query(
        "SELECT device_type, COUNT(*) AS cnt FROM sec_device "
        "WHERE customer_id = %s AND del_flag = 0 GROUP BY device_type", (ctx.customer_id,))
    return ok({"stats": stats, "byDeviceType": by_type})


@bp.post("/sec/visitors/register")
@require_login
@guard_write("sec_visitor", "sec", ("visitor",), "POST")
def register_visitor():
    """访客登记：登记到访信息，状态为在访。"""
    payload = request.get_json(silent=True) or {}
    name = payload.get("visitor_name") or ""
    if not name:
        return fail("请填写访客姓名")

    ctx = current_tenant()
    now = datetime.now()
    data = {
        "visitor_name": name,
        "id_card": payload.get("id_card") or "",
        "phone": payload.get("phone") or "",
        "visit_reason": payload.get("visit_reason") or "",
        "host_user_id": int(payload.get("host_user_id") or 0),
        "host_org_id": int(payload.get("host_org_id") or ctx.org_id),
        "visit_space_id": int(payload.get("visit_space_id") or 0),
        "arrive_time": now,
        "plate_no": payload.get("plate_no") or "",
        "plate_pic_url": payload.get("plate_pic_url") or "",
        "id_pic_url": payload.get("id_pic_url") or "",
        "status": "VISITING",
        "operator_id": ctx.user_id,
        "customer_id": ctx.customer_id,
        "campus_id": ctx.campus_id,
        "org_id": ctx.org_id,
        "create_by": ctx.user_id,
        "update_by": ctx.user_id,
        "del_flag": 0,
    }
    cols = ", ".join(f"`{k}`" for k in data)
    placeholders = ", ".join(["%s"] * len(data))
    result = execute(f"INSERT INTO sec_visitor ({cols}) VALUES ({placeholders})",
                      list(data.values()))
    return ok({"id": result["lastrowid"]})


@bp.post("/sec/visitors/<int:visitor_id>/leave")
@require_login
@guard_write("sec_visitor", "sec", ("visitor",), "PUT")
def visitor_leave(visitor_id: int):
    """访客离校。"""
    ctx = current_tenant()
    execute(
        "UPDATE sec_visitor SET status = 'LEFT', leave_time = %s, update_by = %s WHERE id = %s",
        (datetime.now(), ctx.user_id, visitor_id))
    return ok({"id": visitor_id, "status": "LEFT"})


@bp.get("/sec/access/statistics")
@require_login
@require_perm("school:sec:access:list")
def access_statistics():
    """门禁通行统计：按小时与空间汇总。"""
    ctx = current_tenant()
    start = request.args.get("startDate")
    end = request.args.get("endDate")
    conditions = ["customer_id = %s", "del_flag = 0"]
    join_conditions = ["a.customer_id = %s", "a.del_flag = 0"]
    args = [ctx.customer_id]
    if start:
        conditions.append("AND access_time >= %s")
        args.append(start)
    if end:
        conditions.append("AND access_time <= %s")
        args.append(end)

    by_hour = query(
        f"SELECT HOUR(access_time) AS hour, COUNT(*) AS cnt FROM sec_access_log "
        f"WHERE {' AND '.join(conditions)} GROUP BY hour ORDER BY hour", args)
    by_space = query(
        f"SELECT s.space_name, COUNT(*) AS cnt FROM sec_access_log a "
        f"LEFT JOIN spc_space s ON s.id = a.space_id "
        f"WHERE {' AND '.join(join_conditions)} GROUP BY s.id, s.space_name "
        f"ORDER BY cnt DESC LIMIT 20", args)
    denied = query(
        f"SELECT COUNT(*) AS cnt FROM sec_access_log "
        f"WHERE {' AND '.join(conditions)} AND access_result = 'DENY'", args)
    return ok({"byHour": by_hour, "bySpace": by_space, "denied": denied[0]["cnt"] if denied else 0})


@bp.post("/sec/hazards/<int:hazard_id>/rectify")
@require_login
@guard_write("sec_hazard", "sec", ("hazard",), "PUT")
def rectify_hazard(hazard_id: int):
    """隐患整改登记。"""
    payload = request.get_json(silent=True) or {}
    ctx = current_tenant()
    execute(
        "UPDATE sec_hazard SET rectify_result = %s, rectify_date = %s, rectify_user_id = %s, "
        "status = 'RECTIFIED', update_by = %s WHERE id = %s",
        (payload.get("rectify_result") or "", date_today(), ctx.user_id, ctx.user_id, hazard_id))
    return ok({"id": hazard_id, "status": "RECTIFIED"})


@bp.post("/sec/incidents/report")
@require_login
@guard_write("sec_incident", "sec", ("incident",), "POST")
def report_incident():
    """安全事件上报。"""
    payload = request.get_json(silent=True) or {}
    title = payload.get("incident_title") or ""
    if not title:
        return fail("请填写事件标题")

    ctx = current_tenant()
    data = {
        "incident_title": title,
        "incident_type": payload.get("incident_type") or "OTHER",
        "incident_level": payload.get("incident_level") or "LOW",
        "space_id": int(payload.get("space_id") or 0),
        "occur_time": payload.get("occur_time") or datetime.now(),
        "reporter_id": ctx.user_id,
        "description": payload.get("description") or "",
        "status": "REPORTED",
        "customer_id": ctx.customer_id,
        "campus_id": ctx.campus_id,
        "org_id": ctx.org_id,
        "create_by": ctx.user_id,
        "update_by": ctx.user_id,
        "del_flag": 0,
    }
    cols = ", ".join(f"`{k}`" for k in data)
    placeholders = ", ".join(["%s"] * len(data))
    result = execute(f"INSERT INTO sec_incident ({cols}) VALUES ({placeholders})",
                      list(data.values()))
    return ok({"id": result["lastrowid"]})


def date_today():
    from datetime import date
    return date.today()
