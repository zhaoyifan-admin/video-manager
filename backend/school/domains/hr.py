"""D06 人事域：教职工考勤、薪酬统计、工作量核算。"""
from __future__ import annotations

from datetime import date, timedelta

from flask import Blueprint, request

from ..auth import require_login
from ..core.datascope import entity_scope_clause, org_scope_filter
from ..core.security import require_perm
from ..core.responses import ok
from ..core.tenant import SCOPE_SELF, current_tenant, tenant_clause
from ..db import query

bp = Blueprint("domain_hr", __name__)


@bp.get("/hr/attendance/statistics")
@require_login
@require_perm("school:hr:attendance:list")
def attendance_statistics():
    """教职工考勤统计：区间内出勤与加班汇总。

    行级过滤（期 3a）：按实体锚点 employee_id 的归属组织/本人收口。
    """
    where, params = tenant_clause()
    entity_sql, entity_params = entity_scope_clause("employee_id")
    if entity_sql:
        where += f" AND {entity_sql}"
        params += entity_params
    start = request.args.get("startDate") or (date.today() - timedelta(days=30)).isoformat()
    end = request.args.get("endDate") or date.today().isoformat()
    rows = query(
        f"SELECT attend_type, COUNT(*) AS cnt, COALESCE(SUM(work_hours), 0) AS hours "
        f"FROM hr_attendance WHERE {where} AND attend_date BETWEEN %s AND %s "
        f"GROUP BY attend_type", params + [start, end])
    return ok({"byType": rows})


@bp.get("/hr/payroll/statistics")
@require_login
@require_perm("school:hr:payroll:list")
def payroll_statistics():
    """薪酬统计：按月汇总发放总额与人数。

    行级过滤（期 3a）：薪酬为敏感数据，按实体锚点 employee_id 收口。
    """
    where, params = tenant_clause()
    entity_sql, entity_params = entity_scope_clause("employee_id")
    if entity_sql:
        where += f" AND {entity_sql}"
        params += entity_params
    rows = query(
        f"SELECT payroll_month, COUNT(*) AS cnt, "
        f"COALESCE(SUM(base_salary), 0) AS base, "
        f"COALESCE(SUM(performance_salary), 0) AS perf, "
        f"COALESCE(SUM(total_amount), 0) AS total "
        f"FROM hr_payroll WHERE {where} GROUP BY payroll_month ORDER BY payroll_month DESC",
        params)
    return ok(rows)


@bp.get("/hr/workload/summary")
@require_login
@require_perm("school:edu:workload:list")
def workload_summary():
    """工作量汇总：按教师统计各类工作量合计。

    行级过滤（期 3a）：聚合主体是 hr_employee（org_id_ref 直锚）——
    组织范围按 e.org_id_ref 收口；SELF 范围只看本人；班级范围降级组织。
    """
    ctx_org_sql, ctx_org_params = org_scope_filter("org_id_ref", alias="e")
    ctx = current_tenant()
    self_cond = ""
    self_params: list = []
    if ctx.data_scope == SCOPE_SELF and not ctx.is_subsystem_admin:
        if int(ctx.self_employee_id or 0) > 0:
            self_cond = " AND e.id = %s"
            self_params = [int(ctx.self_employee_id)]
        else:
            self_cond = " AND 1 = 0"
    rows = query(
        f"SELECT e.employee_no, e.employee_name, e.title, "
        f"COALESCE(SUM(w.workload), 0) AS total, "
        f"COUNT(w.id) AS items "
        f"FROM hr_employee e "
        f"LEFT JOIN hr_workload w ON w.employee_id = e.id AND w.del_flag = 0 "
        f"WHERE e.del_flag = 0 AND e.customer_id = %s"
        f"{(' AND ' + ctx_org_sql) if ctx_org_sql else ''}{self_cond} "
        f"GROUP BY e.id, e.employee_no, e.employee_name, e.title "
        f"ORDER BY total DESC LIMIT 100",
        [current_customer_id()] + ctx_org_params + self_params)
    return ok(rows)


def current_customer_id() -> int:
    from ..core.tenant import current_tenant
    return current_tenant().customer_id
