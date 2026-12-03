"""章程通告：版本化 + 生效期，同一章程最多一个 ACTIVE（同事务原子切换）。"""
from flask import Blueprint, g, request

from ..auth import require_login
from ..common import (
    current_customer_id, fetchall, fetchone, fields, json_dump, org_subtree_ids,
    page_args, paginate, require_perm, serialize_row, transaction, user_org_ids,
)
from ..responses import fail, ok

bp = Blueprint("school_regulation", __name__, url_prefix="/api/regulations")

REG_FIELDS = ("title", "category", "org_id", "status")
VERSION_FIELDS = ("version_no", "content_md", "attachment_json", "effective_from", "effective_to", "change_note")


def _visible_org_ids(cid):
    ids = {0}
    for org_id in user_org_ids(cid, g.user["id"]):
        ids.update(org_subtree_ids(cid, org_id))
    return sorted(ids)


def _switch_version(conn, regulation_id, new_version_id, effective_from):
    """旧 ACTIVE 归档 + effective_to 回填 + 新版本 ACTIVE + current_version 更新。"""
    with conn.cursor() as cur:
        cur.execute(
            "UPDATE school_regulation_version SET status='ARCHIVED', "
            "effective_to = DATE_SUB(%s, INTERVAL 1 DAY) "
            "WHERE regulation_id=%s AND status='ACTIVE' AND id<>%s",
            (effective_from, regulation_id, new_version_id),
        )
        cur.execute(
            "UPDATE school_regulation_version SET status='ACTIVE' WHERE id=%s",
            (new_version_id,),
        )
        cur.execute(
            "UPDATE school_regulation SET current_version=%s WHERE id=%s",
            (new_version_id, regulation_id),
        )


def _insert_version(conn, regulation_id, data, created_by, status="ACTIVE"):
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO school_regulation_version "
            "(regulation_id, version_no, content_md, attachment_json, effective_from, effective_to, "
            "change_note, status, created_by) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)",
            (regulation_id, data.get("version_no"), data.get("content_md"),
             json_dump(data.get("attachment_json")), data.get("effective_from"),
             data.get("effective_to"), data.get("change_note") or "", status, created_by),
        )
        return cur.lastrowid


@bp.get("")
@require_login
@require_perm("school:regulation:list")
def list_regulations():
    cid = current_customer_id()
    page, size = page_args()
    sql = (
        "SELECT r.*, v.version_no, v.effective_from FROM school_regulation r "
        "LEFT JOIN school_regulation_version v ON v.id=r.current_version WHERE r.customer_id=%s"
    )
    args = [cid]
    category = (request.args.get("category") or "").strip()
    if category:
        sql += " AND r.category=%s"
        args.append(category)
    keyword = (request.args.get("keyword") or "").strip()
    if keyword:
        sql += " AND r.title LIKE %s"
        args.append(f"%{keyword}%")
    return ok(paginate(sql, args, page, size, "ORDER BY r.id DESC"))


@bp.post("")
@require_login
@require_perm("school:regulation:create")
def create_regulation():
    cid = current_customer_id()
    payload = request.get_json(silent=True) or {}
    reg = fields(payload, REG_FIELDS)
    version = fields(payload, VERSION_FIELDS)
    if not reg.get("title") or not reg.get("category"):
        return fail("标题与分类必填")
    if not version.get("version_no") or not version.get("content_md") or not version.get("effective_from"):
        return fail("首版本的版本号、正文与生效日期必填")
    org_id = int(reg.get("org_id") or 0)
    if org_id and not fetchone("SELECT id FROM school_org WHERE customer_id=%s AND id=%s", (cid, org_id)):
        return fail("适用组织不存在")
    with transaction() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO school_regulation (customer_id, title, category, org_id, status) VALUES (%s,%s,%s,%s,%s)",
                (cid, reg["title"], reg["category"], org_id, int(reg.get("status", 1))),
            )
            regulation_id = cur.lastrowid
            version_id = _insert_version(conn, regulation_id, version, g.user["id"])
            _switch_version(conn, regulation_id, version_id, version["effective_from"])
    return ok({"id": regulation_id, "versionId": version_id})


@bp.get("/<int:regulation_id>")
@require_login
@require_perm("school:regulation:list")
def get_regulation(regulation_id):
    cid = current_customer_id()
    row = fetchone("SELECT * FROM school_regulation WHERE customer_id=%s AND id=%s", (cid, regulation_id))
    if not row:
        return fail("章程不存在", 404)
    result = serialize_row(row)
    result["versions"] = [serialize_row(item) for item in fetchall(
        "SELECT * FROM school_regulation_version WHERE regulation_id=%s ORDER BY effective_from DESC, id DESC",
        (regulation_id,),
    )]
    return ok(result)


@bp.post("/<int:regulation_id>/versions")
@require_login
@require_perm("school:regulation:version")
def add_version(regulation_id):
    cid = current_customer_id()
    row = fetchone("SELECT * FROM school_regulation WHERE customer_id=%s AND id=%s", (cid, regulation_id))
    if not row:
        return fail("章程不存在", 404)
    version = fields(request.get_json(silent=True) or {}, VERSION_FIELDS)
    if not version.get("version_no") or not version.get("content_md") or not version.get("effective_from"):
        return fail("版本号、正文与生效日期必填")
    with transaction() as conn:
        version_id = _insert_version(conn, regulation_id, version, g.user["id"])
        _switch_version(conn, regulation_id, version_id, version["effective_from"])
    return ok({"id": version_id})


@bp.get("/<int:regulation_id>/versions/<int:version_id>")
@require_login
@require_perm("school:regulation:list")
def get_version(regulation_id, version_id):
    cid = current_customer_id()
    row = fetchone(
        "SELECT v.* FROM school_regulation_version v JOIN school_regulation r ON r.id=v.regulation_id "
        "WHERE r.customer_id=%s AND r.id=%s AND v.id=%s",
        (cid, regulation_id, version_id),
    )
    return ok(serialize_row(row)) if row else fail("版本不存在", 404)


@bp.get("/visible")
@require_login
def visible_regulations():
    cid = current_customer_id()
    org_ids = _visible_org_ids(cid)
    marks = ",".join(["%s"] * len(org_ids))
    page, size = page_args()
    sql = (
        "SELECT r.*, v.version_no, v.effective_from, v.effective_to FROM school_regulation r "
        "JOIN school_regulation_version v ON v.id=r.current_version "
        "WHERE r.customer_id=%s AND r.status=1 AND (r.org_id=0 OR r.org_id IN (" + marks + ")) "
        "AND v.status='ACTIVE' AND v.effective_from <= CURDATE() "
        "AND (v.effective_to IS NULL OR v.effective_to > CURDATE())"
    )
    args = [cid] + org_ids
    keyword = (request.args.get("keyword") or "").strip()
    if keyword:
        sql += " AND r.title LIKE %s"
        args.append(f"%{keyword}%")
    return ok(paginate(sql, args, page, size, "ORDER BY r.id DESC"))


@bp.get("/visible/<int:regulation_id>")
@require_login
def visible_regulation(regulation_id):
    cid = current_customer_id()
    org_ids = _visible_org_ids(cid)
    marks = ",".join(["%s"] * len(org_ids))
    row = fetchone(
        "SELECT v.* FROM school_regulation r JOIN school_regulation_version v ON v.id=r.current_version "
        "WHERE r.customer_id=%s AND r.id=%s AND r.status=1 AND (r.org_id=0 OR r.org_id IN (" + marks + ")) "
        "AND v.status='ACTIVE' AND v.effective_from <= CURDATE() "
        "AND (v.effective_to IS NULL OR v.effective_to > CURDATE())",
        [cid, regulation_id] + org_ids,
    )
    return ok(serialize_row(row)) if row else fail("章程不存在或未生效", 404)
