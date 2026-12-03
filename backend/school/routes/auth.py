"""校务身份接口：复用平台统一会话，不下发独立账号体系。"""
from flask import Blueprint, session

from ..auth import current_user, profile_of
from ..responses import fail, ok

bp = Blueprint("school_auth", __name__, url_prefix="/api/auth")


@bp.get("/me")
def me():
    user = current_user()
    if not user:
        return fail("未登录", 401)
    return ok(profile_of(user))


@bp.post("/logout")
def logout():
    """清签名会话；平台与所有子系统共享同一 Cookie。"""
    session.clear()
    return ok({"logout": True})
