"""物业子系统公共工具：功能权限、部门数据范围、分页与输入白名单。

约定：
- 业务表通过 community_id 归属项目，项目上的 dept_id 映射 sys_dept；
- 所有范围条件由 visible_dept_ids() 生成，禁止把请求参数拼进 SQL；
- 字段名来自路由配置白名单，不接受前端直接指定列名。
"""
import re
from decimal import Decimal
from functools import wraps
from datetime import date, datetime

from flask import g, request

from core.audit import visible_dept_ids
from core.security import has_permission

from .responses import fail


def require_perm(code):
    """功能权限校验：需在 require_login 之后使用。"""
    def decorator(handler):
        @wraps(handler)
        def wrapper(*args, **kwargs):
            if not has_permission(g.user, code):
                return fail(f"需要权限：{code}", 403)
            return handler(*args, **kwargs)
        return wrapper
    return decorator


def scope_where(alias="c"):
    """返回 (SQL 片段, 参数列表)，按当前用户可见部门过滤项目。"""
    allow_all, dept_ids = visible_dept_ids(g.user)
    if allow_all:
        return "TRUE", []
    if not dept_ids:
        return "FALSE", []
    marks = ",".join(["%s"] * len(dept_ids))
    return f"{alias}.dept_id IN ({marks})", list(dept_ids)


def dept_allowed(dept_id):
    """目标部门是否落在当前用户的数据范围内；0 表示未分配，非 ALL 一律拒绝。"""
    allow_all, dept_ids = visible_dept_ids(g.user)
    return allow_all or int(dept_id or 0) in dept_ids


def page_args():
    """分页参数：page 从 1 起，pageSize 限制在 1~200。"""
    try:
        page = max(1, int(request.args.get("page") or 1))
    except (TypeError, ValueError):
        page = 1
    try:
        page_size = min(200, max(1, int(request.args.get("pageSize") or 10)))
    except (TypeError, ValueError):
        page_size = 10
    return page, page_size


def like(value):
    return "%" + str(value or "").strip() + "%"


def as_number(value, default=0):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


_CAMEL_BOUNDARY = re.compile(r"(?<!^)(?=[A-Z])")


def camel_keys(data):
    """前端 camelCase 提交转为后端 snake_case；同时保留原 snake_case 键。"""
    result = dict(data or {})
    for key in list(result):
        snake = _CAMEL_BOUNDARY.sub("_", key).lower()
        if snake != key:
            result.setdefault(snake, result[key])
    return result


def payload_fields(data, fields):
    """按白名单取字段；缺失字段用 None 表示，由各资源必填校验兜底。"""
    source = camel_keys(data)
    return {field: source[field] for field in fields if source.get(field) is not None}


def serialize_value(value):
    """把 Decimal / date 转为 JSON 安全值。"""
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    return value


def to_camel(name):
    parts = name.split("_")
    return parts[0] + "".join(part.title() for part in parts[1:])


def serialize_row(row, bool_fields=("status",)):
    """同时输出 snake_case 与 camelCase，前端按 camelCase 使用。"""
    data = {}
    for key, value in row.items():
        converted = serialize_value(value)
        if key in bool_fields and converted is not None:
            converted = bool(converted)
        data[key] = converted
        data[to_camel(key)] = converted
    return data
