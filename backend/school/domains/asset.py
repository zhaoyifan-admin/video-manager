"""D07 资产采购域：资产台账、报修工单流转、采购闭环。"""
from __future__ import annotations

from datetime import datetime

from flask import Blueprint, request

from ..auth import require_login
from ..core.governance import guard_write
from ..core.security import require_perm
from ..core.responses import fail, ok
from ..core.tenant import current_tenant, tenant_clause
from ..db import execute, query

bp = Blueprint("domain_asset", __name__)


@bp.get("/ast/overview")
@require_login
@require_perm("school:ast:item:list")
def asset_overview():
    """资产总览：数量、原值净值、分类分布、状态分布。"""
    where, params = tenant_clause()
    stats = query(
        f"SELECT COUNT(*) AS cnt, COALESCE(SUM(price), 0) AS total_price, "
        f"COALESCE(SUM(net_value), 0) AS net_value FROM ast_item WHERE {where}",
        params, one=True)
    by_status = query(
        f"SELECT status, COUNT(*) AS cnt FROM ast_item WHERE {where} GROUP BY status", params)
    by_category = query(
        f"SELECT c.category_name, COUNT(i.id) AS cnt, COALESCE(SUM(i.net_value), 0) AS value "
        f"FROM ast_category c LEFT JOIN ast_item i ON i.category_id = c.id AND i.del_flag = 0 "
        f"WHERE c.customer_id = %s AND c.del_flag = 0 "
        f"GROUP BY c.id, c.category_name ORDER BY cnt DESC LIMIT 20",
        (current_tenant().customer_id,))
    return ok({"stats": stats, "byStatus": by_status, "byCategory": by_category})


@bp.get("/proc/repair/overview")
@require_login
@require_perm("school:proc:repair:list")
def repair_overview():
    """报修工单总览：状态分布、紧急度分布、平均处理时长。"""
    where, params = tenant_clause()
    by_status = query(
        f"SELECT status, COUNT(*) AS cnt FROM proc_repair_order WHERE {where} GROUP BY status",
        params)
    by_urgency = query(
        f"SELECT urgency, COUNT(*) AS cnt FROM proc_repair_order WHERE {where} GROUP BY urgency",
        params)
    avg = query(
        f"SELECT AVG(duration_minutes) AS avg_minutes, "
        f"AVG(rating_score) AS avg_rating FROM proc_repair_order WHERE {where}",
        params, one=True)
    return ok({
        "byStatus": by_status,
        "byUrgency": by_urgency,
        "avgMinutes": round(float(avg["avg_minutes"] or 0), 1) if avg else 0,
        "avgRating": round(float(avg["avg_rating"] or 0), 2) if avg else 0,
    })


@bp.post("/proc/repair/<int:order_id>/dispatch")
@require_login
@guard_write("proc_repair_order", "proc", ("repair",), "PUT")
def dispatch_repair(order_id: int):
    """派单：把工单指派给维修工并记录日志。"""
    payload = request.get_json(silent=True) or {}
    worker_id = int(payload.get("worker_id") or 0)
    if not worker_id:
        return fail("缺少维修工参数")

    ctx = current_tenant()
    where, params = tenant_clause()
    order = query(
        f"SELECT * FROM proc_repair_order WHERE {where} AND id = %s",
        params + [order_id], one=True)
    if not order:
        return fail("工单不存在", 404)
    if order["status"] not in ("PENDING", "ACCEPTED"):
        return fail("当前状态不允许派单")

    execute(
        "UPDATE proc_repair_order SET dispatcher_id = %s, worker_id = %s, "
        "status = 'ACCEPTED', accept_time = %s, update_by = %s WHERE id = %s",
        (ctx.user_id, worker_id, datetime.now(), ctx.user_id, order_id))

    execute(
        "INSERT INTO proc_repair_log (order_id, action_type, operator_id, action_content, "
        "action_time, customer_id, campus_id, org_id, create_by, update_by, del_flag) "
        "VALUES (%s, 'DISPATCH', %s, %s, %s, %s, %s, %s, %s, %s, 0)",
        (order_id, ctx.user_id, payload.get("content") or "派单", datetime.now(),
         ctx.customer_id, ctx.campus_id, ctx.org_id, ctx.user_id, ctx.user_id))
    return ok({"id": order_id, "status": "ACCEPTED"})


@bp.post("/proc/repair/<int:order_id>/finish")
@require_login
@guard_write("proc_repair_order", "proc", ("repair",), "PUT")
def finish_repair(order_id: int):
    """完工：登记耗时与费用，工单转为待验收。"""
    payload = request.get_json(silent=True) or {}
    ctx = current_tenant()
    where, params = tenant_clause()
    order = query(
        f"SELECT * FROM proc_repair_order WHERE {where} AND id = %s",
        params + [order_id], one=True)
    if not order:
        return fail("工单不存在", 404)

    now = datetime.now()
    duration = int(payload.get("duration_minutes") or 0)
    if not duration:
        duration = int((now - order["accept_time"]).total_seconds() // 60) if order.get("accept_time") else 0

    execute(
        "UPDATE proc_repair_order SET status = 'FINISHED', finish_time = %s, "
        "duration_minutes = %s, cost = %s, material_cost = %s, update_by = %s WHERE id = %s",
        (now, duration, payload.get("cost") or 0, payload.get("material_cost") or 0,
         ctx.user_id, order_id))

    execute(
        "INSERT INTO proc_repair_log (order_id, action_type, operator_id, action_content, "
        "action_time, customer_id, campus_id, org_id, create_by, update_by, del_flag) "
        "VALUES (%s, 'FINISH', %s, %s, %s, %s, %s, %s, %s, %s, 0)",
        (order_id, ctx.user_id, payload.get("content") or "完工", now,
         ctx.customer_id, ctx.campus_id, ctx.org_id, ctx.user_id, ctx.user_id))
    return ok({"id": order_id, "status": "FINISHED", "durationMinutes": duration})


@bp.post("/proc/repair/<int:order_id>/confirm")
@require_login
@guard_write("proc_repair_order", "proc", ("repair",), "PUT")
def confirm_repair(order_id: int):
    """验收：登记评价分数与内容，工单闭环。"""
    payload = request.get_json(silent=True) or {}
    ctx = current_tenant()
    where, params = tenant_clause()
    order = query(
        f"SELECT * FROM proc_repair_order WHERE {where} AND id = %s",
        params + [order_id], one=True)
    if not order:
        return fail("工单不存在", 404)
    if order["status"] != "FINISHED":
        return fail("工单尚未完工，无法验收")

    execute(
        "UPDATE proc_repair_order SET status = 'CONFIRMED', rating_score = %s, "
        "rating_comment = %s, update_by = %s WHERE id = %s",
        (payload.get("rating_score") or 0, payload.get("rating_comment") or "",
         ctx.user_id, order_id))
    execute(
        "INSERT INTO proc_repair_log (order_id, action_type, operator_id, action_content, "
        "action_time, customer_id, campus_id, org_id, create_by, update_by, del_flag) "
        "VALUES (%s, 'CONFIRM', %s, %s, %s, %s, %s, %s, %s, %s, 0)",
        (order_id, ctx.user_id, payload.get("rating_comment") or "验收通过", datetime.now(),
         ctx.customer_id, ctx.campus_id, ctx.org_id, ctx.user_id, ctx.user_id))
    return ok({"id": order_id, "status": "CONFIRMED"})


@bp.get("/proc/repair/workers")
@require_login
@require_perm("school:proc:repair:list")
def repair_workers():
    """可派单的维修工候选：按角色筛选本租户账号，并带出中文显示名。

    派单接口要求 worker_id 指向平台账号（users.id），界面需要一个可读的人员列表，
    因此这里返回 id / displayName / username / roleName 四项，前端直接渲染下拉。
    """
    ctx = current_tenant()
    rows = query(
        "SELECT u.id AS id, "
        "COALESCE(NULLIF(p.display_name, ''), u.username) AS display_name, "
        "u.username AS username, "
        "GROUP_CONCAT(r.role_name ORDER BY r.sort_no SEPARATOR '、') AS role_names "
        "FROM users u "
        "JOIN sys_user_role ur ON ur.user_id = u.id "
        "JOIN sys_role r ON r.id = ur.role_id "
        "LEFT JOIN sys_user_profile p ON p.user_id = u.id "
        "WHERE u.customer_id = %s AND u.sub_code = 'school' AND r.status = 1 "
        "AND r.role_code IN ('R013', 'R012', 'R016') "
        "GROUP BY u.id, u.username, p.display_name "
        "ORDER BY MIN(r.sort_no), display_name",
        (ctx.customer_id,))
    return ok([
        {
            "id": row["id"],
            "displayName": row["display_name"],
            "username": row["username"],
            "roleName": row["role_names"] or "",
        }
        for row in rows
    ])


@bp.get("/proc/repair/my-orders")
@require_login  # 豁免读权限：维修工个人工单，服务端按 worker_id=本人过滤
def my_orders():
    """我的工单：维修工视角。"""
    ctx = current_tenant()
    rows = query(
        "SELECT id, order_no, title, repair_type, urgency, status, report_time, "
        "accept_time, finish_time, space_id "
        "FROM proc_repair_order WHERE customer_id = %s AND worker_id = %s AND del_flag = 0 "
        "ORDER BY FIELD(status, 'PENDING', 'ACCEPTED', 'PROCESSING', 'FINISHED'), report_time DESC",
        (ctx.customer_id, ctx.user_id))
    return ok(rows)


@bp.get("/proc/purchase/statistics")
@require_login
@require_perm("school:proc:purchase:list")
def purchase_statistics():
    """采购统计：按供应商汇总采购金额与订单数。"""
    where, params = tenant_clause("p")
    rows = query(
        f"SELECT s.supplier_name, COUNT(p.id) AS cnt, "
        f"COALESCE(SUM(p.total_amount), 0) AS amount "
        f"FROM proc_purchase p JOIN proc_supplier s ON s.id = p.supplier_id "
        f"WHERE {where} AND p.del_flag = 0 GROUP BY s.id, s.supplier_name "
        f"ORDER BY amount DESC LIMIT 20", params)
    return ok(rows)
