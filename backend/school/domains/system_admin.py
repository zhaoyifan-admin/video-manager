"""校务子系统自有权限管理：菜单只读、角色自建、账号只分配角色。

与物业 `backend/property/routes/system_admin.py` 同构，但独立实现于校务包内
（校务与物业不互相依赖）。内核逻辑完全复用平台
`backend/core/subsystem_admin.py`，越权 id 在内核层一律丢弃。

边界（与用户确认的口径一致）：
- 菜单由主系统建立：本蓝图只读返回 sub_code='school' 的菜单树；
- 管理账号由主系统创建分配（users.is_subsystem_admin=1）：子系统侧只读；
- 子系统可自建/编辑本系统角色，可增删查改本系统用户（users.sub_code='school'）；
- 授权范围严格隔离：角色只能勾本子系统菜单，账号只能分配本子系统角色。
"""
from __future__ import annotations

from flask import Blueprint, g, request

from core import subsystem_admin as admin
from core.customer_context import customer_id_of
from core.modules.system.support import page_args, pwd_policy

from ..auth import require_login
from ..core.responses import fail, ok
from ..core.security import require_perm

bp = Blueprint("school_system_admin", __name__)

SUB_CODE = "school"


def _cid() -> int:
    """当前用户所属客户 id（租户隔离的唯一依据）。"""
    return customer_id_of(g.user) or 1


def _body() -> dict:
    return request.get_json(silent=True) or {}


# ---------------------------------------------------------------------------
# 菜单（只读 + 角色授权）
# ---------------------------------------------------------------------------

@bp.get("/menus")
@require_login
@require_perm("school:system:menu:list")
def list_menus():
    """本系统菜单树（DIR/MENU/BUTTON），供菜单管理页展示与角色勾选。"""
    return ok({"items": admin.menu_tree(SUB_CODE)})


@bp.get("/menus/assign")
@require_login
@require_perm("school:system:menu:assign")
def menu_assign_view():
    role_id = request.args.get("roleId", "")
    if not role_id.isdigit():
        return fail("请选择角色")
    items, err = admin.role_menus(SUB_CODE, _cid(), int(role_id))
    if err:
        return fail(err)
    return ok({"items": items})


@bp.put("/menus/assign")
@require_login
@require_perm("school:system:menu:assign")
def menu_assign_save():
    body = _body()
    role_id = body.get("roleId")
    if not str(role_id or "").isdigit():
        return fail("请选择角色")
    _, err = admin.assign_menus(SUB_CODE, _cid(), int(role_id), body.get("menuIds"))
    if err:
        return fail(err)
    return ok({"roleId": int(role_id)})


# ---------------------------------------------------------------------------
# 角色
# ---------------------------------------------------------------------------

@bp.get("/roles")
@require_login
@require_perm("school:system:role:list")
def list_roles():
    """角色列表（分页，与主系统 /api/system/roles 契约一致）：
    本客户自建角色 + 登记启用给本客户的角色，按 sub_code 收口。"""
    page, size = page_args()
    result = admin.list_roles_paged(
        SUB_CODE, _cid(), request.args.get("keyword", ""), page, size
    )
    return ok({
        **result,
        "page": page,
        "pageSize": size,
    })


@bp.post("/roles")
@require_login
@require_perm("school:system:role:create")
def create_role():
    role_id, err = admin.create_role(SUB_CODE, _cid(), _body())
    if err:
        return fail(err)
    return ok({"id": role_id})


@bp.put("/roles/<int:role_id>")
@require_login
@require_perm("school:system:role:update")
def update_role(role_id: int):
    _, err = admin.update_role(SUB_CODE, _cid(), role_id, _body())
    if err:
        return fail(err)
    return ok({"id": role_id})


@bp.delete("/roles/<int:role_id>")
@require_login
@require_perm("school:system:role:delete")
def delete_role(role_id: int):
    _, err = admin.delete_role(SUB_CODE, _cid(), role_id)
    if err:
        return fail(err)
    return ok({"id": role_id})


@bp.get("/roles/<int:role_id>/menus")
@require_login
@require_perm("school:system:role:list")
def role_menus(role_id: int):
    items, err = admin.role_menus(SUB_CODE, _cid(), role_id)
    if err:
        return fail(err)
    return ok({"items": items})


@bp.put("/roles/<int:role_id>/menus")
@require_login
@require_perm("school:system:role:assign")
def assign_menus(role_id: int):
    _, err = admin.assign_menus(SUB_CODE, _cid(), role_id, _body().get("menuIds"))
    if err:
        return fail(err)
    return ok({"roleId": role_id})


# ---------------------------------------------------------------------------
# 用户
# ---------------------------------------------------------------------------

@bp.get("/users")
@require_login
@require_perm("school:system:account:list")
def list_users():
    """账号列表（分页，与主系统 /api/system/users 契约一致）：
    主系统分配的管理账号（只读）+ 本系统自建用户；随列表下发密码策略供前端校验。"""
    page, size = page_args()
    result = admin.list_users_paged(
        SUB_CODE, _cid(), request.args.get("keyword", ""), page, size
    )
    return ok({
        **result,
        "page": page,
        "pageSize": size,
        "pwdPolicy": pwd_policy(),
    })


@bp.post("/users")
@require_login
@require_perm("school:system:account:create")
def create_user():
    user_id, err = admin.create_user(SUB_CODE, _cid(), _body())
    if err:
        return fail(err)
    return ok({"id": user_id})


@bp.put("/users/<int:user_id>")
@require_login
@require_perm("school:system:account:update")
def update_user(user_id: int):
    _, err = admin.update_user(SUB_CODE, _cid(), user_id, _body())
    if err:
        return fail(err)
    return ok({"id": user_id})


@bp.delete("/users/<int:user_id>")
@require_login
@require_perm("school:system:account:delete")
def delete_user(user_id: int):
    _, err = admin.delete_user(SUB_CODE, _cid(), user_id)
    if err:
        return fail(err)
    return ok({"id": user_id})


@bp.post("/users/<int:user_id>/reset-password")
@require_login
@require_perm("school:system:account:reset-pwd")
def reset_user_password(user_id: int):
    _, err = admin.reset_password(SUB_CODE, _cid(), user_id, _body().get("password"))
    if err:
        return fail(err)
    return ok({"id": user_id})


@bp.get("/users/<int:user_id>/roles")
@require_login
@require_perm("school:system:account:list")
def user_roles(user_id: int):
    items, err = admin.user_roles(SUB_CODE, _cid(), user_id)
    if err:
        return fail(err)
    return ok({"items": items})


@bp.put("/users/<int:user_id>/roles")
@require_login
@require_perm("school:system:account:assign")
def assign_user_roles(user_id: int):
    _, err = admin.assign_user_roles(SUB_CODE, _cid(), user_id, _body().get("roleIds"), g.user)
    if err:
        return fail(err)
    return ok({"userId": user_id})
