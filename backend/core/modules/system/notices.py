"""P2 通知公告：管理端 CRUD / 发布 / 撤回，用户端已读回执与未读数。

可见性统一由状态 + 时间决定：状态 PUBLISHED、publish_at 已到、且未被撤回。
定时发布采用惰性发布（查询时把到点的 SCHEDULED 转为 PUBLISHED），
单进程/多进程都幂等，无需后台线程；撤回只改状态，不清空已读回执。

归属隔离：公告按 customer_id + sub_code 切片；管理端一律按本客户切片
（平台超管也不例外，不跨客户管理，sub_code 不限制），用户端按本客户 + 本系统。
状态机在后端强校验：草稿不可撤回、已撤回不可编辑/再发布、重复发布清空已读回执。
"""
import json
import queue
from datetime import datetime

from flask import Blueprint, Response, g, request

import db
from auth import require_login
from core import notify
from responses import fail, ok
from core.customer_context import (
    customer_id_of,
    is_platform_customer,
    sub_code_from_request,
)
from core.security import require_perm
from core.subsystem_code import normalize as normalize_sub_code
from .support import page_args

bp = Blueprint("system_notices", __name__)

NOTICE_TYPES = ("NOTICE", "ANNOUNCEMENT")
STATUSES = ("DRAFT", "SCHEDULED", "PUBLISHED", "WITHDRAWN")
MANAGEABLE_STATUSES = ("DRAFT", "SCHEDULED", "PUBLISHED")
VISIBLE_SQL = (
    "n.status = 'PUBLISHED' AND (n.publish_at IS NULL OR n.publish_at <= NOW()) "
    "AND (n.withdraw_at IS NULL OR n.withdraw_at > NOW())"
)


def _datetime(value):
    """兼容 datetime-local（YYYY-MM-DDTHH:mm）与 MySQL DATETIME 字符串。"""
    text = str(value or "").strip()
    if not text or text.lower() in ("null", "none"):
        return None
    text = text.replace("T", " ")
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
        try:
            return datetime.strptime(text, fmt).strftime("%Y-%m-%d %H:%M:%S")
        except ValueError:
            continue
    raise ValueError("时间格式应为 YYYY-MM-DD HH:mm 或 YYYY-MM-DD HH:mm:ss")


def _lazy_publish():
    """到点的定时公告在任意读取入口自动转正式发布，条件更新天然幂等。

    转发布的同时向在线用户推送 new 事件（先查后改：幂等由 WHERE 条件保证，
    重复触发时第二次查不到到期行即无推送）。"""
    due = db.query(
        "SELECT id, title, notice_type, customer_id, sub_code FROM sys_notice "
        "WHERE status = 'SCHEDULED' AND publish_at IS NOT NULL AND publish_at <= NOW()"
    )
    if not due:
        return
    db.execute(
        "UPDATE sys_notice SET status = 'PUBLISHED' "
        "WHERE status = 'SCHEDULED' AND publish_at IS NOT NULL AND publish_at <= NOW()"
    )
    for row in due:
        notify.publish_notice(row)


def _scope():
    """管理端公告归属：一律按本客户切片，平台超管也不例外（不跨客户管理）。"""
    return customer_id_of(g.user), None


def _user_scope():
    """用户侧入口（通知中心/未读数/已读回执）一律按本客户 + 本系统切片，
    平台超管也不例外——逐客户下发的通知（如版本更新广播）每个客户一条，
    超管若不限制会把所有客户的副本重复展示。"""
    return customer_id_of(g.user), normalize_sub_code(sub_code_from_request(request))


def _user_visible_clause(cid, sub, alias="n"):
    """用户侧可见范围：本客户副本（本系统或全局空串）+ 平台发布的全局公告。

    平台客户（customer_id=1）发布的公告 sub_code 落 ''，不按系统隔离、全端可见；
    逐客户下发的副本（具体 sub_code，如版本广播）只归本客户，避免跨客户重复。"""
    return (
        f" AND (({alias}.customer_id = %s AND ({alias}.sub_code = %s "
        f"OR {alias}.sub_code = '' OR {alias}.sub_code IS NULL)) "
        f"OR ({alias}.customer_id = 1 AND ({alias}.sub_code = '' OR {alias}.sub_code IS NULL)))",
        [cid, sub],
    )


def _scope_clause(scope, alias="n"):
    """生成归属过滤片段；参数化，避免字符串拼值。sub_code 为 None 时不按系统过滤。"""
    if not scope:
        return "", []
    customer_id, sub_code = scope
    if not sub_code:
        return f" AND {alias}.customer_id = %s", [customer_id]
    return (
        f" AND {alias}.customer_id = %s AND {alias}.sub_code = %s",
        [customer_id, sub_code],
    )


def _row(row):
    return {
        "id": row["id"], "title": row["title"], "contentMd": row["content_md"] or "",
        "noticeType": row["notice_type"], "publishAt": row["publish_at"],
        "withdrawAt": row["withdraw_at"], "status": row["status"],
        "publisherName": row.get("publisher_name") or "",
        "readCount": row.get("read_count", 0),
    }


def _get_notice(notice_id):
    row = db.query("SELECT * FROM sys_notice WHERE id = %s", (notice_id,), one=True)
    if not row:
        return None
    cid, _sub = _scope()
    if int(row.get("customer_id") or 0) != cid:
        return None
    return row


def _normalize_time(value):
    """DB 返回 datetime，请求传入字符串；统一为可比较的 'YYYY-MM-DD HH:mm:ss'。"""
    if not value:
        return None
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d %H:%M:%S")
    return str(value)


def _validate_time_range(publish_at, withdraw_at):
    """撤回时间必须晚于发布时间，且不能已过期，否则公告可见窗口为空。"""
    publish_at = _normalize_time(publish_at)
    withdraw_at = _normalize_time(withdraw_at)
    if withdraw_at and publish_at and withdraw_at <= publish_at:
        return "撤回时间必须晚于发布时间"
    if withdraw_at and withdraw_at <= datetime.now().strftime("%Y-%m-%d %H:%M:%S"):
        return "撤回时间必须晚于当前时间"
    return ""


# ---------------- 管理端 ----------------

@bp.get("/notices")
@require_login
@require_perm("system:notice:list")
def list_notices():
    _lazy_publish()
    page, size = page_args()
    keyword = (request.args.get("keyword") or "").strip()
    notice_type = (request.args.get("noticeType") or "").strip()
    status = (request.args.get("status") or "").strip()
    where, args = [], []
    if keyword:
        where.append("n.title LIKE %s")
        args.append(f"%{keyword}%")
    if notice_type in NOTICE_TYPES:
        where.append("n.notice_type = %s")
        args.append(notice_type)
    if status in STATUSES:
        where.append("n.status = %s")
        args.append(status)
    scope_sql, scope_args = _scope_clause(_scope())
    # scope_sql 恒非空（_scope 恒有客户切片），必须并入条件列表统一拼接；
    # 直接在 join 结果后追加会在 where 为空时产生「WHERE AND col = %s」语法错误。
    conditions = list(where)
    if scope_sql:
        conditions.append(scope_sql.strip()[4:].strip())
    clause = ("WHERE " + " AND ".join(conditions)) if conditions else ""
    total = db.query(f"SELECT COUNT(*) c FROM sys_notice n {clause}", args + scope_args, one=True)["c"]
    rows = db.query(
        "SELECT n.*, u.username publisher_name, "
        "(SELECT COUNT(*) FROM sys_notice_receipt r WHERE r.notice_id = n.id) read_count "
        f"FROM sys_notice n LEFT JOIN users u ON u.id = n.publisher_id {clause} "
        "ORDER BY COALESCE(n.publish_at, n.created_at) DESC, n.id DESC "
        "LIMIT %s OFFSET %s",
        args + scope_args + [size, (page - 1) * size],
    )
    return ok({"items": [_row(row) for row in rows], "total": total,
               "page": page, "pageSize": size})


@bp.post("/notices")
@require_login
@require_perm("system:notice:create")
def create_notice():
    data = request.get_json(silent=True) or {}
    title = str(data.get("title") or "").strip()
    content = str(data.get("contentMd") or "").strip()
    notice_type = str(data.get("noticeType") or "NOTICE").strip()
    if not title or not content:
        return fail("标题与正文不能为空")
    if notice_type not in NOTICE_TYPES:
        return fail("公告类型不合法")
    try:
        publish_at = _datetime(data.get("publishAt"))
        withdraw_at = _datetime(data.get("withdrawAt"))
    except ValueError as exc:
        return fail(str(exc))
    status = str(data.get("status") or "DRAFT").strip()
    # 已撤回状态不可直接创建：只能由 withdraw 动作进入，避免绕过状态机。
    if status not in MANAGEABLE_STATUSES:
        return fail("公告状态不合法")
    if status == "SCHEDULED" and not publish_at:
        return fail("定时发布必须指定发布时间")
    if status == "PUBLISHED":
        publish_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    error = _validate_time_range(publish_at, withdraw_at)
    if error:
        return fail(error)
    customer_id = customer_id_of(g.user)
    if is_platform_customer(customer_id):
        # 平台侧发布不按系统隔离：sub_code 落空串（全局），各客户各系统均可见
        sub_code = ""
    else:
        sub_code = normalize_sub_code(sub_code_from_request(request))
    result = db.execute(
        "INSERT INTO sys_notice (title, content_md, notice_type, publish_at, withdraw_at, "
        "publisher_id, status, customer_id, sub_code) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
        (title, content, notice_type, publish_at, withdraw_at,
         g.user["id"], status, customer_id, sub_code),
    )
    notice_id = result["lastrowid"]
    if status == "PUBLISHED":
        row = db.query(
            "SELECT id, title, notice_type, customer_id, sub_code FROM sys_notice WHERE id = %s",
            (notice_id,), one=True,
        )
        notify.publish_notice(row)
    return ok({"id": notice_id})


@bp.put("/notices/<int:notice_id>")
@require_login
@require_perm("system:notice:update")
def update_notice(notice_id):
    data = request.get_json(silent=True) or {}
    existing = _get_notice(notice_id)
    if not existing:
        return fail("公告不存在", 404)
    if existing["status"] == "WITHDRAWN":
        return fail("已撤回的公告不可编辑")
    title = str(data.get("title") or existing["title"]).strip()
    content = str(data.get("contentMd") or existing["content_md"]).strip()
    notice_type = str(data.get("noticeType") or existing["notice_type"]).strip()
    if not title or not content or notice_type not in NOTICE_TYPES:
        return fail("标题、正文或公告类型不合法")
    try:
        publish_at = _datetime(data.get("publishAt", existing["publish_at"]))
        withdraw_at = _datetime(data.get("withdrawAt", existing["withdraw_at"]))
    except ValueError as exc:
        return fail(str(exc))
    if existing["status"] == "SCHEDULED" and not publish_at:
        return fail("定时发布必须保留发布时间")
    # 已发布公告的发布时间不能改到未来，否则管理端可见、用户端不可见。
    if (existing["status"] == "PUBLISHED" and publish_at
            and publish_at > datetime.now().strftime("%Y-%m-%d %H:%M:%S")):
        return fail("已发布公告的发布时间不能晚于当前时间")
    error = _validate_time_range(publish_at, withdraw_at)
    if error:
        return fail(error)
    db.execute(
        "UPDATE sys_notice SET title = %s, content_md = %s, notice_type = %s, "
        "publish_at = %s, withdraw_at = %s WHERE id = %s",
        (title, content, notice_type, publish_at, withdraw_at, notice_id),
    )
    return ok({"id": notice_id})


@bp.delete("/notices/<int:notice_id>")
@require_login
@require_perm("system:notice:delete")
def delete_notice(notice_id):
    if not _get_notice(notice_id):
        return fail("公告不存在", 404)
    db.execute("DELETE FROM sys_notice WHERE id = %s", (notice_id,))
    return ok({"id": notice_id})


@bp.post("/notices/<int:notice_id>/publish")
@require_login
@require_perm("system:notice:publish")
def publish_notice(notice_id):
    existing = _get_notice(notice_id)
    if not existing:
        return fail("公告不存在", 404)
    if existing["status"] == "PUBLISHED":
        return fail("公告已发布")
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    # 发布动作会清空 withdraw_at；只有 DRAFT/SCHEDULED 上手工设置的"未来自动撤回"
    # 才需要校验，已撤回态的 withdraw_at 是历史值，不应阻断再发布。
    if (existing["status"] != "WITHDRAWN"
            and _validate_time_range(now, existing["withdraw_at"])):
        return fail("撤回时间不能早于当前时间，请先修改或清除")
    # 撤回后再发布视为新公告：清空历史回执，用户端重新提示未读。
    db.execute("DELETE FROM sys_notice_receipt WHERE notice_id = %s", (notice_id,))
    db.execute(
        "UPDATE sys_notice SET status = 'PUBLISHED', publish_at = %s, withdraw_at = NULL "
        "WHERE id = %s",
        (now, notice_id),
    )
    row = db.query(
        "SELECT id, title, notice_type, customer_id, sub_code FROM sys_notice WHERE id = %s",
        (notice_id,), one=True,
    )
    notify.publish_notice(row)
    return ok({"id": notice_id, "status": "PUBLISHED"})


@bp.post("/notices/<int:notice_id>/withdraw")
@require_login
@require_perm("system:notice:withdraw")
def withdraw_notice(notice_id):
    existing = _get_notice(notice_id)
    if not existing:
        return fail("公告不存在", 404)
    if existing["status"] == "WITHDRAWN":
        return fail("公告已撤回")
    if existing["status"] == "DRAFT":
        return fail("草稿无需撤回，可直接删除")
    db.execute(
        "UPDATE sys_notice SET status = 'WITHDRAWN', withdraw_at = NOW() WHERE id = %s",
        (notice_id,),
    )
    return ok({"id": notice_id, "status": "WITHDRAWN"})


# ---------------- 用户端 ----------------
# 用户端消费接口（我的通知 / 未读数 / 标记已读）只做登录校验，不挂 system:notice:read
# 页面码：通知是下发给用户的消费数据，可见性由 VISIBLE_SQL（已发布 + 范围）控制；
# 顶栏铃铛对全部登录用户存在，未分配通知中心菜单的用户也需拉取未读数。
# system:notice:read 是通知中心页面码，只管页面路由可达；管理侧接口（下方 list 等）
# 才挂页面码。

@bp.get("/notices/mine")
@require_login
def my_notices():
    _lazy_publish()
    page, size = page_args()
    user_id = g.user["id"]
    scope_sql, scope_args = _user_visible_clause(*_user_scope())
    total = db.query(
        f"SELECT COUNT(*) c FROM sys_notice n WHERE {VISIBLE_SQL}{scope_sql}",
        scope_args, one=True,
    )["c"]
    rows = db.query(
        "SELECT n.*, u.username publisher_name, "
        "CASE WHEN r.read_at IS NULL THEN 0 ELSE 1 END AS read_flag "
        "FROM sys_notice n LEFT JOIN users u ON u.id = n.publisher_id "
        "LEFT JOIN sys_notice_receipt r ON r.notice_id = n.id AND r.user_id = %s "
        f"WHERE {VISIBLE_SQL}{scope_sql} ORDER BY n.publish_at DESC, n.id DESC LIMIT %s OFFSET %s",
        [user_id] + scope_args + [size, (page - 1) * size],
    )
    items = [{**_row(row), "read": bool(row["read_flag"])} for row in rows]
    return ok({"items": items, "total": total, "page": page, "pageSize": size})


@bp.get("/notices/unread-count")
@require_login
def unread_count():
    _lazy_publish()
    scope_sql, scope_args = _user_visible_clause(*_user_scope())
    row = db.query(
        "SELECT COUNT(*) c FROM sys_notice n "
        "LEFT JOIN sys_notice_receipt r ON r.notice_id = n.id AND r.user_id = %s "
        f"WHERE {VISIBLE_SQL}{scope_sql} AND r.read_at IS NULL",
        [g.user["id"]] + scope_args, one=True,
    )
    return ok({"count": row["c"]})


@bp.post("/notices/<int:notice_id>/read")
@require_login
def mark_read(notice_id):
    _lazy_publish()
    scope_sql, scope_args = _user_visible_clause(*_user_scope())
    visible = db.query(
        f"SELECT n.id FROM sys_notice n WHERE n.id = %s AND {VISIBLE_SQL}{scope_sql}",
        [notice_id] + scope_args, one=True,
    )
    if not visible:
        return fail("公告不存在或已撤回", 404)
    db.execute(
        "INSERT INTO sys_notice_receipt (notice_id, user_id, read_at) VALUES (%s, %s, NOW()) "
        "ON DUPLICATE KEY UPDATE read_at = read_at",
        (notice_id, g.user["id"]),
    )
    return ok({"id": notice_id, "read": True})


@bp.get("/notices/stream")
@require_login
def notice_stream():
    """SSE 实时推送：连接建立即推未读快照，此后公告发布/定时到点实时推 new 事件。

    认证走签名 cookie 会话（同源 EventSource 自动携带）；20s 心跳注释行防代理
    断连；断线由浏览器 EventSource 自动重连，重连后的快照补齐离线积压未读。
    注意：本端点为长连接，须在 threaded=True 的服务模式下运行（app.py 已配置）。
    """
    _lazy_publish()
    cid, sub = _user_scope()
    q = notify.subscribe(g.user["id"], cid, sub)
    scope_sql, scope_args = _user_visible_clause(cid, sub)
    row = db.query(
        "SELECT COUNT(*) c FROM sys_notice n "
        "LEFT JOIN sys_notice_receipt r ON r.notice_id = n.id AND r.user_id = %s "
        f"WHERE {VISIBLE_SQL}{scope_sql} AND r.read_at IS NULL",
        [g.user["id"]] + scope_args, one=True,
    )
    snapshot = f"event: snapshot\ndata: {json.dumps({'count': row['c']}, ensure_ascii=False)}\n\n"

    def generate():
        try:
            yield snapshot
            while True:
                try:
                    yield q.get(timeout=20)
                except queue.Empty:
                    yield ": ping\n\n"
        finally:
            notify.unsubscribe(q)

    resp = Response(generate(), mimetype="text/event-stream")
    resp.headers["Cache-Control"] = "no-cache"
    resp.headers["X-Accel-Buffering"] = "no"
    return resp
