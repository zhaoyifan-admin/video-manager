"""校园通知：受众表 ANY 命中 + exclude 排除，读取时惰性发布，无后台线程。"""
from datetime import datetime

from flask import Blueprint, g, request

from ..auth import require_login
from ..common import (
    current_customer_id, fetchall, fetchone, fields, org_subtree_ids, page_args,
    paginate, require_perm, serialize_row, student_ids_of_parent, transaction,
    user_org_ids, user_role_ids,
)
from ..responses import fail, ok

bp = Blueprint("school_notice", __name__, url_prefix="/api/notices")

NOTICE_FIELDS = ("title", "content_md", "category", "publish_at", "expire_at", "top_flag", "status")
TARGET_TYPES = {"ALL", "ORG", "ROLE", "USER"}
EDITABLE = {"DRAFT", "SCHEDULED"}


def _lazy_publish(cid):
    """定时发布：读取时条件 UPDATE 生效，未到时间的安排保持 SCHEDULED。"""
    with transaction() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE school_notice SET status='PUBLISHED' WHERE customer_id=%s "
                "AND status='SCHEDULED' AND publish_at IS NOT NULL AND publish_at <= NOW()",
                (cid,),
            )


def _viewer_context(cid, user_id):
    """受众判定上下文：本人 + 家长关联学生；组织取自身及子树。"""
    org_ids = set()
    for org_id in user_org_ids(cid, user_id):
        org_ids.update(org_subtree_ids(cid, org_id))
    return {
        "org_ids": sorted(org_ids),
        "role_ids": user_role_ids(user_id),
        "user_ids": sorted({int(user_id)} | set(student_ids_of_parent(cid, user_id))),
    }


def _audience_clause(cid, user_id, exclude=False):
    ctx = _viewer_context(cid, user_id)
    flag = 1 if exclude else 0
    sql = (
        "EXISTS (SELECT 1 FROM school_notice_audience a WHERE a.notice_id=n.id AND a.exclude_flag=%s "
        "AND (a.target_type='ALL'"
    )
    args = [flag]
    if ctx["org_ids"]:
        sql += " OR (a.target_type='ORG' AND a.target_id IN (" + ",".join(["%s"] * len(ctx["org_ids"])) + "))"
        args.extend(ctx["org_ids"])
    if ctx["role_ids"]:
        sql += " OR (a.target_type='ROLE' AND a.target_id IN (" + ",".join(["%s"] * len(ctx["role_ids"])) + "))"
        args.extend(ctx["role_ids"])
    if ctx["user_ids"]:
        sql += " OR (a.target_type='USER' AND a.target_id IN (" + ",".join(["%s"] * len(ctx["user_ids"])) + "))"
        args.extend(ctx["user_ids"])
    sql += "))"
    return sql, args


def _audience_rows(cid, payload):
    rows = payload.get("audience") or payload.get("audiences") or []
    if not isinstance(rows, list):
        return None
    normalized = []
    for row in rows:
        target_type = str((row or {}).get("targetType") or (row or {}).get("target_type") or "").upper()
        target_id = int((row or {}).get("targetId") or (row or {}).get("target_id") or 0)
        if target_type not in TARGET_TYPES:
            return None
        if target_type != "ALL" and not target_id:
            return None
        if target_type == "ORG" and not fetchone("SELECT id FROM school_org WHERE customer_id=%s AND id=%s", (cid, target_id)):
            return None
        if target_type == "USER" and not fetchone("SELECT id FROM users WHERE customer_id=%s AND id=%s", (cid, target_id)):
            return None
        if target_type == "ROLE" and not fetchone("SELECT id FROM sys_role WHERE id=%s", (target_id,)):
            return None
        normalized.append((target_type, target_id, int(bool((row or {}).get("excludeFlag") or (row or {}).get("exclude_flag")))))
    return normalized


def _save_audience(conn, notice_id, rows):
    with conn.cursor() as cur:
        cur.execute("DELETE FROM school_notice_audience WHERE notice_id=%s", (notice_id,))
        for target_type, target_id, exclude_flag in rows:
            cur.execute(
                "INSERT INTO school_notice_audience (notice_id, target_type, target_id, exclude_flag) VALUES (%s,%s,%s,%s)",
                (notice_id, target_type, target_id, exclude_flag),
            )


def _notice_with_audience(cid, notice_id):
    row = fetchone(
        "SELECT n.*, u.username AS publisher_name FROM school_notice n "
        "LEFT JOIN users u ON u.id=n.publisher_id WHERE n.customer_id=%s AND n.id=%s",
        (cid, notice_id),
    )
    if not row:
        return None
    result = serialize_row(row)
    result["audience"] = [serialize_row(item) for item in fetchall(
        "SELECT * FROM school_notice_audience WHERE notice_id=%s ORDER BY id", (notice_id,)
    )]
    return result


@bp.get("")
@require_login
@require_perm("school:notice:list")
def list_notices():
    cid = current_customer_id()
    page, size = page_args()
    sql = (
        "SELECT n.*, u.username AS publisher_name, "
        "(SELECT COUNT(*) FROM school_notice_read r WHERE r.notice_id=n.id) AS read_count "
        "FROM school_notice n LEFT JOIN users u ON u.id=n.publisher_id WHERE n.customer_id=%s"
    )
    args = [cid]
    status = request.args.get("status")
    if status:
        sql += " AND n.status=%s"
        args.append(status)
    keyword = (request.args.get("keyword") or "").strip()
    if keyword:
        sql += " AND n.title LIKE %s"
        args.append(f"%{keyword}%")
    category = (request.args.get("category") or "").strip()
    if category:
        sql += " AND n.category=%s"
        args.append(category)
    result = paginate(sql, args, page, size, "ORDER BY n.top_flag DESC, COALESCE(n.publish_at, n.created_at) DESC, n.id DESC")
    return ok(result)


@bp.post("")
@require_login
@require_perm("school:notice:create")
def create_notice():
    cid = current_customer_id()
    payload = request.get_json(silent=True) or {}
    data = fields(payload, NOTICE_FIELDS)
    title = str(data.get("title") or "").strip()
    if not title or not data.get("content_md"):
        return fail("标题与正文必填")
    audience = _audience_rows(cid, payload)
    if audience is None:
        return fail("受众配置不合法或包含非本校对象")
    status = str(data.get("status") or "DRAFT").upper()
    if status not in ("DRAFT", "PUBLISHED", "SCHEDULED"):
        return fail("通知状态不合法")
    if status == "PUBLISHED" and not data.get("publish_at"):
        data["publish_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with transaction() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO school_notice "
                "(customer_id, title, content_md, category, publisher_id, publish_at, expire_at, top_flag, status) "
                "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                (cid, title, data["content_md"], data.get("category") or "general", g.user["id"],
                 data.get("publish_at"), data.get("expire_at"), int(bool(data.get("top_flag"))), status),
            )
            notice_id = cur.lastrowid
            _save_audience(conn, notice_id, audience)
    return ok({"id": notice_id, "status": status})


@bp.get("/visible")
@require_login
def visible_notices():
    cid = current_customer_id()
    _lazy_publish(cid)
    page, size = page_args()
    include, include_args = _audience_clause(cid, g.user["id"], exclude=False)
    exclude, exclude_args = _audience_clause(cid, g.user["id"], exclude=True)
    sql = (
        "SELECT n.*, u.username AS publisher_name, "
        "(SELECT COUNT(*) FROM school_notice_read r WHERE r.notice_id=n.id) AS read_count, "
        "(SELECT COUNT(*) FROM school_notice_read r WHERE r.notice_id=n.id AND r.user_id=%s) AS is_read "
        "FROM school_notice n LEFT JOIN users u ON u.id=n.publisher_id "
        "WHERE n.customer_id=%s AND n.status='PUBLISHED' "
        "AND (n.publish_at IS NULL OR n.publish_at <= NOW()) "
        "AND (n.expire_at IS NULL OR n.expire_at > NOW()) AND " + include + " AND NOT " + exclude
    )
    args = [g.user["id"], cid] + include_args + exclude_args
    keyword = (request.args.get("keyword") or "").strip()
    if keyword:
        sql += " AND n.title LIKE %s"
        args.append(f"%{keyword}%")
    result = paginate(sql, args, page, size, "ORDER BY n.top_flag DESC, n.publish_at DESC, n.id DESC")
    for item in result["items"]:
        item["isRead"] = bool(item.get("is_read"))
    return ok(result)


@bp.get("/visible/unread-count")
@require_login
def unread_count():
    cid = current_customer_id()
    _lazy_publish(cid)
    include, include_args = _audience_clause(cid, g.user["id"], exclude=False)
    exclude, exclude_args = _audience_clause(cid, g.user["id"], exclude=True)
    row = fetchone(
        "SELECT COUNT(*) AS n FROM school_notice n WHERE n.customer_id=%s AND n.status='PUBLISHED' "
        "AND (n.publish_at IS NULL OR n.publish_at <= NOW()) "
        "AND (n.expire_at IS NULL OR n.expire_at > NOW()) "
        "AND NOT EXISTS (SELECT 1 FROM school_notice_read r WHERE r.notice_id=n.id AND r.user_id=%s) "
        "AND " + include + " AND NOT " + exclude,
        [cid, g.user["id"]] + include_args + exclude_args,
    )
    return ok({"count": int(row["n"]) if row else 0})


def _is_visible(cid, user_id, notice_id):
    include, include_args = _audience_clause(cid, user_id, exclude=False)
    exclude, exclude_args = _audience_clause(cid, user_id, exclude=True)
    return bool(fetchone(
        "SELECT n.id FROM school_notice n WHERE n.customer_id=%s AND n.id=%s AND n.status='PUBLISHED' "
        "AND (n.publish_at IS NULL OR n.publish_at <= NOW()) "
        "AND (n.expire_at IS NULL OR n.expire_at > NOW()) AND " + include + " AND NOT " + exclude,
        [cid, notice_id] + include_args + exclude_args,
    ))


def _mark_read(cid, user_id, notice_id):
    with transaction() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT IGNORE INTO school_notice_read (notice_id, user_id) VALUES (%s,%s)",
                (notice_id, user_id),
            )


@bp.get("/visible/<int:notice_id>")
@require_login
def visible_detail(notice_id):
    cid = current_customer_id()
    _lazy_publish(cid)
    if not _is_visible(cid, g.user["id"], notice_id):
        return fail("通知不存在或无权查看", 404)
    _mark_read(cid, g.user["id"], notice_id)
    return ok(_notice_with_audience(cid, notice_id))


@bp.post("/<int:notice_id>/read")
@require_login
def mark_read(notice_id):
    cid = current_customer_id()
    if not _is_visible(cid, g.user["id"], notice_id):
        return fail("通知不存在或无权查看", 404)
    _mark_read(cid, g.user["id"], notice_id)
    return ok({"id": notice_id, "read": True})


@bp.get("/<int:notice_id>")
@require_login
@require_perm("school:notice:list")
def get_notice(notice_id):
    result = _notice_with_audience(current_customer_id(), notice_id)
    return ok(result) if result else fail("通知不存在", 404)


@bp.put("/<int:notice_id>")
@require_login
@require_perm("school:notice:update")
def update_notice(notice_id):
    cid = current_customer_id()
    row = fetchone("SELECT * FROM school_notice WHERE customer_id=%s AND id=%s", (cid, notice_id))
    if not row:
        return fail("通知不存在", 404)
    if row["status"] not in EDITABLE:
        return fail("仅草稿或待发布通知可编辑")
    payload = request.get_json(silent=True) or {}
    data = fields(payload, NOTICE_FIELDS)
    audience = _audience_rows(cid, payload) if "audience" in payload or "audiences" in payload else None
    updates = [key for key in NOTICE_FIELDS if key in data]
    with transaction() as conn:
        with conn.cursor() as cur:
            if updates:
                cur.execute(
                    "UPDATE school_notice SET " + ", ".join(f"{key}=%s" for key in updates) + " WHERE id=%s AND customer_id=%s",
                    [data[key] for key in updates] + [notice_id, cid],
                )
            if audience is not None:
                _save_audience(conn, notice_id, audience)
    return ok(_notice_with_audience(cid, notice_id))


@bp.put("/<int:notice_id>/withdraw")
@require_login
@require_perm("school:notice:withdraw")
def withdraw_notice(notice_id):
    cid = current_customer_id()
    with transaction() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE school_notice SET status='WITHDRAWN', withdraw_at=NOW() "
                "WHERE customer_id=%s AND id=%s AND status IN ('PUBLISHED','SCHEDULED')",
                (cid, notice_id),
            )
    return ok({"id": notice_id})
