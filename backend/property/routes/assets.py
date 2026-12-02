"""空间档案接口：项目 / 楼栋 / 单元 / 房屋。

路由统一为 /api/assets/<resource>：
  GET    /api/assets/<resource>            分页列表
  GET    /api/assets/<resource>/options    级联下拉候选
  POST   /api/assets/<resource>            新增
  PUT    /api/assets/<resource>/<id>       编辑
  DELETE /api/assets/<resource>/<id>       删除

全部资源共用 property:asset:* 权限码与「项目 dept_id」数据范围。
"""
from flask import Blueprint, g, request

import db
from core.audit import record_operate

from ..auth import require_login
from ..common import (
    as_number, dept_allowed, like, page_args, payload_fields,
    require_perm, scope_where, serialize_row,
)
from ..responses import fail, ok

bp = Blueprint("property_assets", __name__, url_prefix="/api/assets")

# 字段白名单：前端只能提交配置内字段，避免任意列写入。
COMMUNITY = {
    "label": "项目", "table": "prop_community", "alias": "c",
    "code_field": "community_code", "name_field": "community_name",
    "fields": (
        "community_code", "community_name", "community_type", "province", "city",
        "district", "address", "dept_id", "company_name", "contact_name",
        "contact_phone", "status", "remark",
    ),
    "required": ("community_code", "community_name", "dept_id"),
    "search_fields": ("community_code", "community_name", "contact_name", "address"),
    "filters": {"communityType": "community_type"},
    "parents": (), "links": (), "children": (("prop_building", "community_id", "楼栋"),),
    "from_sql": "FROM prop_community c",
    "joins": "", "extra_select": ", d.dept_name AS deptName",
    "extra_joins": " LEFT JOIN sys_dept d ON d.id = c.dept_id",
}
BUILDING = {
    "label": "楼栋", "table": "prop_building", "alias": "b",
    "code_field": "building_code", "name_field": "building_name",
    "fields": (
        "community_id", "building_code", "building_name", "building_type",
        "floors", "unit_count", "completed_at", "status", "remark",
    ),
    "required": ("community_id", "building_code", "building_name"),
    "search_fields": ("building_code", "building_name"),
    "filters": {"buildingType": "building_type"},
    "parents": (("community_id", "prop_community", "项目"),),
    "links": (),
    "children": (("prop_unit", "building_id", "单元"),),
    "unique_parents": ("community_id",),
}
UNIT = {
    "label": "单元", "table": "prop_unit", "alias": "u",
    "code_field": "unit_code", "name_field": "unit_name",
    "fields": (
        "community_id", "building_id", "unit_code", "unit_name", "floors",
        "elevator_flag", "stair_count", "status", "remark",
    ),
    "required": ("community_id", "building_id", "unit_code", "unit_name"),
    "search_fields": ("unit_code", "unit_name"),
    "filters": {},
    "parents": (
        ("community_id", "prop_community", "项目"),
        ("building_id", "prop_building", "楼栋"),
    ),
    "links": (("building_id", "prop_building", "community_id", "prop_community"),),
    "children": (("prop_room", "unit_id", "房屋"),),
    "unique_parents": ("building_id",),
}
ROOM = {
    "label": "房屋", "table": "prop_room", "alias": "r",
    "code_field": "room_code", "name_field": "room_name",
    "fields": (
        "community_id", "building_id", "unit_id", "room_code", "room_name",
        "floor", "room_type", "area", "orientation", "use_status", "status", "remark",
    ),
    "required": ("community_id", "building_id", "unit_id", "room_code", "room_name"),
    "search_fields": ("room_code", "room_name"),
    "filters": {"roomType": "room_type", "useStatus": "use_status"},
    "parents": (
        ("community_id", "prop_community", "项目"),
        ("building_id", "prop_building", "楼栋"),
        ("unit_id", "prop_unit", "单元"),
    ),
    "links": (
        ("building_id", "prop_building", "community_id", "prop_community"),
        ("unit_id", "prop_unit", "building_id", "prop_building"),
        ("unit_id", "prop_unit", "community_id", "prop_community"),
    ),
    "children": (("prop_owner", "room_id", "业主/住户"),),
    "unique_parents": ("unit_id",),
    "extra_select": ", b.building_name AS buildingName, u.unit_name AS unitName",
    "extra_joins": (
        " LEFT JOIN prop_building b ON b.id = r.building_id"
        " LEFT JOIN prop_unit u ON u.id = r.unit_id"
    ),
}
RESOURCES = {
    "communities": COMMUNITY,
    "buildings": BUILDING,
    "units": UNIT,
    "rooms": ROOM,
}
ID_FIELD_BY_TABLE = {
    "prop_community": "community_id",
    "prop_building": "building_id",
    "prop_unit": "unit_id",
    "prop_room": "room_id",
}
INT_FIELDS = {
    "dept_id", "community_id", "building_id", "unit_id",
    "floors", "unit_count", "floor", "stair_count",
}
BOOL_FIELDS = {"status", "elevator_flag"}
DATE_FIELDS = {"completed_at"}
FLOAT_FIELDS = {"area"}


def _config(resource):
    config = RESOURCES.get(resource)
    if config is None:
        return None, fail(f"未知资源：{resource}", 404)
    return config, None


def _from_sql(config):
    if "from_sql" in config:
        return config["from_sql"]
    alias = config["alias"]
    return (
        f"FROM {config['table']} {alias}"
        f" JOIN prop_community c ON c.id = {alias}.community_id"
    )


def _where(config, args, extra=()):
    alias = config["alias"]
    clause, params = scope_where("c")
    parts, values = [clause], list(params)
    keyword = (args.get("keyword") or "").strip()
    if keyword:
        fields = [f"{alias}.{field} LIKE %s" for field in config["search_fields"]]
        parts.append("(" + " OR ".join(fields) + ")")
        values.extend([like(keyword) for _ in fields])
    filters = dict(config["filters"])
    filters.setdefault("status", "status")
    for arg_name, column in filters.items():
        raw = args.get(arg_name)
        if raw is None or str(raw).strip() == "":
            continue
        parts.append(f"{alias}.{column} = %s")
        values.append(int(raw) if column == "status" else str(raw).strip())
    for column, value in extra:
        if value in (None, "", 0):
            continue
        parts.append(f"{alias}.{column} = %s")
        values.append(as_number(value, 0))
    return " AND ".join(parts), values


def _normalize(config, data):
    payload = payload_fields(data, config["fields"])
    for field in config["fields"]:
        value = payload.get(field)
        if value is None:
            continue
        if field in INT_FIELDS:
            payload[field] = as_number(value, 0)
        elif field in BOOL_FIELDS:
            payload[field] = 1 if value else 0
        elif field in FLOAT_FIELDS:
            try:
                payload[field] = float(value)
            except (TypeError, ValueError):
                payload[field] = 0.0
        elif field in DATE_FIELDS:
            payload[field] = str(value)[:10] or None
        elif isinstance(value, str):
            payload[field] = value.strip()
    return payload


def _validate_required(config, payload):
    for field in config["required"]:
        value = payload.get(field)
        if value is None or str(value).strip() in ("", "0") and field.endswith("_id"):
            return fail(f"请填写{field}")
        if isinstance(value, str) and not value.strip():
            return fail(f"请填写{field}")
    return None


def _in_scope_parent(table, record_id):
    if table == "prop_community":
        sql = "SELECT id FROM prop_community c WHERE c.id = %s"
    else:
        sql = (
            "SELECT p.id FROM " + table + " p"
            " JOIN prop_community c ON c.id = p.community_id WHERE p.id = %s"
        )
    clause, params = scope_where("c")
    return bool(db.query(f"{sql} AND {clause}", [record_id] + params, one=True))


def _validate_parents(config, payload):
    for field, table, label in config["parents"]:
        record_id = as_number(payload.get(field), 0)
        if not record_id:
            return fail(f"请选择{label}")
        if not _in_scope_parent(table, record_id):
            return fail(f"{label}不存在或不在数据范围内")
    for field, table, ref_field, ref_table in config["links"]:
        record_id = as_number(payload.get(field), 0)
        row = db.query(f"SELECT {ref_field} AS value FROM {table} WHERE id = %s", (record_id,), one=True)
        expected = as_number(payload.get(ID_FIELD_BY_TABLE[ref_table]), 0)
        if not row or as_number(row["value"], 0) != expected:
            return fail("所选项目、楼栋、单元之间关系不一致")
    return None


def _duplicate(config, payload, exclude_id=0):
    alias = config["alias"]
    code_field = config["code_field"]
    parts = [f"{alias}.{code_field} = %s"]
    values = [str(payload.get(code_field) or "").strip()]
    for field in config.get("unique_parents", ()):
        parts.append(f"{alias}.{field} = %s")
        values.append(as_number(payload.get(field), 0))
    if exclude_id:
        parts.append(f"{alias}.id <> %s")
        values.append(exclude_id)
    sql = (
        f"SELECT {alias}.id FROM {config['table']} {alias}"
        f" JOIN prop_community c ON c.id = {alias}.community_id"
        f" WHERE {' AND '.join(parts)} LIMIT 1"
    ) if config["table"] != "prop_community" else (
        f"SELECT id FROM prop_community c WHERE {' AND '.join(parts)} LIMIT 1"
    )
    return bool(db.query(sql, values, one=True))


def _get_row(config, record_id):
    alias = config["alias"]
    select = (
        f"SELECT {alias}.*, c.community_name AS communityName"
        f"{config.get('extra_select', '')}"
    )
    sql = (
        f"{select} {_from_sql(config)}{config.get('extra_joins', '')}"
        f" WHERE {alias}.id = %s"
    )
    clause, params = scope_where("c")
    return db.query(f"{sql} AND {clause}", [record_id] + params, one=True)


def _children_count(table, field, record_id):
    row = db.query(f"SELECT COUNT(*) AS total FROM {table} WHERE {field} = %s", (record_id,), one=True)
    return int(row["total"]) if row else 0


def _check_children(config, record_id, exclude_children=()):
    for table, field, label in config["children"]:
        if (table, field) in exclude_children:
            continue
        count = _children_count(table, field, record_id)
        if count:
            return fail(f"该{config['label']}下仍有 {count} 条{label}档案，无法删除")
    return None


@bp.get("/<resource>")
@require_login
@require_perm("property:asset:list")
def list_assets(resource):
    config, error = _config(resource)
    if error:
        return error
    page, page_size = page_args()
    where, values = _where(config, request.args)
    joins = config.get("extra_joins", "")
    sql_from = f"{_from_sql(config)}{joins} WHERE {where}"
    total_row = db.query(f"SELECT COUNT(*) AS total {sql_from}", values, one=True)
    rows = db.query(
        f"SELECT {config['alias']}.*, c.community_name AS communityName"
        f"{config.get('extra_select', '')} {sql_from}"
        f" ORDER BY {config['alias']}.id DESC LIMIT %s OFFSET %s",
        values + [page_size, (page - 1) * page_size],
    )
    return ok({
        "items": [serialize_row(row) for row in rows],
        "total": int(total_row["total"]) if total_row else 0,
        "page": page,
        "pageSize": page_size,
    })


@bp.get("/<resource>/options")
@require_login
@require_perm("property:asset:list")
def asset_options(resource):
    config, error = _config(resource)
    if error:
        return error
    extra = []
    if resource == "buildings":
        extra.append(("community_id", request.args.get("communityId")))
    elif resource == "units":
        extra.append(("building_id", request.args.get("buildingId")))
        extra.append(("community_id", request.args.get("communityId")))
    elif resource == "rooms":
        extra.append(("unit_id", request.args.get("unitId")))
        extra.append(("building_id", request.args.get("buildingId")))
    where, values = _where(config, request.args, extra)
    rows = db.query(
        f"SELECT {config['alias']}.id AS value, {config['alias']}.{config['name_field']} AS label"
        f" {_from_sql(config)} WHERE {where}"
        f" ORDER BY {config['alias']}.id DESC LIMIT 200",
        values,
    )
    return ok([{"value": row["value"], "label": row["label"]} for row in rows])


@bp.post("/<resource>")
@require_login
@require_perm("property:asset:create")
def create_asset(resource):
    config, error = _config(resource)
    if error:
        return error
    data = request.get_json(silent=True) or {}
    payload = _normalize(config, data)
    error = _validate_required(config, payload) or _validate_parents(config, payload)
    if error:
        return error
    if config["label"] == "项目" and not dept_allowed(payload.get("dept_id")):
        return fail("所属部门不在数据范围内")
    if _duplicate(config, payload):
        return fail(f"{config['code_field']} 已存在")
    payload["created_by"] = g.user["id"]
    payload["updated_by"] = g.user["id"]
    columns = list(payload)
    result = db.execute(
        f"INSERT INTO {config['table']} ({', '.join(columns)}) "
        f"VALUES ({', '.join(['%s'] * len(columns))})",
        [payload[column] for column in columns],
    )
    record_operate("property-asset", "create", target={"resource": resource, "id": result["lastrowid"]})
    return ok({"id": result["lastrowid"]})


@bp.put("/<resource>/<int:record_id>")
@require_login
@require_perm("property:asset:update")
def update_asset(resource, record_id):
    config, error = _config(resource)
    if error:
        return error
    current = _get_row(config, record_id)
    if not current:
        return fail(f"{config['label']}不存在或不在数据范围内", 404)
    data = request.get_json(silent=True) or {}
    payload = _normalize(config, data)
    error = _validate_required(config, payload) or _validate_parents(config, payload)
    if error:
        return error
    if config["label"] == "项目" and not dept_allowed(payload.get("dept_id")):
        return fail("所属部门不在数据范围内")
    if "community_id" in config["fields"] and as_number(payload.get("community_id"), 0) != as_number(current["community_id"], 0):
        if config["children"] and _children_count(config["children"][0][0], config["children"][0][1], record_id):
            return fail("请先调整下级档案后再变更所属项目")
    if _duplicate(config, payload, exclude_id=record_id):
        return fail(f"{config['code_field']} 已存在")
    payload["updated_by"] = g.user["id"]
    columns = list(payload)
    db.execute(
        f"UPDATE {config['table']} SET {', '.join(f'{column} = %s' for column in columns)} WHERE id = %s",
        [payload[column] for column in columns] + [record_id],
    )
    record_operate("property-asset", "update", target={"resource": resource, "id": record_id})
    return ok({"id": record_id})


@bp.delete("/<resource>/<int:record_id>")
@require_login
@require_perm("property:asset:delete")
def delete_asset(resource, record_id):
    config, error = _config(resource)
    if error:
        return error
    if not _get_row(config, record_id):
        return fail(f"{config['label']}不存在或不在数据范围内", 404)
    error = _check_children(config, record_id)
    if error:
        return error
    db.execute(f"DELETE FROM {config['table']} WHERE id = %s", (record_id,))
    record_operate("property-asset", "delete", target={"resource": resource, "id": record_id})
    return ok({"id": record_id})
