"""D16 数据预警域：指标、驾驶舱、预警规则与干预闭环。"""
from __future__ import annotations

from flask import Blueprint, request

from ..auth import require_login
from ..core.governance import guard_write
from ..core.security import require_perm
from ..core.responses import fail, ok
from ..core.tenant import current_tenant, tenant_clause
from ..db import execute, query

bp = Blueprint("domain_databoard", __name__)


@bp.get("/dwt/dashboard/overview")
@require_login
@require_perm("school:dwt:dashboard:list")
def dashboard_overview():
    """驾驶舱总览：学业、资助、心理、安全、体质五类预警统计 + 关键指标。"""
    ctx = current_tenant()
    where, params = tenant_clause()

    by_type = query(
        f"SELECT warn_type, warn_level, COUNT(*) AS cnt FROM dwt_warn_record "
        f"WHERE {where} AND handle_status = 'PENDING' "
        f"GROUP BY warn_type, warn_level", params)

    stats = {
        "students": query(f"SELECT COUNT(*) c FROM stu_student WHERE {where}", params, one=True)["c"],
        "classes": query(f"SELECT COUNT(*) c FROM edu_class WHERE {where}", params, one=True)["c"],
        "spaces": query(f"SELECT COUNT(*) c FROM spc_space WHERE {where}", params, one=True)["c"],
        "assets": query(f"SELECT COUNT(*) c FROM ast_item WHERE {where}", params, one=True)["c"],
        "pendingWarnings": query(
            f"SELECT COUNT(*) c FROM dwt_warn_record WHERE {where} AND handle_status = 'PENDING'",
            params, one=True)["c"],
        "handledWarnings": query(
            f"SELECT COUNT(*) c FROM dwt_warn_record WHERE {where} AND handle_status = 'CLOSED'",
            params, one=True)["c"],
        "todayAccess": query(
            "SELECT COUNT(*) c FROM sec_access_log WHERE customer_id = %s AND del_flag = 0 "
            "AND access_time >= CURDATE()", (ctx.customer_id,), one=True)["c"],
    }

    recent = query(
        f"SELECT w.id, w.warn_type, w.warn_level, w.target_type, w.target_name, "
        f"w.warn_content, w.warn_date, w.handle_status "
        f"FROM dwt_warn_record w WHERE {where} ORDER BY w.warn_date DESC, w.id DESC LIMIT 20",
        params)
    return ok({"stats": stats, "byType": by_type, "recent": recent})


@bp.get("/dwt/warnings")
@require_login
@require_perm("school:dwt:warning:list")
def warnings():
    """预警清单：支持按类型与处理状态过滤。"""
    where, params = tenant_clause()
    conditions = [where]
    args = list(params)
    warn_type = request.args.get("warnType")
    if warn_type:
        conditions.append("AND warn_type = %s")
        args.append(warn_type)
    handle_status = request.args.get("handleStatus")
    if handle_status:
        conditions.append("AND handle_status = %s")
        args.append(handle_status)
    warn_level = request.args.get("warnLevel")
    if warn_level:
        conditions.append("AND warn_level = %s")
        args.append(warn_level)

    rows = query(
        f"SELECT id, warn_type, warn_level, target_type, target_id, target_name, "
        f"warn_content, trigger_value, threshold_value, warn_date, handle_status, "
        f"handle_user_id, handle_time, handle_result "
        f"FROM dwt_warn_record WHERE {' '.join(conditions)} "
        f"ORDER BY warn_date DESC, id DESC LIMIT 300", args)
    return ok(rows)


@bp.post("/dwt/warnings/<int:record_id>/handle")
@require_login
@guard_write("dwt_warn_record", "dwt", ("warning",), "PUT")
def handle_warning(record_id: int):
    """预警干预：登记干预结果，闭环关闭。"""
    payload = request.get_json(silent=True) or {}
    result_text = payload.get("handle_result") or ""
    if not result_text:
        return fail("请填写干预结果")
    # 表内只有 handle_result 一个落库字段，备注按第二行并入结果文本，避免静默丢弃。
    remark_text = (payload.get("handle_remark") or "").strip()
    if remark_text:
        result_text = f"{result_text}\n{remark_text}"

    ctx = current_tenant()
    from datetime import datetime
    execute(
        "UPDATE dwt_warn_record SET handle_status = 'CLOSED', handle_result = %s, "
        "handle_user_id = %s, handle_time = %s, update_by = %s WHERE id = %s",
        (result_text, ctx.user_id, datetime.now(), ctx.user_id, record_id))
    return ok({"id": record_id, "handleStatus": "CLOSED"})


@bp.get("/dwt/indicator-list")
@require_login
@require_perm("school:dwt:indicator:list")
def indicators():
    """指标清单。"""
    where, params = tenant_clause()
    rows = query(
        f"SELECT indicator_code, indicator_name, domain_code, unit, calc_type, "
        f"dimension, refresh_cycle, target_value, warn_threshold, status "
        f"FROM dwt_indicator WHERE {where} ORDER BY domain_code, indicator_code", params)
    return ok(rows)


@bp.get("/dwt/report-list")
@require_login
@require_perm("school:dwt:report:list")
def reports():
    """报表清单。"""
    where, params = tenant_clause()
    rows = query(
        f"SELECT report_code, report_name, report_type, domain_code, permission_code, status "
        f"FROM dwt_report WHERE {where} ORDER BY report_code", params)
    return ok(rows)
