"""数据决策：校长驾驶舱 / 教学质量 / 预警看板 / 报表汇总。

全部为只读聚合查询，强制 customer_id 隔离；按 school_type 与功能开关切换
「升学（中学）/ 就业（大学）」指标口径。所有子查询容错，缺表时返回 0。
"""
from flask import Blueprint, g

from ..auth import require_login
from ..common import (
    current_customer_id, feature_enabled, fetchall, fetchone, school_type, serialize_row,
)
from ..responses import ok

bp = Blueprint("school_analytics", __name__, url_prefix="/api/analytics")


def _count(sql, args):
    try:
        row = fetchone(sql, args)
        return int(row["n"]) if row else 0
    except Exception:  # noqa: BLE001 - 表未建或列缺失时降级为 0
        return 0


@bp.get("/overview")
@require_login
def overview():
    cid = current_customer_id()
    stype = school_type(cid)
    students = _count("SELECT COUNT(*) AS n FROM users WHERE customer_id=%s", (cid,))
    teachers = _count(
        "SELECT COUNT(DISTINCT user_id) AS n FROM school_org_member WHERE customer_id=%s "
        "AND member_type='TEACHER' AND status=1", (cid,),
    )
    open_alerts = _count(
        "SELECT COUNT(*) AS n FROM school_alert WHERE customer_id=%s AND stream_status='OPEN'", (cid,)
    )
    pending_approvals = _count(
        "SELECT COUNT(*) AS n FROM school_approval WHERE customer_id=%s AND stream_status='SUBMITTED'", (cid,)
    )
    unread_notices = _count(
        "SELECT COUNT(*) AS n FROM school_notice n WHERE n.customer_id=%s AND n.status='PUBLISHED' "
        "AND NOT EXISTS (SELECT 1 FROM school_notice_read r WHERE r.notice_id=n.id AND r.user_id=%s)",
        (cid, g.user["id"]),
    )
    result = {
        "schoolType": stype, "students": students, "teachers": teachers,
        "openAlerts": open_alerts, "pendingApprovals": pending_approvals,
        "unreadNotices": unread_notices,
    }
    if feature_enabled(cid, "analytics.employment"):
        result["focusMetric"] = "employment"
        result["focusLabel"] = "就业率"
        result["focusValue"] = _count(
            "SELECT COUNT(*) AS n FROM school_growth_record WHERE customer_id=%s AND record_type='EMPLOYMENT'", (cid,)
        )
    else:
        result["focusMetric"] = "exam"
        result["focusLabel"] = "升学人数"
        result["focusValue"] = _count(
            "SELECT COUNT(*) AS n FROM school_growth_record WHERE customer_id=%s AND record_type='ADMISSION'", (cid,)
        )
    return ok(result)


@bp.get("/score-trend")
@require_login
def score_trend():
    cid = current_customer_id()
    try:
        rows = fetchall(
            "SELECT course_id, AVG(score) AS avg_score, COUNT(*) AS sample_count "
            "FROM school_score WHERE customer_id=%s AND stream_status='APPROVED' AND score IS NOT NULL "
            "GROUP BY course_id ORDER BY avg_score DESC LIMIT 20", (cid,),
        )
        items = []
        for row in rows:
            row = dict(row)
            course = fetchone("SELECT course_name FROM school_course WHERE id=%s AND customer_id=%s",
                              (row["course_id"], cid))
            row["courseName"] = (course or {}).get("course_name") or f"课程{row['course_id']}"
            items.append(serialize_row(row))
        return ok({"items": items})
    except Exception:  # noqa: BLE001
        return ok({"items": []})


@bp.get("/alerts")
@require_login
def alert_board():
    cid = current_customer_id()
    try:
        rows = fetchall(
            "SELECT a.alert_type, a.alert_level, COUNT(*) AS n, "
            "COUNT(IF(a.stream_status='OPEN',1,NULL)) AS open_count "
            "FROM school_alert a WHERE a.customer_id=%s "
            "GROUP BY a.alert_type, a.alert_level ORDER BY n DESC", (cid,),
        )
        return ok({"items": [serialize_row(row) for row in rows]})
    except Exception:  # noqa: BLE001
        return ok({"items": []})
