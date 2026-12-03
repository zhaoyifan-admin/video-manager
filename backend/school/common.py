"""校务子系统公共工具：租户隔离、权限、分页、显式事务与序列化。

约定：
- 业务表全部带 customer_id，所有读写都必须经 current_customer_id() 取当前租户；
- 字段名来自路由白名单，不接受前端直接指定列名；SQL 一律参数化；
- 需要多行原子写入时用 transaction()，禁止逐条 db.execute 拼事务。
"""
import json
import re
from contextlib import contextmanager
from datetime import date, datetime
from decimal import Decimal
from functools import wraps

from flask import g, request

import db
from core.audit import visible_dept_ids
from core.customer_context import customer_id_of
from core.security import has_permission

from .responses import fail

_CAMEL_BOUNDARY = re.compile(r"(?<!^)(?=[A-Z])")


def current_customer_id():
    """当前登录用户的客户（学校）ID；未登录返回 0。"""
    user = getattr(g, "school_user", None) or getattr(g, "user", None)
    return customer_id_of(user)


def require_perm(code):
    """功能权限校验：需先经 require_login 注入 g.user。"""

    def decorator(handler):
        @wraps(handler)
        def wrapper(*args, **kwargs):
            if not has_permission(g.get("user"), code):
                return fail(f"需要权限：{code}", 403)
            return handler(*args, **kwargs)

        return wrapper

    return decorator


def dept_scope(alias="dept_id"):
    """返回 (SQL 片段, 参数)，按当前用户数据范围过滤组织/部门。"""
    allow_all, dept_ids = visible_dept_ids(g.get("user"))
    if allow_all:
        return "TRUE", []
    if not dept_ids:
        return "FALSE", []
    return f"{alias} IN ({','.join(['%s'] * len(dept_ids))})", list(dept_ids)


@contextmanager
def transaction():
    """显式事务：异常回滚，正常提交，连接始终归还。"""
    conn = db.get_conn()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def fetchone(sql, args=None):
    return db.query(sql, args, one=True)


def fetchall(sql, args=None):
    return db.query(sql, args) or []


def page_args(default_size=10, max_size=200):
    try:
        page = max(1, int(request.args.get("page") or 1))
    except (TypeError, ValueError):
        page = 1
    try:
        size = min(max_size, max(1, int(request.args.get("pageSize") or default_size)))
    except (TypeError, ValueError):
        size = default_size
    return page, size


def paginate(sql, args=None, page=1, size=10, order=""):
    """按给定 SELECT 语句分页，返回 {items,total,page,pageSize}。"""
    total = int((fetchone(f"SELECT COUNT(*) AS n FROM ({sql}) AS t", args) or {}).get("n") or 0)
    rows = fetchall(f"{sql} {order} LIMIT %s OFFSET %s", list(args or []) + [size, (page - 1) * size])
    return {"items": [serialize_row(row) for row in rows], "total": total, "page": page, "pageSize": size}


def camel_keys(data):
    """前端 camelCase 提交转 snake_case，同时保留原键（兼容两种写法）。"""
    result = dict(data or {})
    for key in list(result):
        snake = _CAMEL_BOUNDARY.sub("_", key).lower()
        if snake != key:
            result.setdefault(snake, result[key])
    return result


def fields(data, names):
    source = camel_keys(data)
    return {name: source.get(name) for name in names if source.get(name) is not None}


def to_int(value, default=0):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def to_bool(value, default=False):
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    return str(value).lower() in ("1", "true", "yes", "on")


def like(value):
    return "%" + str(value or "").strip() + "%"


def json_load(value, default=None):
    if value in (None, ""):
        return default
    if isinstance(value, (dict, list)):
        return value
    try:
        return json.loads(value)
    except (TypeError, ValueError):
        return default


def json_dump(value):
    # datetime/Decimal/Timedelta 都可能出现在变更快照里；default=str 保证 JSON 安全。
    return json.dumps(value, ensure_ascii=False, default=str) if value is not None else None


def serialize_value(value):
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, (bytes, bytearray)):
        return value.decode("utf-8", "ignore")
    return value


def to_camel(name):
    parts = name.split("_")
    return parts[0] + "".join(part.title() for part in parts[1:])


def serialize_row(row, bool_fields=("status", "enabled_flag", "top_flag", "exclude_flag")):
    """同时输出 snake_case 与 camelCase（前端用 camelCase）。"""
    result = {}
    for key, value in row.items():
        converted = serialize_value(value)
        if key in bool_fields and converted is not None and isinstance(converted, (int, bool)):
            converted = bool(converted)
        result[key] = converted
        result[to_camel(key)] = converted
    return result


def school_type(customer_id):
    row = fetchone("SELECT school_type FROM school_profile WHERE customer_id = %s", (customer_id,),)
    return (row or {}).get("school_type") or "middle"


def feature_enabled(customer_id, key, default=False):
    row = fetchone(
        "SELECT enabled_flag FROM school_feature WHERE customer_id = %s AND feature_key = %s",
        (customer_id, key),
    )
    return bool(row["enabled_flag"]) if row else default


def org_subtree_ids(customer_id, org_id):
    """组织自身 + 全部后代 ID；用于通知受众的「org 子树」匹配。"""
    if not org_id:
        return []
    base = fetchone(
        "SELECT id, ancestor_path FROM school_org WHERE customer_id = %s AND id = %s",
        (customer_id, org_id),
    )
    if not base:
        return []
    prefix = f"{base.get('ancestor_path') or '/'}{base['id']}/"
    rows = fetchall(
        "SELECT id FROM school_org WHERE customer_id = %s AND status = 1 "
        "AND (id = %s OR ancestor_path LIKE %s)",
        (customer_id, org_id, prefix + "%"),
    )
    return [row["id"] for row in rows]


def user_org_ids(customer_id, user_id):
    rows = fetchall(
        "SELECT org_id FROM school_org_member WHERE customer_id = %s AND user_id = %s AND status = 1",
        (customer_id, user_id),
    )
    return [row["org_id"] for row in rows]


def user_role_ids(user_id):
    rows = fetchall("SELECT role_id FROM sys_user_role WHERE user_id = %s", (user_id,))
    return [row["role_id"] for row in rows]


def student_ids_of_parent(customer_id, parent_user_id):
    """家长关联的学生 ID；家长端只按此集合读取课表与通知。"""
    rows = fetchall(
        "SELECT student_user_id FROM school_parent_student "
        "WHERE customer_id = %s AND parent_user_id = %s AND status = 1",
        (customer_id, parent_user_id),
    )
    return [row["student_user_id"] for row in rows]
