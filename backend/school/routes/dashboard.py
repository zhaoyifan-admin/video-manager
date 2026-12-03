"""校务首页概览：未读通知、今日课表与快捷入口。"""
from datetime import date

from flask import Blueprint, g

from ..auth import require_login
from ..common import current_customer_id, fetchone
from ..responses import ok

bp = Blueprint("school_dashboard", __name__, url_prefix="/api/dashboard")


@bp.get("/overview")
@require_login
def overview():
    cid = current_customer_id()
    profile = fetchone(
        "SELECT school_name, school_type, education_system, term_type FROM school_profile WHERE customer_id = %s",
        (cid,),
    ) or {}
    unread = 0
    try:
        row = fetchone(
            "SELECT COUNT(*) AS n FROM school_notice n "
            "WHERE n.customer_id = %s AND n.status = 'PUBLISHED' "
            "AND NOT EXISTS (SELECT 1 FROM school_notice_read r "
            "WHERE r.notice_id = n.id AND r.user_id = %s)",
            (cid, g.user["id"]),
        )
        unread = int(row["n"]) if row else 0
    except Exception:  # noqa: BLE001 - 表未建时首页仍可用
        pass
    today = 0
    try:
        row = fetchone(
            "SELECT COUNT(*) AS n FROM school_schedule s WHERE s.customer_id = %s "
            "AND s.status = 1 AND s.weekday = %s",
            (cid, date.today().isoweekday()),
        )
        today = int(row["n"]) if row else 0
    except Exception:  # noqa: BLE001
        pass
    return ok({
        "schoolName": profile.get("school_name", ""),
        "schoolType": profile.get("school_type") or "middle",
        "educationSystem": profile.get("education_system", 0),
        "termType": profile.get("term_type") or "semester",
        "unread": unread,
        "todaySchedules": today,
        "date": date.today().isoformat(),
    })
