"""行政审批流：公文流转与通用审批共用状态机。

状态机：DRAFT → SUBMITTED → APPROVED / REJECTED；公文在 APPROVED 后可 ARCHIVED。
写操作强校验状态迁移合法性，非法迁移返回 409，不接受前端直接指定 stream_status。
"""
from flask import Blueprint, g, request

from core.rbac import load_identity

from ..auth import require_login
from ..common import (
    current_customer_id, fetchone, fields, json_dump, json_load, page_args,
    paginate, require_perm, serialize_row, to_int, transaction,
)
from ..responses import conflict, fail, ok

bp = Blueprint("school_workflow", __name__, url_prefix="/api/workflow")

# kind -> 配置
KINDS = {
    "document": {
        "table": "school_document", "label": "公文", "perm": "school:office",
        "fields": ("doc_no", "title", "doc_type", "content_md", "drafter_id", "remark"),
        "required": ("title",), "search": ("title", "doc_no"),
        "allow_archive": True,
    },
    "approval": {
        "table": "school_approval", "label": "审批", "perm": "school:office",
        "fields": ("approval_type", "title", "reason", "payload_json", "applicant_id"),
        "required": ("title", "approval_type"), "search": ("title",),
        "allow_archive": False,
    },
}
TRANSITIONS = {
    "DRAFT": {"submit"},
    "SUBMITTED": {"approve", "reject"},
    "REJECTED": {"submit"},
    "APPROVED": {"archive"},
    "ARCHIVED": set(),
}
ACTION_TARGET = {
    "submit": "SUBMITTED", "approve": "APPROVED", "reject": "REJECTED", "archive": "ARCHIVED",
}


def _config(kind):
    config = KINDS.get(kind)
    return (config, None) if config else (None, fail(f"未知审批类型：{kind}", 404))


@bp.get("/<kind>")
@require_login
def list_items(kind):
    config, error = _config(kind)
    if error:
        return error
    cid = current_customer_id()
    page, size = page_args()
    sql = f"SELECT * FROM {config['table']} WHERE customer_id=%s"
    args = [cid]
    keyword = (request.args.get("keyword") or "").strip()
    if keyword and config["search"]:
        sql += " AND (" + " OR ".join(f"{field} LIKE %s" for field in config["search"]) + ")"
        args.extend([f"%{keyword}%"] * len(config["search"]))
    if request.args.get("streamStatus"):
        sql += " AND stream_status=%s"
        args.append(request.args.get("streamStatus"))
    return ok(paginate(sql, args, page, size, "ORDER BY id DESC"))


@bp.post("/<kind>")
@require_login
@require_perm("school:office:submit")
def create_item(kind):
    config, error = _config(kind)
    if error:
        return error
    cid = current_customer_id()
    body = request.get_json(silent=True) or {}
    data = fields(body, config["fields"])
    for key in config["required"]:
        if not data.get(key):
            return fail(f"请填写{key}")
    submit = to_int(body.get("submit")) == 1
    status = "SUBMITTED" if submit else "DRAFT"
    if "payload_json" in data:
        data["payload_json"] = json_dump(data["payload_json"])
    columns = ["customer_id"] + list(data.keys()) + ["stream_status"]
    values = [cid] + [data[key] for key in data] + [status]
    with transaction() as conn:
        with conn.cursor() as cur:
            cur.execute(
                f"INSERT INTO {config['table']} ({','.join(columns)}) "
                f"VALUES ({','.join(['%s'] * len(columns))})",
                values,
            )
            item_id = cur.lastrowid
    return ok({"id": item_id, "streamStatus": status})


@bp.put("/<kind>/<int:item_id>")
@require_login
@require_perm("school:office:submit")
def update_item(kind, item_id):
    config, error = _config(kind)
    if error:
        return error
    cid = current_customer_id()
    row = fetchone(f"SELECT stream_status FROM {config['table']} WHERE customer_id=%s AND id=%s", (cid, item_id))
    if not row:
        return fail("记录不存在", 404)
    if row["stream_status"] != "DRAFT":
        return conflict("仅草稿可修改，请先退回")
    data = fields(request.get_json(silent=True) or {}, config["fields"])
    if "payload_json" in data:
        data["payload_json"] = json_dump(data["payload_json"])
    if not data:
        return fail("没有可更新的字段")
    with transaction() as conn:
        with conn.cursor() as cur:
            cur.execute(
                f"UPDATE {config['table']} SET " + ",".join(f"{key}=%s" for key in data) +
                " WHERE customer_id=%s AND id=%s AND stream_status='DRAFT'",
                [data[key] for key in data] + [cid, item_id],
            )
    return ok({"id": item_id})


@bp.post("/<kind>/<int:item_id>/<action>")
@require_login
def transition_item(kind, item_id, action):
    config, error = _config(kind)
    if error:
        return error
    if action not in ACTION_TARGET:
        return fail("未知操作", 404)
    if action in ("approve", "reject"):
        required = "school:office:approve"
    elif action == "submit":
        required = "school:office:submit"
    else:
        required = "school:office:approve"
    if not (set(load_identity(g.get("user")).get("permissions") or []) & {"*", required}):
        return fail("无权执行该操作", 403)
    if action == "archive" and not config["allow_archive"]:
        return fail("该类型不支持归档")
    cid = current_customer_id()
    with transaction() as conn:
        with conn.cursor() as cur:
            cur.execute(
                f"SELECT stream_status FROM {config['table']} WHERE customer_id=%s AND id=%s FOR UPDATE",
                (cid, item_id),
            )
            row = cur.fetchone()
            if not row:
                return fail("记录不存在", 404)
            current = row["stream_status"]
            if action not in TRANSITIONS.get(current, set()):
                return conflict(f"当前状态 {current} 不允许执行 {action}")
            target = ACTION_TARGET[action]
            extra = ", approved_at=NOW()" if target == "APPROVED" and config["table"] == "school_approval" else ""
            cur.execute(
                f"UPDATE {config['table']} SET stream_status=%s{extra} WHERE customer_id=%s AND id=%s",
                (target, cid, item_id),
            )
    return ok({"id": item_id, "streamStatus": target})
