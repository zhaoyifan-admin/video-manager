"""系统基座接口：菜单树、权限码、P1 组织权限与 P2 基础设施 CRUD。

所有子接口共用 /api/system 前缀；业务子模块按资源拆蓝图，URL 前缀保持 P0 约定。
"""
from flask import Blueprint, g

from auth import current_user, require_login
from responses import ok
from ...rbac import load_identity, load_menus
from ...security import dept_scope
from .support import pwd_policy
from .users import bp as users_bp
from .customers import bp as customers_bp
from .customer_auth import bp as customer_auth_bp
from .roles import bp as roles_bp
from .menus import bp as menus_bp, home_code_for
from .components import bp as components_bp
from .departments import bp as departments_bp
from .posts import bp as posts_bp
from .subsystems import bp as subsystems_bp
from .dictionaries import bp as dictionaries_bp
from .configs import bp as configs_bp
from .notices import bp as notices_bp
from .languages import bp as languages_bp
from .option_files import bp as option_files_bp

bp = Blueprint("system", __name__, url_prefix="/api/system")


@bp.get("/menus")
@require_login
def menus():
    """当前用户可见菜单树，供前端动态路由与侧栏渲染。"""
    return ok({
        "items": load_menus(current_user()),
        "homeCode": home_code_for("main"),
    })


@bp.get("/permissions")
@require_login
def permissions():
    """当前用户权限码集合；'*' 表示全量权限。"""
    identity = load_identity(current_user())
    return ok({"roles": identity["roles"], "items": identity["permissions"]})


@bp.get("/security-policy")
@require_login
def security_policy():
    """当前密码策略；列表接口也会下发，单独暴露便于前端表单校验。"""
    return ok(pwd_policy())


@bp.get("/options")
@require_login
@dept_scope()
def options():
    """用户/角色表单的候选项：部门（树形）、岗位、角色（部门受数据范围约束）。"""
    import db
    dept_where = "enabled_flag = 1"
    dept_args: list[int] = []
    if not g.scope_dept_all:
        ids = g.scope_dept_ids or [0]
        dept_where += f" AND id IN ({','.join(['%s'] * len(ids))})"
        dept_args = ids
    dept_rows = db.query(
        f"SELECT id, dept_code, dept_name, parent_id FROM sys_dept WHERE {dept_where} "
        "ORDER BY sort_no, id", dept_args
    )
    # 组装部门树：数据范围裁剪后父节点可能不在结果集中，此时把该节点提升为根，避免丢失选项。
    dept_nodes = {
        row["id"]: {
            "id": row["id"],
            "code": row["dept_code"],
            "name": row["dept_name"],
            "parentId": row["parent_id"] or 0,
            "children": [],
        }
        for row in dept_rows
    }
    departments: list[dict] = []
    for row in dept_rows:
        node = dept_nodes[row["id"]]
        parent = dept_nodes.get(row["parent_id"])
        if parent and parent["id"] != node["id"]:
            parent["children"].append(node)
        else:
            departments.append(node)
    return ok({
        "departments": departments,
        "posts": [
            {"id": row["id"], "code": row["post_code"], "name": row["post_name"]}
            for row in db.query(
                "SELECT id, post_code, post_name FROM sys_post WHERE enabled_flag = 1 "
                "ORDER BY sort_no, id"
            )
        ],
        "roles": [
            {"code": row["role_code"], "name": row["role_name"], "builtIn": bool(row["built_in"])}
            for row in db.query(
                "SELECT role_code, role_name, built_in FROM sys_role WHERE status = 1 "
                # ⚖️ 子系统隐私红线：主系统表单选项只下发「主系统建立」的角色
                # （created_scope='main'，平台自用 + 代客户建的子系统归属角色）。
                # 客户/子系统自建角色（created_scope=子系统编码）是子系统私有数据，
                # 一律不下发；用户分配候选按归属客户走 /roles/options 过滤。
                "AND COALESCE(NULLIF(created_scope, ''), 'main') = 'main' "
                "ORDER BY sort_no, id"
            )
        ],
    })


# P1 业务子蓝图：路径分别为 /users、/roles、/menus、/departments、/posts。
bp.register_blueprint(users_bp, url_prefix="/users")
bp.register_blueprint(customers_bp, url_prefix="/customers")
bp.register_blueprint(customer_auth_bp, url_prefix="/customers")
bp.register_blueprint(roles_bp, url_prefix="/roles")
bp.register_blueprint(menus_bp, url_prefix="/menus")
bp.register_blueprint(components_bp, url_prefix="/components")
bp.register_blueprint(departments_bp, url_prefix="/departments")
bp.register_blueprint(posts_bp, url_prefix="/posts")
bp.register_blueprint(subsystems_bp, url_prefix="/subsystems")

# P2 基础设施：字典 / 参数 / 通知的子蓝图内部已声明完整路径，不再追加前缀。
bp.register_blueprint(dictionaries_bp)
bp.register_blueprint(configs_bp)
bp.register_blueprint(notices_bp)
bp.register_blueprint(languages_bp)
bp.register_blueprint(option_files_bp, url_prefix="/option-files")
