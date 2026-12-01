"""平台安全入口：功能权限与数据范围装饰器。

视频子系统仍使用 auth.py 中的 require_admin / require_auditor / visible_sql，
公开可见规则保持不变；本模块的数据范围只作用于平台管理接口。
"""
from functools import wraps

from flask import g, jsonify

import db
from .audit import scope_clause, visible_dept_ids
from .rbac import load_identity


def has_permission(user, code):
    if not user:
        return False
    permissions = load_identity(user).get("permissions") or []
    return "*" in permissions or code in permissions


def dept_scope():
    """视图装饰器：注入当前用户可见的部门集合，供部门列表/表单候选复用。"""
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            allow_all, ids = visible_dept_ids(g.user)
            g.scope_dept_all = allow_all
            g.scope_dept_ids = ids
            return fn(*args, **kwargs)
        return wrapper
    return decorator


def can_assign_dept(user, dept_id):
    """目标部门是否落在当前用户数据范围内；dept_id=0 视为部门外，拒绝非 ALL。"""
    allow_all, ids = visible_dept_ids(user)
    return allow_all or int(dept_id or 0) in ids


def can_access_user(user, target_user_id):
    """目标账号是否落在当前用户数据范围内。"""
    if not user:
        return False
    clause, params = scope_clause(user, "u.id")
    row = db.query(
        f"SELECT 1 AS ok FROM users u WHERE u.id = %s AND {clause}",
        [target_user_id] + list(params),
        one=True,
    )
    return bool(row)


def require_perm(code):
    """视图装饰器：要求指定权限码，需在 require_login 之后使用。"""
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            if not has_permission(g.user, code):
                return jsonify({"code": 1, "msg": f"需要权限：{code}"}), 403
            return fn(*args, **kwargs)
        return wrapper
    return decorator


def data_scope(owner_field="user_id", table_alias=""):
    """视图装饰器：按当前用户角色注入数据范围 SQL 片段到 g。

    视图用 g.scope_sql / g.scope_params 参与参数化查询，禁止字符串插值用户输入。
    owner_field 必须是资源表上的白名单列名，不接受请求参数。
    """
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            clause, params = scope_clause(g.user, owner_field, table_alias)
            g.scope_sql = clause
            g.scope_params = params
            return fn(*args, **kwargs)
        return wrapper
    return decorator
