"""物业子系统会话读取：与平台共用 user_id 签名 Cookie。"""
from functools import wraps

from flask import g, jsonify, session

import db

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


def require_login(handler):
    """未登录返回 401；登录后注入 g.property_user。"""

    @wraps(handler)
    def wrapper(*args, **kwargs):
        user = current_user()
        if not user:
            return jsonify({"code": 1, "msg": "未登录或登录已过期", "data": None}), 401
        # 与平台共用 g.user，便于直接复用 core.security / core.audit 的权限与范围工具。
        g.user = user
        g.property_user = user
        return handler(*args, **kwargs)

    return wrapper
