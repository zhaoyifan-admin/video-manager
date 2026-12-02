"""当前登录用户与权限：物业前端据此生成可见侧栏与按钮。"""
from flask import Blueprint

from core.rbac import load_identity
from core.customer_context import customer_id_of, sub_permissions

from ..auth import current_user
from ..responses import fail, ok

bp = Blueprint("property_auth", __name__, url_prefix="/api/auth")


@bp.get("/me")
def me():
    user = current_user()
    if not user:
        return fail("未登录", 401)
    identity = load_identity(user)
    return ok({
        "id": user["id"],
        "username": user["username"],
        "role": user.get("role") or "user",
        "avatar": user.get("avatar") or "",
        "roles": identity["roles"],
        "permissions": identity["permissions"],
        "customerId": customer_id_of(user),
        "subPermissions": sub_permissions(user),
    })
