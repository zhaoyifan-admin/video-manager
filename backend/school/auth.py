"""校务子系统会话读取：与平台共用 user_id 签名 Cookie（方案 A 统一认证）。"""
from functools import wraps

from flask import g, jsonify, session

import db
from core.customer_context import customer_id_of, sub_permissions
from core.rbac import load_identity

SESSION_KEY = "user_id"


def current_user():
    """读取当前登录用户；未登录返回 None。"""
    user_id = session.get(SESSION_KEY)
    if not user_id:
        return None
    return db.query(
        "SELECT id, username, role, avatar FROM users WHERE id = %s",
        (user_id,),
        one=True,
    )


def identity_of(user):
    """当前用户的 RBAC 身份；未登录返回空权限集合。"""
    if not user:
        return {"roles": [], "permissions": []}
    return load_identity(user)


def require_login(handler):
    """未登录返回 401；登录后注入 g.user / g.school_user，供内核权限工具复用。"""

    @wraps(handler)
    def wrapper(*args, **kwargs):
        user = current_user()
        if not user:
            return jsonify({"code": 1, "msg": "未登录或登录已过期", "data": None}), 401
        g.user = user
        g.school_user = user
        return handler(*args, **kwargs)

    return wrapper


def profile_of(user):
    """/api/auth/me 负载：客户归属 + 按子系统切片的权限 + 身份基础信息。"""
    identity = identity_of(user)
    row = db.query(
        "SELECT school_type FROM school_profile WHERE customer_id = %s",
        (customer_id_of(user),), one=True,
    )
    return {
        "id": user["id"],
        "username": user["username"],
        "role": user.get("role") or "user",
        "avatar": user.get("avatar") or "",
        "roles": identity["roles"],
        "permissions": identity["permissions"],
        "customerId": customer_id_of(user),
        "subPermissions": sub_permissions(user),
        "schoolType": (row or {}).get("school_type") or "middle",
        "orgIds": [
            item["org_id"] for item in (db.query(
                "SELECT org_id FROM school_org_member WHERE user_id = %s AND status = 1",
                (user["id"],),
            ) or [])
        ],
    }
