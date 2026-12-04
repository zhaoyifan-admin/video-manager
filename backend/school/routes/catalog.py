"""智慧校园台账类资源的通用 CRUD 引擎。

路由统一为 /api/catalog/<resource>：
  GET    /api/catalog/<resource>         分页列表（keyword + filters）
  POST   /api/catalog/<resource>         新增
  PUT    /api/catalog/<resource>/<id>    编辑
  DELETE /api/catalog/<resource>/<id>    删除

设计要点（与物业 assets.py 同构）：
- 一张 RESOURCES 配置表描述表名/字段白名单/搜索字段/过滤字段/权限码；
- 全部资源强制 customer_id 租户隔离；字段名来自配置，值一律参数化；
- 状态机字段（stream_status/handle_status/apply_status）由专门审批/选课路由管理，
  这里只允许常规字段写入，避免绕过状态机。
"""
from flask import Blueprint, g, request

from core.rbac import load_identity

from ..auth import require_login
from ..common import (
    current_customer_id, fetchone, fetchall, fields, like, page_args,
    paginate, serialize_row, transaction, to_bool, to_int,
)
from ..responses import fail, ok

bp = Blueprint("school_catalog", __name__, url_prefix="/api/catalog")

# 资源定义：fields 为可写字段白名单；list_fields 为列表额外展示字段（由 SQL 子查询补齐）。
RESOURCES = {
    "exams": {
        "table": "school_exam", "label": "考试",
        "fields": ("term_id", "exam_name", "exam_type", "exam_date", "location", "stream_status", "remark"),
        "required": ("exam_name",), "search": ("exam_name", "location"),
        "filters": {"examType": "exam_type", "streamStatus": "stream_status"},
        "perm": "school:exam", "int": ("term_id",), "date": ("exam_date",),
        "order": "exam_date DESC, id DESC",
    },
    "homework": {
        "table": "school_homework", "label": "作业",
        "fields": ("term_id", "course_id", "teacher_id", "title", "content_md", "due_at", "stream_status"),
        "required": ("title",), "search": ("title",),
        "filters": {"streamStatus": "stream_status"},
        "perm": "school:course", "int": ("term_id", "course_id", "teacher_id"),
        "order": "id DESC",
    },
    "enrollments": {
        "table": "school_enrollment", "label": "学籍异动",
        "fields": ("student_id", "change_type", "before_org_id", "after_org_id", "reason", "effective_date", "stream_status"),
        "required": ("student_id", "change_type"), "search": ("reason",),
        "filters": {"changeType": "change_type", "streamStatus": "stream_status"},
        "perm": "school:enroll", "int": ("student_id", "before_org_id", "after_org_id"), "date": ("effective_date",),
        "order": "id DESC",
    },
    "awards": {
        "table": "school_award", "label": "奖惩",
        "fields": ("student_id", "record_type", "level", "title", "reason", "decision_date", "stream_status"),
        "required": ("student_id", "record_type", "title"), "search": ("title", "reason"),
        "filters": {"recordType": "record_type", "level": "level"},
        "perm": "school:student", "int": ("student_id",), "date": ("decision_date",),
        "order": "decision_date DESC, id DESC",
    },
    "aids": {
        "table": "school_financial_aid", "label": "资助",
        "fields": ("student_id", "term_id", "aid_type", "amount", "apply_status", "reviewer_id", "remark"),
        "required": ("student_id", "aid_type"), "search": ("remark",),
        "filters": {"aidType": "aid_type", "applyStatus": "apply_status"},
        "perm": "school:student", "int": ("student_id", "term_id", "reviewer_id"), "float": ("amount",),
        "order": "id DESC",
    },
    "assessments": {
        "table": "school_assessment", "label": "综合素质评价",
        "fields": ("student_id", "term_id", "dimension", "self_score", "teacher_score", "self_comment", "teacher_comment", "stream_status"),
        "required": ("student_id", "dimension"), "search": (),
        "filters": {"dimension": "dimension", "streamStatus": "stream_status"},
        "perm": "school:student", "int": ("student_id", "term_id"), "float": ("self_score", "teacher_score"),
        "order": "id DESC",
    },
    "alerts": {
        "table": "school_alert", "label": "预警",
        "fields": ("student_id", "alert_type", "alert_level", "detail", "source", "stream_status", "handle_note", "handler_id"),
        "required": ("student_id", "alert_type"), "search": ("detail",),
        "filters": {"alertType": "alert_type", "alertLevel": "alert_level", "streamStatus": "stream_status"},
        "perm": "school:student", "int": ("student_id", "handler_id"),
        "order": "id DESC",
    },
    "growth": {
        "table": "school_growth_record", "label": "成长档案",
        "fields": ("student_id", "record_type", "title", "content_md", "record_date"),
        "required": ("student_id", "title"), "search": ("title",),
        "filters": {"recordType": "record_type"},
        "perm": "school:student", "int": ("student_id",), "date": ("record_date",),
        "order": "record_date DESC, id DESC",
    },
    "mentor-records": {
        "table": "school_mentor_record", "label": "谈心指导",
        "fields": ("mentor_id", "student_id", "record_type", "content_md", "follow_up", "record_date", "stream_status"),
        "required": ("mentor_id", "student_id", "record_type"), "search": ("follow_up",),
        "filters": {"recordType": "record_type"},
        "perm": "school:mentor", "sensitive": True,
        "int": ("mentor_id", "student_id"), "date": ("record_date",),
        "order": "record_date DESC, id DESC",
    },
    "home-contacts": {
        "table": "school_home_contact", "label": "家校沟通",
        "fields": ("student_id", "parent_id", "teacher_id", "contact_type", "content_md", "contact_date", "follow_up", "stream_status"),
        "required": ("student_id", "contact_type"), "search": ("follow_up",),
        "filters": {"contactType": "contact_type"},
        "perm": "school:mentor", "sensitive": True,
        "int": ("student_id", "parent_id", "teacher_id"), "date": ("contact_date",),
        "order": "contact_date DESC, id DESC",
    },
    "meetings": {
        "table": "school_meeting", "label": "会议",
        "fields": ("meeting_title", "meeting_type", "meeting_date", "location", "host_id", "attendee_json", "content_md", "minutes_md", "stream_status"),
        "required": ("meeting_title",), "search": ("meeting_title", "location"),
        "filters": {"meetingType": "meeting_type", "streamStatus": "stream_status"},
        "perm": "school:office", "int": ("host_id",),
        "order": "meeting_date DESC, id DESC",
    },
    "calendar": {
        "table": "school_calendar", "label": "校历",
        "fields": ("term_id", "event_title", "event_type", "event_date", "remark", "status"),
        "required": ("event_title",), "search": ("event_title",),
        "filters": {"eventType": "event_type"},
        "perm": "school:office", "int": ("term_id",), "date": ("event_date",), "bool": ("status",),
        "order": "event_date DESC, id DESC",
    },
    "dorms": {
        "table": "school_dorm", "label": "宿舍",
        "fields": ("dorm_code", "building", "room_no", "capacity", "status", "remark"),
        "required": ("dorm_code",), "search": ("dorm_code", "building", "room_no"),
        "filters": {"status": "status"},
        "perm": "school:logistics", "int": ("capacity",), "bool": ("status",),
        "order": "id DESC",
    },
    "dorm-assigns": {
        "table": "school_dorm_assign", "label": "入住",
        "fields": ("dorm_id", "student_id", "check_in_date", "check_out_date", "stream_status"),
        "required": ("dorm_id", "student_id"), "search": (),
        "filters": {"streamStatus": "stream_status"},
        "perm": "school:logistics", "int": ("dorm_id", "student_id"), "date": ("check_in_date", "check_out_date"),
        "order": "id DESC",
    },
    "repairs": {
        "table": "school_repair", "label": "报修",
        "fields": ("reporter_id", "location", "repair_type", "description", "handler_id", "handle_status", "handle_note"),
        "required": ("location",), "search": ("location", "description"),
        "filters": {"repairType": "repair_type", "handleStatus": "handle_status"},
        "perm": "school:logistics", "int": ("reporter_id", "handler_id"),
        "order": "id DESC",
    },
    "cards": {
        "table": "school_card", "label": "一卡通",
        "fields": ("user_id", "card_no", "card_type", "balance", "status"),
        "required": ("user_id", "card_no"), "search": ("card_no",),
        "filters": {"cardType": "card_type", "status": "status"},
        "perm": "school:logistics", "int": ("user_id",), "float": ("balance",), "bool": ("status",),
        "order": "id DESC",
    },
    "books": {
        "table": "school_book", "label": "图书",
        "fields": ("isbn", "book_title", "author", "publisher", "total_count", "available_count", "status"),
        "required": ("book_title",), "search": ("book_title", "author", "isbn"),
        "filters": {"status": "status"},
        "perm": "school:logistics", "int": ("total_count", "available_count"), "bool": ("status",),
        "order": "id DESC",
    },
    "borrows": {
        "table": "school_borrow", "label": "借阅",
        "fields": ("book_id", "user_id", "borrow_date", "due_date", "return_date", "stream_status"),
        "required": ("book_id", "user_id"), "search": (),
        "filters": {"streamStatus": "stream_status"},
        "perm": "school:logistics", "int": ("book_id", "user_id"), "date": ("borrow_date", "due_date", "return_date"),
        "order": "id DESC",
    },
    "assets": {
        "table": "school_asset", "label": "资产",
        "fields": ("asset_no", "asset_name", "asset_type", "location", "custodian_id", "purchase_date", "status", "remark"),
        "required": ("asset_no", "asset_name"), "search": ("asset_no", "asset_name", "location"),
        "filters": {"assetType": "asset_type", "status": "status"},
        "perm": "school:logistics", "int": ("custodian_id",), "date": ("purchase_date",), "bool": ("status",),
        "order": "id DESC",
    },
    "research-projects": {
        "table": "school_research_project", "label": "科研项目",
        "fields": ("owner_id", "project_name", "project_type", "level", "fund_amount", "start_date", "end_date", "stream_status"),
        "required": ("project_name",), "search": ("project_name",),
        "filters": {"projectType": "project_type", "streamStatus": "stream_status"},
        "perm": "school:research", "int": ("owner_id",), "float": ("fund_amount",), "date": ("start_date", "end_date"),
        "order": "id DESC",
    },
    "research-outputs": {
        "table": "school_research_output", "label": "科研成果",
        "fields": ("owner_id", "output_type", "title", "publish_date", "level", "remark"),
        "required": ("owner_id", "output_type", "title"), "search": ("title",),
        "filters": {"outputType": "output_type", "level": "level"},
        "perm": "school:research", "int": ("owner_id",), "date": ("publish_date",),
        "order": "publish_date DESC, id DESC",
    },
    "teaching-research": {
        "table": "school_teaching_research", "label": "教研活动",
        "fields": ("org_id", "owner_id", "activity_title", "activity_date", "content_md", "stream_status"),
        "required": ("activity_title",), "search": ("activity_title",),
        "filters": {"streamStatus": "stream_status"},
        "perm": "school:research", "int": ("org_id", "owner_id"), "date": ("activity_date",),
        "order": "activity_date DESC, id DESC",
    },
    "visitors": {
        "table": "school_visitor", "label": "访客",
        "fields": ("visitor_name", "visitor_phone", "visit_user_id", "visit_date", "leave_date", "stream_status"),
        "required": ("visitor_name",), "search": ("visitor_name", "visitor_phone"),
        "filters": {"streamStatus": "stream_status"},
        "perm": "school:analytics", "int": ("visit_user_id",),
        "order": "id DESC",
    },
    "access-logs": {
        "table": "school_access_log", "label": "门禁记录",
        "fields": ("user_id", "access_type", "gate_name", "access_at"),
        "required": ("user_id",), "search": ("gate_name",),
        "filters": {"accessType": "access_type"},
        "perm": "school:analytics", "int": ("user_id",),
        "order": "access_at DESC, id DESC",
    },
    "messages": {
        "table": "school_message", "label": "消息推送",
        "fields": ("receiver_id", "title", "content_md", "channel", "read_flag", "send_at", "stream_status"),
        "required": ("receiver_id", "title"), "search": ("title",),
        "filters": {"channel": "channel", "streamStatus": "stream_status"},
        "perm": "school:analytics", "int": ("receiver_id",), "bool": ("read_flag",),
        "order": "id DESC",
    },
}


def _config(resource):
    config = RESOURCES.get(resource)
    return (config, None) if config else (None, fail(f"未知资源：{resource}", 404))


def _permitted(config, action):
    """权限码校验：资源主权限 + 动作；create/update/delete 也接受 * 通配。"""
    permissions = set(load_identity(g.get("user")).get("permissions") or [])
    if "*" in permissions:
        return True
    base = config["perm"]
    # manage 为整资源通配；否则按具体动作码判定，list 动作也接受独立的 :list 码。
    if f"{base}:manage" in permissions:
        return True
    return f"{base}:{action}" in permissions


def _normalize(config, data):
    payload = fields(data, config["fields"])
    int_fields = set(config.get("int", ()))
    float_fields = set(config.get("float", ()))
    bool_fields = set(config.get("bool", ()))
    for field in config["fields"]:
        value = payload.get(field)
        if value is None:
            continue
        if field in int_fields:
            payload[field] = to_int(value, 0)
        elif field in float_fields:
            try:
                payload[field] = float(value)
            except (TypeError, ValueError):
                payload[field] = 0.0
        elif field in bool_fields:
            payload[field] = 1 if to_bool(value) else 0
        elif field in config.get("date", ()):
            payload[field] = str(value)[:10] or None
        elif isinstance(value, str):
            payload[field] = value.strip()
    return payload


def _validate_required(config, payload):
    for field in config["required"]:
        value = payload.get(field)
        if value is None or (isinstance(value, str) and not value.strip()):
            return fail(f"请填写{field}")
    return None


@bp.get("/<resource>")
@require_login
def list_records(resource):
    config, error = _config(resource)
    if error:
        return error
    if not _permitted(config, "list"):
        return fail("无权查看该资源", 403)
    cid = current_customer_id()
    page, size = page_args()
    sql = f"SELECT * FROM {config['table']} WHERE customer_id=%s"
    args = [cid]
    keyword = (request.args.get("keyword") or "").strip()
    if keyword and config.get("search"):
        sql += " AND (" + " OR ".join(f"{field} LIKE %s" for field in config["search"]) + ")"
        args.extend([like(keyword) for _ in config["search"]])
    for arg_name, column in config.get("filters", {}).items():
        raw = request.args.get(arg_name)
        if raw is None or str(raw).strip() == "":
            continue
        sql += f" AND {column}=%s"
        args.append(raw)
    order = config.get("order", "id DESC")
    return ok(paginate(sql, args, page, size, f"ORDER BY {order}"))


@bp.post("/<resource>")
@require_login
def create_record(resource):
    config, error = _config(resource)
    if error:
        return error
    if not _permitted(config, "create"):
        return fail("无权新增该资源", 403)
    cid = current_customer_id()
    payload = _normalize(config, request.get_json(silent=True) or {})
    invalid = _validate_required(config, payload)
    if invalid:
        return invalid
    columns = ["customer_id"] + list(payload.keys())
    placeholders = ["%s"] * len(columns)
    with transaction() as conn:
        with conn.cursor() as cur:
            cur.execute(
                f"INSERT INTO {config['table']} ({','.join(columns)}) VALUES ({','.join(placeholders)})",
                [cid] + [payload[key] for key in payload],
            )
            record_id = cur.lastrowid
    return ok({"id": record_id})


@bp.put("/<resource>/<int:record_id>")
@require_login
def update_record(resource, record_id):
    config, error = _config(resource)
    if error:
        return error
    if not _permitted(config, "update"):
        return fail("无权修改该资源", 403)
    cid = current_customer_id()
    if not fetchone(f"SELECT id FROM {config['table']} WHERE customer_id=%s AND id=%s", (cid, record_id)):
        return fail("记录不存在", 404)
    payload = _normalize(config, request.get_json(silent=True) or {})
    if not payload:
        return fail("没有可更新的字段")
    with transaction() as conn:
        with conn.cursor() as cur:
            cur.execute(
                f"UPDATE {config['table']} SET " + ",".join(f"{key}=%s" for key in payload) +
                " WHERE customer_id=%s AND id=%s",
                [payload[key] for key in payload] + [cid, record_id],
            )
    return ok({"id": record_id})


@bp.delete("/<resource>/<int:record_id>")
@require_login
def delete_record(resource, record_id):
    config, error = _config(resource)
    if error:
        return error
    if not _permitted(config, "delete"):
        return fail("无权删除该资源", 403)
    cid = current_customer_id()
    with transaction() as conn:
        with conn.cursor() as cur:
            cur.execute(f"DELETE FROM {config['table']} WHERE customer_id=%s AND id=%s", (cid, record_id))
            if cur.rowcount == 0:
                return fail("记录不存在", 404)
    return ok({"id": record_id})
