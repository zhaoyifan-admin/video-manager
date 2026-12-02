"""经营看板：基础档案计数与 Phase 2 收费统计接入真实数据。

所有统计均受部门数据范围约束，通过 prop_community.dept_id 过滤。
"""
from flask import Blueprint

import db

from ..auth import require_login
from ..common import scope_where
from ..responses import ok

bp = Blueprint("property_dashboard", __name__, url_prefix="/api/dashboard")


def _count(sql, params):
    row = db.query(sql, params, one=True)
    return int(row["total"]) if row else 0


def _sum(sql, params):
    row = db.query(sql, params, one=True)
    return float(row["total"] or 0) if row else 0.0


@bp.get("/overview")
@require_login
def overview():
    clause, params = scope_where("c")
    community_count = _count(
        f"SELECT COUNT(*) AS total FROM prop_community c WHERE {clause}", params
    )
    room_count = _count(
        f"SELECT COUNT(*) AS total FROM prop_room r"
        f" JOIN prop_community c ON c.id = r.community_id WHERE {clause}", params
    )
    owner_count = _count(
        f"SELECT COUNT(*) AS total FROM prop_owner o"
        f" JOIN prop_community c ON c.id = o.community_id WHERE {clause}", params
    )
    # Phase 2：本月应收 = 本月账期账单应收；实收 = 本月收费记录金额。
    receivable = _sum(
        "SELECT COALESCE(SUM(b.receivable_amount), 0) AS total FROM prop_bill b"
        " JOIN prop_community c ON c.id = b.community_id"
        f" WHERE {clause} AND b.bill_status <> 'VOID'"
        " AND b.billing_period = DATE_FORMAT(CURDATE(), '%%Y-%%m')", params,
    )
    collected = _sum(
        "SELECT COALESCE(SUM(p.amount), 0) AS total FROM prop_payment p"
        " JOIN prop_community c ON c.id = p.community_id"
        f" WHERE {clause} AND p.paid_at >= DATE_FORMAT(CURDATE(), '%%Y-%%m-01')", params,
    )
    overdue_count = _count(
        "SELECT COUNT(*) AS total FROM prop_bill b"
        " JOIN prop_community c ON c.id = b.community_id"
        f" WHERE {clause} AND b.bill_status IN ('UNPAID', 'PARTIAL')"
        " AND b.due_date < CURDATE()", params,
    )
    return ok({
        "communityCount": community_count,
        "roomCount": room_count,
        "ownerCount": owner_count,
        "receivableThisMonth": receivable,
        "collectedThisMonth": collected,
        "collectionRate": round(collected / receivable * 100, 2) if receivable else 0,
        "pendingRepairCount": 0,
        "overdueBillCount": overdue_count,
        "equipmentAlertCount": 0,
        "stage": "phase-2",
    })
