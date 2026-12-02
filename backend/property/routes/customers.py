"""客户档案接口：业主 / 住户。路由前缀 /api/customers。"""
from flask import Blueprint, g, request

import db
from core.audit import record_operate

from ..auth import require_login
from ..common import (
    as_number, like, page_args, payload_fields, require_perm,
    scope_where, serialize_row,
)
from ..responses import fail, ok

bp = Blueprint("property_customers", __name__, url_prefix="/api/customers")

TABLE = "prop_owner"
FIELDS = (
    "community_id", "room_id", "owner_name", "owner_type", "id_type", "id_no",
    "phone", "gender", "relation", "is_primary", "move_in_date", "status", "remark",
)
REQUIRED = ("community_id", "room_id", "owner_name")
INT_FIELDS = {"community_id", "room_id"}
BOOL_FIELDS = {"status", "is_primary"}


def _where(args):
    clause, params = scope_where("c")
    parts, values = [clause], list(params)
    keyword = (args.get("keyword") or "").strip()
    if keyword:
        parts.append("(o.owner_name LIKE %s OR o.phone LIKE %s OR o.id_no LIKE %s)")
        values.extend([like(keyword)] * 3)
    for arg_name, column in (("ownerType", "owner_type"), ("idType", "id_type"), ("status", "status")):
        raw = args.get(arg_name)
        if raw is None or str(raw).strip() == "":
            continue
        parts.append(f"o.{column} = %s")
        values.append(int(raw) if column == "status" else str(raw).strip())
    for column, arg_name in (("community_id", "communityId"), ("room_id", "roomId")):
        raw = args.get(arg_name)
        if raw not in (None, "", "0"):
            parts.append(f"o.{column} = %s")
            values.append(as_number(raw, 0))
    return " AND ".join(parts), values


def _from_sql():
    return (
        "FROM prop_owner o"
        " JOIN prop_community c ON c.id = o.community_id"
        " LEFT JOIN prop_room r ON r.id = o.room_id"
        " LEFT JOIN prop_building b ON b.id = r.building_id"
        " LEFT JOIN prop_unit u ON u.id = r.unit_id"
    )


def _select():
    return (
        "SELECT o.*, c.community_name AS communityName, r.room_name AS roomName,"
        " b.building_name AS buildingName, u.unit_name AS unitName"
    )


def _normalize(data):
    payload = payload_fields(data, FIELDS)
    for field in FIELDS:
        value = payload.get(field)
        if value is None:
            continue
        if field in INT_FIELDS:
            payload[field] = as_number(value, 0)
        elif field in BOOL_FIELDS:
            payload[field] = 1 if value else 0
        elif field == "move_in_date":
            payload[field] = str(value)[:10] or None
        elif isinstance(value, str):
            payload[field] = value.strip()
    return payload


def _validate(payload):
    for field in REQUIRED:
        value = payload.get(field)
        if value is None or (isinstance(value, str) and not value.strip()):
            return fail(f"请填写{field}")
    clause, params = scope_where("c")
    room = db.query(
        "SELECT o.id FROM prop_room o JOIN prop_community c ON c.id = o.community_id"
        f" WHERE o.id = %s AND {clause}",
        [as_number(payload.get("room_id"), 0)] + params,
        one=True,
    )
    if not room:
        return fail("所选房屋不存在或不在数据范围内")
    community = db.query(
        f"SELECT id FROM prop_community c WHERE c.id = %s AND {clause}",
        [as_number(payload.get("community_id"), 0)] + params,
        one=True,
    )
    if not community:
        return fail("所属项目不在数据范围内")
    room_row = db.query("SELECT community_id FROM prop_room WHERE id = %s", (payload["room_id"],), one=True)
    if as_number(room_row["community_id"], 0) != as_number(payload["community_id"], 0):
        return fail("所选房屋不属于该项目")
    return None


def _get_row(record_id):
    clause, params = scope_where("c")
    return db.query(
        f"{_select()} {_from_sql()} WHERE o.id = %s AND {clause}",
        [record_id] + params,
        one=True,
    )


def _reset_primary(room_id, exclude_id=0):
    db.execute(
        "UPDATE prop_owner SET is_primary = 0 WHERE room_id = %s AND id <> %s",
        (room_id, exclude_id),
    )


@bp.get("/owners")
@require_login
@require_perm("property:customer:list")
def list_owners():
    page, page_size = page_args()
    where, values = _where(request.args)
    total = db.query(f"SELECT COUNT(*) AS total {_from_sql()} WHERE {where}", values, one=True)
    rows = db.query(
        f"{_select()} {_from_sql()} WHERE {where} ORDER BY o.id DESC LIMIT %s OFFSET %s",
        values + [page_size, (page - 1) * page_size],
    )
    return ok({
        "items": [serialize_row(row) for row in rows],
        "total": int(total["total"]) if total else 0,
        "page": page,
        "pageSize": page_size,
    })


@bp.get("/owners/<int:record_id>")
@require_login
@require_perm("property:customer:list")
def get_owner(record_id):
    row = _get_row(record_id)
    return ok(serialize_row(row)) if row else fail("业主档案不存在或不在数据范围内", 404)


@bp.post("/owners")
@require_login
@require_perm("property:customer:create")
def create_owner():
    payload = _normalize(request.get_json(silent=True) or {})
    error = _validate(payload)
    if error:
        return error
    payload["created_by"] = g.user["id"]
    payload["updated_by"] = g.user["id"]
    columns = list(payload)
    result = db.execute(
        f"INSERT INTO {TABLE} ({', '.join(columns)}) VALUES ({', '.join(['%s'] * len(columns))})",
        [payload[column] for column in columns],
    )
    if payload.get("is_primary"):
        _reset_primary(payload["room_id"], result["lastrowid"])
    record_operate("property-customer", "create", target={"resource": "owners", "id": result["lastrowid"]})
    return ok({"id": result["lastrowid"]})


@bp.put("/owners/<int:record_id>")
@require_login
@require_perm("property:customer:update")
def update_owner(record_id):
    if not _get_row(record_id):
        return fail("业主档案不存在或不在数据范围内", 404)
    payload = _normalize(request.get_json(silent=True) or {})
    error = _validate(payload)
    if error:
        return error
    payload["updated_by"] = g.user["id"]
    columns = list(payload)
    db.execute(
        f"UPDATE {TABLE} SET {', '.join(f'{column} = %s' for column in columns)} WHERE id = %s",
        [payload[column] for column in columns] + [record_id],
    )
    if payload.get("is_primary"):
        _reset_primary(payload["room_id"], record_id)
    record_operate("property-customer", "update", target={"resource": "owners", "id": record_id})
    return ok({"id": record_id})


@bp.delete("/owners/<int:record_id>")
@require_login
@require_perm("property:customer:delete")
def delete_owner(record_id):
    if not _get_row(record_id):
        return fail("业主档案不存在或不在数据范围内", 404)
    db.execute(f"DELETE FROM {TABLE} WHERE id = %s", (record_id,))
    record_operate("property-customer", "delete", target={"resource": "owners", "id": record_id})
    return ok({"id": record_id})
