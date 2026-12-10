"""D04/D05/D06 科研就业、招生、人事域。"""
from __future__ import annotations

from flask import Blueprint, request

from ..auth import require_login
from ..core.security import require_perm
from ..core.responses import ok
from ..core.tenant import tenant_clause
from ..db import query

bp = Blueprint("domain_research", __name__)


@bp.get("/res/overview")
@require_login
@require_perm("school:res:project:list")
def research_overview():
    """科研概览：项目、成果、平台与经费统计。"""
    where, params = tenant_clause()
    stats = {
        "projects": query(f"SELECT COUNT(*) c FROM res_project WHERE {where}", params, one=True)["c"],
        "achievements": query(
            f"SELECT COUNT(*) c FROM res_achievement WHERE {where}", params, one=True)["c"],
        "labs": query(f"SELECT COUNT(*) c FROM res_lab WHERE {where}", params, one=True)["c"],
        "fundTotal": query(
            f"SELECT COALESCE(SUM(amount), 0) s FROM res_fund WHERE {where}",
            params, one=True)["s"],
        "expenseTotal": query(
            f"SELECT COALESCE(SUM(amount), 0) s FROM res_expense WHERE {where}",
            params, one=True)["s"],
    }
    by_type = query(
        f"SELECT achievement_type, COUNT(*) AS cnt FROM res_achievement "
        f"WHERE {where} GROUP BY achievement_type", params)
    return ok({"stats": stats, "byType": by_type})


@bp.get("/adm/overview")
@require_login
@require_perm("school:adm:plan:list")
def admission_overview():
    """招生概览：计划、报名、录取漏斗。"""
    where, params = tenant_clause()
    plans = query(f"SELECT COUNT(*) c FROM adm_plan WHERE {where}", params, one=True)["c"]
    enrolls = query(f"SELECT COUNT(*) c FROM adm_enroll WHERE {where}", params, one=True)["c"]
    admits = query(f"SELECT COUNT(*) c FROM adm_admit WHERE {where}", params, one=True)["c"]
    checkins = query(f"SELECT COUNT(*) c FROM adm_checkin WHERE {where}", params, one=True)["c"]
    by_status = query(
        f"SELECT status, COUNT(*) AS cnt FROM adm_enroll WHERE {where} GROUP BY status", params)
    return ok({
        "stats": {"plans": plans, "enrolls": enrolls, "admits": admits, "checkins": checkins},
        "byStatus": by_status,
    })


@bp.get("/hr/overview")
@require_login
@require_perm("school:hr:employee:list")
def hr_overview():
    """人事概览：员工数、在职状态、职称与部门分布。"""
    where, params = tenant_clause()
    stats = {
        "total": query(f"SELECT COUNT(*) c FROM hr_employee WHERE {where}", params, one=True)["c"],
        "active": query(
            f"SELECT COUNT(*) c FROM hr_employee WHERE {where} AND work_status = 'ACTIVE'",
            params, one=True)["c"],
        "teachers": query(
            f"SELECT COUNT(*) c FROM hr_employee WHERE {where} AND employee_type = 'TEACHER'",
            params, one=True)["c"],
    }
    by_status = query(
        f"SELECT work_status, COUNT(*) AS cnt FROM hr_employee WHERE {where} GROUP BY work_status",
        params)
    by_title = query(
        f"SELECT title, COUNT(*) AS cnt FROM hr_employee WHERE {where} AND title <> '' "
        f"GROUP BY title ORDER BY cnt DESC LIMIT 10", params)
    return ok({"stats": stats, "byStatus": by_status, "byTitle": by_title})
