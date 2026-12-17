"""物业子系统会话读取：与平台共用 user_id 签名 Cookie。"""
from functools import wraps

from flask import g, jsonify, session

import db

SESSION_KEY = "user_id"
SESSION_TOKEN_KEY = "session_token"

#: 同账号互踢提示（与平台 video/auth.py 口径一致）
KICKED_MSG = "您的账号已在其他设备登录，您已被迫下线"


def current_user():
    """读取当前登录用户；未登录或被新登录互踢返回 None。"""
    user_id = session.get(SESSION_KEY)
    if not user_id:
        return None
    user = db.query(
        "SELECT id, username, role, avatar, session_token FROM users WHERE id = %s",
        (user_id,),
        one=True,
    )
    if not user:
        return None
    # 同账号互踢：库中令牌已被新登录刷新而本会话持旧令牌 → 下线（空令牌为旧版兼容）
    if (user.get("session_token") or "") and session.get(SESSION_TOKEN_KEY) != user["session_token"]:
        return None
    return user


def require_login(handler):
    """未登录返回 401；登录后注入 g.property_user。"""

    @wraps(handler)
    def wrapper(*args, **kwargs):
        user = current_user()
        if not user:
            # 会话残留 user_id 但令牌失配 → 被新登录踢下线，前端弹下线提示
            if session.get(SESSION_KEY):
                return jsonify({"code": 1, "msg": KICKED_MSG, "kicked": True, "data": None}), 401
            return jsonify({"code": 1, "msg": "未登录或登录已过期", "data": None}), 401
        # 与平台共用 g.user，便于直接复用 core.security / core.audit 的权限与范围工具。
        g.user = user
        g.property_user = user
        return handler(*args, **kwargs)

    return wrapper
