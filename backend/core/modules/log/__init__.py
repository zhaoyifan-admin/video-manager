"""日志审计查询接口：/api/logs/*（P3 引入）。

三个接口均要求登录 + 对应权限码，并叠加 @data_scope 数据范围：
  - 超管 / 审核员（ALL）：可见全部；
  - 管理员（DEPT_TREE）：可见本部门及后代部门操作者的日志；
  - 普通用户（SELF）：仅可见本人的日志。

客户维度再做一层硬隔离：非平台超管只能看本客户日志，显式 customerId 不同即 403；
平台超管可按 customerId / subCode / permissionCode 精确筛选。

写入侧统一脱敏，读取侧只做序列化，不再回传完整请求体或堆栈。
"""
from flask import Blueprint, g, request

import db
from auth import require_login
from responses import fail, ok
from core.customer_context import customer_id_of, is_platform_admin
from core.security import data_scope, require_perm

bp = Blueprint("log", __name__, url_prefix="/api/logs")


def _page_args():
    try:
        page = max(1, int(request.args.get("page", 1)))
    except (TypeError, ValueError):
        page = 1
    try:
        size = min(200, max(1, int(request.args.get("pageSize", 10))))
    except (TypeError, ValueError):
        size = 10
    return page, size


def _customer_condition(alias, conditions, args):
    """客户维度硬隔离；返回错误信息（若有），并就地追加 SQL 条件与参数。"""
    raw = request.args.get("customerId")
    if not is_platform_admin(g.user):
        own = customer_id_of(g.user) or 1
        if raw not in (None, "") and str(raw) != str(own):
            return "无权查看其他客户的日志"
        conditions.append(f"{alias}.customer_id = %s")
        args.append(own)
        return None
    if raw not in (None, ""):
        if not str(raw).isdigit():
            return "customerId 必须是正整数"
        conditions.append(f"{alias}.customer_id = %s")
        args.append(int(raw))
    return None


def _exact_condition(alias, column, value):
    """精确过滤条件；console 兼容历史空 sub_code。"""
    if column == "sub_code" and value == "console":
        return f"({alias}.{column} = '' OR {alias}.{column} = %s)", ["console"]
    return f"{alias}.{column} = %s", [value]


def _query(table, alias, select, filters=None, exact_filters=None,
           extra_sql=None, extra_args=None, order="id DESC"):
    """带数据范围的分页查询；g.scope_sql / g.scope_params 由 @data_scope 注入。

    filters 走 LIKE，exact_filters 走等值；extra_sql/extra_args 用于客户维度条件。
    """
    page, size = _page_args()
    conditions = [g.scope_sql] + list(extra_sql or [])
    args = list(g.scope_params) + list(extra_args or [])
    for param, column in filters or []:
        value = (request.args.get(param) or "").strip()
        if value:
            conditions.append(f"{alias}.{column} LIKE %s")
            args.append(f"%{value}%")
    for param, column in exact_filters or []:
        value = (request.args.get(param) or "").strip()
        if value:
            clause, values = _exact_condition(alias, column, value)
            conditions.append(clause)
            args.extend(values)
    where = "WHERE " + " AND ".join(conditions)
    total = db.query(
        f"SELECT COUNT(*) c FROM {table} {alias} {where}", args, one=True
    )["c"]
    rows = db.query(
        f"SELECT {select} FROM {table} {alias} {where} ORDER BY {alias}.{order} "
        "LIMIT %s OFFSET %s",
        args + [size, (page - 1) * size],
    )
    return rows, total, page, size


@bp.get("/operations")
@require_login
@require_perm("log:operation:list")
@data_scope(owner_field="operator_id", table_alias="l")
def list_operations():
    conditions, extra_args = [], []
    error = _customer_condition("l", conditions, extra_args)
    if error:
        return fail(error, 403)
    rows, total, page, size = _query(
        "sys_operate_log", "l",
        "l.id, l.operator_id, l.customer_id, l.sub_code, l.permission_code, "
        "l.operator_snapshot, l.module_code, l.action_code, "
        "l.target_snapshot, l.request_path, l.success_flag, l.cost_ms, l.created_at",
        filters=[("moduleCode", "module_code"), ("requestPath", "request_path")],
        exact_filters=[("subCode", "sub_code"), ("permissionCode", "permission_code")],
        extra_sql=conditions, extra_args=extra_args,
    )
    return ok({
        "items": [{
            "id": r["id"], "operatorId": r["operator_id"],
            "customerId": int(r.get("customer_id") or 0),
            "subCode": r.get("sub_code") or "",
            "permissionCode": r.get("permission_code") or "",
            "operator": _parse(r["operator_snapshot"]),
            "moduleCode": r["module_code"], "actionCode": r["action_code"],
            "target": _parse(r["target_snapshot"]), "requestPath": r["request_path"],
            "success": bool(r["success_flag"]), "costMs": r["cost_ms"],
            "createdAt": str(r["created_at"]),
        } for r in rows],
        "total": total, "page": page, "pageSize": size,
    })


@bp.get("/logins")
@require_login
@require_perm("log:login:list")
@data_scope(owner_field="user_id", table_alias="l")
def list_logins():
    conditions, extra_args = [], []
    error = _customer_condition("l", conditions, extra_args)
    if error:
        return fail(error, 403)
    rows, total, page, size = _query(
        "sys_login_log", "l",
        "l.id, l.user_id, l.customer_id, l.sub_code, l.account_snapshot, "
        "l.login_ip, l.result_flag, l.fail_reason, l.created_at",
        filters=[("account", "account_snapshot")],
        exact_filters=[("subCode", "sub_code")],
        extra_sql=conditions, extra_args=extra_args,
    )
    return ok({
        "items": [{
            "id": r["id"], "userId": r["user_id"],
            "customerId": int(r.get("customer_id") or 0),
            "subCode": r.get("sub_code") or "",
            "account": r["account_snapshot"], "loginIp": r["login_ip"],
            "success": bool(r["result_flag"]), "failReason": r["fail_reason"],
            "createdAt": str(r["created_at"]),
        } for r in rows],
        "total": total, "page": page, "pageSize": size,
    })


@bp.get("/exceptions")
@require_login
@require_perm("log:exception:list")
@data_scope(owner_field="user_id", table_alias="l")
def list_exceptions():
    conditions, extra_args = [], []
    error = _customer_condition("l", conditions, extra_args)
    if error:
        return fail(error, 403)
    rows, total, page, size = _query(
        "sys_exception_log", "l",
        "l.id, l.user_id, l.customer_id, l.sub_code, l.request_path, "
        "l.exception_type, l.message_digest, l.created_at",
        filters=[("exceptionType", "exception_type"), ("requestPath", "request_path")],
        exact_filters=[("subCode", "sub_code")],
        extra_sql=conditions, extra_args=extra_args,
    )
    return ok({
        "items": [{
            "id": r["id"], "userId": r["user_id"],
            "customerId": int(r.get("customer_id") or 0),
            "subCode": r.get("sub_code") or "",
            "requestPath": r["request_path"],
            "exceptionType": r["exception_type"], "messageDigest": r["message_digest"],
            "createdAt": str(r["created_at"]),
        } for r in rows],
        "total": total, "page": page, "pageSize": size,
    })


def _parse(text):
    """反序列化审计快照，失败时原样返回字符串。"""
    import json
    if not text:
        return None
    try:
        return json.loads(text)
    except (ValueError, TypeError):
        return text
