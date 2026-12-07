"""物业子系统自有权限管理：菜单只读、角色自建、账号只分配角色。

菜单由主系统在「菜单管理」按 sub_code 建立；账号由主系统用户管理建立。
本蓝图只提供本系统范围的角色 CRUD 与授权，越权 id 在内核层一律丢弃。
"""
from flask import Blueprint, g, request

from core import subsystem_admin as admin
from core.customer_context import customer_id_of

from ..auth import require_login
from ..common import require_perm
from ..responses import fail, ok

bp = Blueprint("property_system_admin", __name__, url_prefix="/api/system-admin")

SUB_CODE = "property"


def _cid():
    return customer_id_of(g.user) or 1


def _body():
    return request.get_json(silent=True) or {}


@bp.get("/menus")
@require_login
@require_perm("property:system:menu:list")
def list_menus():
    return ok({"items": admin.menu_tree(SUB_CODE)})


@bp.get("/menus/roles")
@require_login
@require_perm("property:system:menu:assign")
def menu_assign_roles():
    """菜单页权限分配的角色下拉：仅本系统角色。"""
    return ok({"items": admin.list_roles(SUB_CODE, _cid())})


@bp.get("/menus/assign")
@require_login
@require_perm("property:system:menu:assign")
def menu_assign_view():
    role_id = request.args.get("roleId", "")
    if not role_id.isdigit():
        return fail("请选择角色", 400)
    items, err = admin.role_menus(SUB_CODE, _cid(), int(role_id))
    if err:
        return fail(err, 400)
    return ok({"items": items})


@bp.put("/menus/assign")
@require_login
@require_perm("property:system:menu:assign")
def menu_assign_save():
    body = _body()
    role_id = body.get("roleId")
    if not str(role_id or "").isdigit():
        return fail("请选择角色", 400)
    _, err = admin.assign_menus(SUB_CODE, _cid(), int(role_id), body.get("menuIds"))
    if err:
        return fail(err, 400)
    return ok({"roleId": int(role_id)})


@bp.get("/roles")
@require_login
@require_perm("property:system:role:list")
def list_roles():
    return ok({"items": admin.list_roles(SUB_CODE, _cid(), request.args.get("keyword", ""))})


@bp.post("/roles")
@require_login
@require_perm("property:system:role:create")
def create_role():
    role_id, err = admin.create_role(SUB_CODE, _cid(), _body())
    if err:
        return fail(err, 400)
    return ok({"id": role_id})


@bp.put("/roles/<int:role_id>")
@require_login
@require_perm("property:system:role:update")
def update_role(role_id):
    _, err = admin.update_role(SUB_CODE, _cid(), role_id, _body())
    if err:
        return fail(err, 400)
    return ok({"id": role_id})


@bp.delete("/roles/<int:role_id>")
@require_login
@require_perm("property:system:role:delete")
def delete_role(role_id):
    _, err = admin.delete_role(SUB_CODE, _cid(), role_id)
    if err:
        return fail(err, 400)
    return ok({"id": role_id})


@bp.get("/roles/<int:role_id>/menus")
@require_login
@require_perm("property:system:role:list")
def role_menus(role_id):
    items, err = admin.role_menus(SUB_CODE, _cid(), role_id)
    if err:
        return fail(err, 400)
    return ok({"items": items})


@bp.put("/roles/<int:role_id>/menus")
@require_login
@require_perm("property:system:role:assign")
def assign_menus(role_id):
    _, err = admin.assign_menus(SUB_CODE, _cid(), role_id, _body().get("menuIds"))
    if err:
        return fail(err, 400)
    return ok({"roleId": role_id})


@bp.get("/users")
@require_login
@require_perm("property:system:user:list")
def list_users():
    return ok({"items": admin.list_users(SUB_CODE, _cid(), request.args.get("keyword", ""))})


@bp.post("/users")
@require_login
@require_perm("property:system:user:create")
def create_user():
    user_id, err = admin.create_user(SUB_CODE, _cid(), _body())
    if err:
        return fail(err, 400)
    return ok({"id": user_id})


@bp.put("/users/<int:user_id>")
@require_login
@require_perm("property:system:user:update")
def update_user(user_id):
    _, err = admin.update_user(SUB_CODE, _cid(), user_id, _body())
    if err:
        return fail(err, 400)
    return ok({"id": user_id})


@bp.delete("/users/<int:user_id>")
@require_login
@require_perm("property:system:user:delete")
def delete_user(user_id):
    _, err = admin.delete_user(SUB_CODE, _cid(), user_id)
    if err:
        return fail(err, 400)
    return ok({"id": user_id})


@bp.post("/users/<int:user_id>/reset-password")
@require_login
@require_perm("property:system:user:reset-pwd")
def reset_user_password(user_id):
    _, err = admin.reset_password(SUB_CODE, _cid(), user_id, _body().get("password"))
    if err:
        return fail(err, 400)
    return ok({"id": user_id})


@bp.get("/users/<int:user_id>/roles")
@require_login
@require_perm("property:system:user:list")
def user_roles(user_id):
    items, err = admin.user_roles(SUB_CODE, _cid(), user_id)
    if err:
        return fail(err, 400)
    return ok({"items": items})


@bp.put("/users/<int:user_id>/roles")
@require_login
@require_perm("property:system:user:assign")
def assign_user_roles(user_id):
    _, err = admin.assign_user_roles(SUB_CODE, _cid(), user_id, _body().get("roleIds"), g.user)
    if err:
        return fail(err, 400)
    return ok({"userId": user_id})
