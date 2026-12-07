"""校务子系统的功能权限校验装饰器。

与物业 `backend/property/common.py:require_perm` 同构，但放在校务自己的
`core` 包下，避免跨子系统依赖。权限判定直接复用平台内核
`backend/core/security.py:has_permission`——它按 `sys_user_role` →
`sys_role_menu` → `sys_menu.permission_code` 取当前用户的权限码集合，
`"*"` 视为全量（平台超管）。

约定：
- 装饰器必须在 `@require_login` 之后使用（依赖 `g.user`）；
- 权限码沿用 `sys_menu.permission_code` 的命名，校务段为 `school:system:*`；
- 越权返回 403，响应体遵循铁律 B1（`code=1`，HTTP 状态码独立）。
"""
from __future__ import annotations

from functools import wraps

from flask import g

from core.security import has_permission

from .responses import fail


def require_perm(code: str):
    """功能权限校验：要求当前用户持有指定权限码。

    `code` 必须是 `sys_menu.permission_code` 中已登记的权限码，
    不接受请求参数拼接，避免越权探测。
    """

    def decorator(handler):
        @wraps(handler)
        def wrapper(*args, **kwargs):
            if not has_permission(getattr(g, "user", None), code):
                return fail(f"需要权限：{code}", status=403)
            return handler(*args, **kwargs)

        return wrapper

    return decorator
