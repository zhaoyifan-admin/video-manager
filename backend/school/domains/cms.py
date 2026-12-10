"""D09 校园社区域：公告发布与回执、论坛话题与回复、举报处理。"""
from __future__ import annotations

from datetime import datetime

from flask import Blueprint, request

from ..auth import require_login
from ..core.governance import guard_write
from ..core.security import require_perm
from ..core.responses import fail, ok
from ..core.tenant import current_tenant, tenant_clause
from ..db import execute, query

bp = Blueprint("domain_cms", __name__)


@bp.get("/cms/overview")
@require_login
@require_perm("school:cms:notice:list")
def overview():
    """社区总览：公告数、话题数、回复数、今日活跃。"""
    where, params = tenant_clause()
    where_t, params_t = tenant_clause("t")
    stats = {
        "notices": query(f"SELECT COUNT(*) c FROM cms_notice WHERE {where}", params, one=True)["c"],
        "topics": query(f"SELECT COUNT(*) c FROM cms_topic WHERE {where}", params, one=True)["c"],
        "comments": query(f"SELECT COUNT(*) c FROM cms_comment WHERE {where}", params, one=True)["c"],
        "reports": query(
            f"SELECT COUNT(*) c FROM cms_report WHERE {where} AND status = 'PENDING'",
            params, one=True)["c"],
    }
    hot = query(
        f"SELECT t.id, t.title, t.reply_count, t.view_count, t.like_count, "
        f"u.username AS author_name, b.board_name "
        f"FROM cms_topic t "
        f"LEFT JOIN users u ON u.id = t.author_id "
        f"LEFT JOIN cms_board b ON b.id = t.board_id "
        f"WHERE {where_t} AND t.status = 'PUBLISHED' "
        f"ORDER BY t.is_top DESC, t.like_count DESC, t.reply_count DESC LIMIT 10", params_t)
    return ok({"stats": stats, "hotTopics": hot})


@bp.get("/cms/notices/mine")
@require_login  # 豁免读权限：个人发布列表，服务端按 publisher_id=本人过滤
def my_notices():
    """我的公告：按发布人过滤。"""
    ctx = current_tenant()
    where, params = tenant_clause()
    rows = query(
        f"SELECT id, notice_code, notice_title, notice_type, publish_scope, "
        f"publish_date, top_flag, view_count, read_count, status "
        f"FROM cms_notice WHERE {where} AND publisher_id = %s "
        f"ORDER BY publish_date DESC LIMIT 100", params + [ctx.user_id])
    return ok(rows)


@bp.post("/cms/notices/publish")
@require_login
@guard_write("cms_notice", "cms", ("notice",), "POST")
def publish_notice():
    """发布公告：写入公告主体并按范围展开定向对象。"""
    payload = request.get_json(silent=True) or {}
    title = payload.get("notice_title") or ""
    if not title:
        return fail("请填写公告标题")

    ctx = current_tenant()
    now = datetime.now()
    code = f"NT{now.strftime('%Y%m%d%H%M%S')}"
    scope = payload.get("publish_scope") or "ALL"

    data = {
        "notice_code": code,
        "notice_title": title,
        "notice_content": payload.get("notice_content"),
        "notice_type": payload.get("notice_type") or "NOTICE",
        "publish_scope": scope,
        "org_id_ref": int(payload.get("org_id_ref") or 0),
        "publisher_id": ctx.user_id,
        "publish_date": now,
        "top_flag": 1 if payload.get("top_flag") else 0,
        "need_read_confirm": 1 if payload.get("need_read_confirm") else 0,
        "attach_file_ids": payload.get("attach_file_ids") or "",
        "status": "PUBLISHED",
        "customer_id": ctx.customer_id,
        "campus_id": ctx.campus_id,
        "org_id": ctx.org_id,
        "create_by": ctx.user_id,
        "update_by": ctx.user_id,
        "del_flag": 0,
    }
    cols = ", ".join(f"`{k}`" for k in data)
    placeholders = ", ".join(["%s"] * len(data))
    result = execute(f"INSERT INTO cms_notice ({cols}) VALUES ({placeholders})",
                      list(data.values()))
    notice_id = result["lastrowid"]

    # 定向对象展开
    targets = payload.get("targets") or []
    for target in targets:
        execute(
            "INSERT INTO cms_notice_target (notice_id, target_type, target_id, target_name, "
            "customer_id, campus_id, org_id, create_by, update_by, del_flag) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, 0)",
            (notice_id, target.get("target_type") or "USER", int(target.get("target_id") or 0),
             target.get("target_name") or "", ctx.customer_id, ctx.campus_id, ctx.org_id,
             ctx.user_id, ctx.user_id))
    return ok({"id": notice_id, "noticeCode": code})


@bp.post("/cms/notices/<int:notice_id>/read")
@require_login  # 豁免写权限：个人阅读回执，服务端按 reader_id=本人写入
def read_notice(notice_id: int):
    """阅读回执：登记阅读记录，需要确认的公告同步标记确认。"""
    ctx = current_tenant()
    where, params = tenant_clause()
    notice = query(
        f"SELECT id, need_read_confirm FROM cms_notice WHERE {where} AND id = %s",
        params + [notice_id], one=True)
    if not notice:
        return fail("公告不存在", 404)

    exists = query(
        "SELECT id FROM cms_notice_read WHERE notice_id = %s AND reader_id = %s AND del_flag = 0",
        (notice_id, ctx.user_id), one=True)
    if exists:
        return ok({"id": notice_id, "read": True})

    execute(
        "INSERT INTO cms_notice_read (notice_id, reader_id, read_time, confirm_flag, "
        "customer_id, campus_id, org_id, create_by, update_by, del_flag) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, 0)",
        (notice_id, ctx.user_id, datetime.now(),
         1 if notice.get("need_read_confirm") else 0,
         ctx.customer_id, ctx.campus_id, ctx.org_id, ctx.user_id, ctx.user_id))
    execute("UPDATE cms_notice SET read_count = read_count + 1 WHERE id = %s", (notice_id,))
    return ok({"id": notice_id, "read": True})


@bp.get("/cms/topics/<int:topic_id>/detail")
@require_login
@require_perm("school:cms:topic:list")
def topic_detail(topic_id: int):
    """话题详情：正文 + 回复列表 + 当前用户点赞状态。"""
    ctx = current_tenant()
    where, params = tenant_clause("t")
    topic = query(
        f"SELECT t.*, u.username AS author_name, b.board_name FROM cms_topic t "
        f"LEFT JOIN users u ON u.id = t.author_id "
        f"LEFT JOIN cms_board b ON b.id = t.board_id "
        f"WHERE {where} AND t.id = %s", params + [topic_id], one=True)
    if not topic:
        return fail("话题不存在", 404)

    comments = query(
        f"SELECT c.id, c.content, c.like_count, c.create_time, c.parent_id, "
        f"u.username AS author_name, c.reply_user_id "
        f"FROM cms_comment c LEFT JOIN users u ON u.id = c.author_id "
        f"WHERE c.del_flag = 0 AND c.topic_id = %s ORDER BY c.id", (topic_id,))
    reacted = query(
        "SELECT id FROM cms_reaction WHERE target_type = 'TOPIC' AND target_id = %s "
        "AND user_id = %s AND reaction_type = 'LIKE' AND del_flag = 0",
        (topic_id, ctx.user_id), one=True)

    execute("UPDATE cms_topic SET view_count = view_count + 1 WHERE id = %s", (topic_id,))
    return ok({"topic": topic, "comments": comments, "liked": bool(reacted)})


@bp.post("/cms/topics/<int:topic_id>/comment")
@require_login
@guard_write("cms_comment", "cms", ("comment",), "POST")
def add_comment(topic_id: int):
    """发表回复。"""
    payload = request.get_json(silent=True) or {}
    content = (payload.get("content") or "").strip()
    if not content:
        return fail("回复内容不能为空")

    ctx = current_tenant()
    where, params = tenant_clause()
    topic = query(f"SELECT id FROM cms_topic WHERE {where} AND id = %s",
                  params + [topic_id], one=True)
    if not topic:
        return fail("话题不存在", 404)

    execute(
        "INSERT INTO cms_comment (topic_id, parent_id, content, author_id, reply_user_id, "
        "like_count, status, customer_id, campus_id, org_id, create_by, update_by, del_flag) "
        "VALUES (%s, %s, %s, %s, %s, 0, 'PUBLISHED', %s, %s, %s, %s, %s, 0)",
        (topic_id, int(payload.get("parent_id") or 0), content, ctx.user_id,
         int(payload.get("reply_user_id") or 0),
         ctx.customer_id, ctx.campus_id, ctx.org_id, ctx.user_id, ctx.user_id))
    execute(
        "UPDATE cms_topic SET reply_count = reply_count + 1, last_reply_time = %s WHERE id = %s",
        (datetime.now(), topic_id))
    return ok({"id": topic_id})


@bp.post("/cms/topics/<int:topic_id>/like")
@require_login
@guard_write("cms_reaction", "cms", ("topic",), "PUT")
def like_topic(topic_id: int):
    """点赞 / 取消点赞（幂等）。"""
    ctx = current_tenant()
    where, params = tenant_clause()
    topic = query(f"SELECT id FROM cms_topic WHERE {where} AND id = %s",
                  params + [topic_id], one=True)
    if not topic:
        return fail("话题不存在", 404)

    existing = query(
        "SELECT id FROM cms_reaction WHERE target_type = 'TOPIC' AND target_id = %s "
        "AND user_id = %s AND reaction_type = 'LIKE' AND del_flag = 0",
        (topic_id, ctx.user_id), one=True)
    if existing:
        execute("UPDATE cms_reaction SET del_flag = 1, update_by = %s WHERE id = %s",
                (ctx.user_id, existing["id"]))
        execute("UPDATE cms_topic SET like_count = IF(like_count > 0, like_count - 1, 0) "
                "WHERE id = %s", (topic_id,))
        return ok({"id": topic_id, "liked": False})

    execute(
        "INSERT INTO cms_reaction (target_type, target_id, user_id, reaction_type, "
        "customer_id, campus_id, org_id, create_by, update_by, del_flag) "
        "VALUES ('TOPIC', %s, %s, 'LIKE', %s, %s, %s, %s, %s, 0)",
        (topic_id, ctx.user_id, ctx.customer_id, ctx.campus_id, ctx.org_id,
         ctx.user_id, ctx.user_id))
    execute("UPDATE cms_topic SET like_count = like_count + 1 WHERE id = %s", (topic_id,))
    return ok({"id": topic_id, "liked": True})
