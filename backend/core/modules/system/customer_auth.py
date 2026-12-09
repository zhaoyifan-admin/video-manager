"""跨系统权限配置：按「客户 + 子系统」隔离的角色授权树与保存。

核心约束：
1. 可添加角色源 = 本客户自建角色 + 平台超级管理员（内置 admin，全局通行）；
   添加/移除只写 sys_customer_role 登记，绝不触碰 sys_role 全局定义与其他客户授权；
2. 菜单树 SQL 强制按 sub_code 过滤，杜绝跨系统菜单混入；
3. 保存只替换当前 (customer_id, role_id) 在该 sub_code 下的 sys_role_menu 行，
   不触碰其他客户或该角色在其他子系统的授权；
4. 审计上下文写入 g.audit_*，由 after_request 统一落库。
"""
from flask import Blueprint, g, request

import db
from auth import require_login
from responses import fail, ok
from core.security import require_perm
from .customers import _guard
from .support import bump_permission_version, get_conn

bp = Blueprint("system_customer_auth", __name__)

AUDIT_PERMISSION = "system:customer:auth:save"

# 主系统正式标识 main；历史空串菜单归并为它。
SUB_CODE_SQL = "COALESCE(NULLIF(%s, ''), 'main')"


# 平台超级管理员：唯一可跨客户登记引入的内置角色（归属平台运营方 customer_id=1）。
PLATFORM_ADMIN_SQL = "(r.customer_id = 1 AND r.role_code = 'admin' AND r.built_in = 1)"


def _customer_role(customer_id, role_id):
    """目标客户可配置的角色：本客户自建角色，或登记启用给本客户的外部角色。

    ⚖️ 子系统隐私红线：子系统管理员自建的角色（created_scope=子系统编码）
    不在主系统可配置范围，即使被登记也一律不可见、不可操作。
    """
    return db.query(
        "SELECT r.id, r.role_code, r.role_name, r.built_in, r.status, "
        "CASE WHEN r.customer_id = %s THEN 'own' ELSE 'template' END AS role_kind "
        "FROM sys_role r WHERE r.id = %s AND r.status = 1 "
        "AND COALESCE(r.created_scope, 'main') = 'main' "
        "AND (r.customer_id = %s OR EXISTS "
        "  (SELECT 1 FROM sys_customer_role cr WHERE cr.customer_id = %s "
        "   AND cr.role_id = r.id AND cr.enabled_flag = 1))",
        (customer_id, role_id, customer_id, customer_id), one=True,
    )


def _subsystem_enabled(sub_code):
    return db.query(
        "SELECT id FROM sys_subsystem WHERE sub_code = %s AND enabled_flag = 1",
        (sub_code,), one=True,
    )


def _subscribed(customer_id, sub_code):
    return db.query(
        "SELECT id FROM sys_customer_subsystem WHERE customer_id = %s AND sub_code = %s "
        "AND enabled_flag = 1 AND (expires_at IS NULL OR expires_at > NOW())",
        (customer_id, sub_code), one=True,
    ) is not None


def _assigned_user_count(customer_id, role_id):
    """该客户下仍分配此角色的账号数；删除角色前必须清零。"""
    row = db.query(
        "SELECT COUNT(*) c FROM sys_user_role ur JOIN users u ON u.id = ur.user_id "
        "WHERE ur.role_id = %s AND u.customer_id = %s",
        (role_id, customer_id), one=True,
    )
    return int(row["c"]) if row else 0


def _parse_menu_ids(value):
    """归一化菜单 ID：正整数、去重、保序；非法输入返回错误信息。"""
    if not isinstance(value, list):
        return None, "menuIds 必须是数组"
    ids: list[int] = []
    for item in value:
        if not str(item).isdigit():
            return None, "menuIds 只能是正整数"
        menu_id = int(item)
        if menu_id > 0 and menu_id not in ids:
            ids.append(menu_id)
    return ids, None


def _menu_brief(row):
    return {
        "id": row["id"],
        "code": row["menu_code"],
        "title": row["title"],
    }


@bp.get("/<int:customer_id>/roles")
@require_login
@require_perm("system:customer:auth:view")
def customer_roles(customer_id):
    """已添加的角色：登记启用给本客户的角色 + 本客户自建角色。"""
    if _guard(customer_id) is None:
        return fail("无权访问其他客户", 403)
    rows = db.query(
        "SELECT r.id, r.role_code, r.role_name, r.built_in, r.status, r.sort_no, "
        "COALESCE(NULLIF(r.sub_code, ''), 'main') AS sub_code, "
        "CASE WHEN r.customer_id = %s THEN 'own' ELSE 'template' END AS role_kind, "
        "COALESCE(cr.data_scope, r.data_scope) AS data_scope "
        "FROM sys_role r "
        "JOIN sys_customer_role cr ON cr.role_id = r.id AND cr.customer_id = %s "
        "AND cr.enabled_flag = 1 "
        "WHERE r.status = 1 AND COALESCE(r.created_scope, 'main') = 'main' "
        "ORDER BY (r.customer_id <> %s) DESC, r.sort_no, r.id",
        (customer_id, customer_id, customer_id),
    )
    return ok({"customerId": customer_id, "items": [{
        "id": row["id"],
        "code": row["role_code"],
        "name": row["role_name"],
        "subCode": row["sub_code"],
        "dataScope": row["data_scope"],
        "builtIn": bool(row["built_in"]),
        "roleKind": row["role_kind"],
        "enabled": bool(row["status"]),
    } for row in rows]})


@bp.get("/<int:customer_id>/roles/available")
@require_login
@require_perm("system:customer:auth:view")
def available_customer_roles(customer_id):
    """可添加的角色：本客户自建角色 + 平台超级管理员，排除已登记到本客户的。"""
    if _guard(customer_id) is None:
        return fail("无权访问其他客户", 403)
    rows = db.query(
        f"SELECT r.id, r.role_code, r.role_name, r.customer_id, "
        f"CASE WHEN r.customer_id = %s THEN 'own' ELSE 'template' END AS role_kind "
        f"FROM sys_role r "
        f"WHERE r.status = 1 AND COALESCE(r.created_scope, 'main') = 'main' "
        f"AND (r.customer_id = %s OR {PLATFORM_ADMIN_SQL}) "
        f"AND NOT EXISTS (SELECT 1 FROM sys_customer_role cr "
        f"  WHERE cr.customer_id = %s AND cr.role_id = r.id) "
        f"ORDER BY (r.customer_id <> %s) DESC, r.sort_no, r.id",
        (customer_id, customer_id, customer_id, customer_id),
    )
    return ok({"customerId": customer_id, "items": [{
        "id": row["id"], "code": row["role_code"], "name": row["role_name"],
        "roleKind": row["role_kind"],
    } for row in rows]})


@bp.post("/<int:customer_id>/roles")
@require_login
@require_perm("system:customer:auth:save")
def add_customer_role(customer_id):
    """登记一个角色供本客户使用：源为主系统模板或本客户自建，只写客户维度登记。"""
    if _guard(customer_id) is None:
        return fail("无权配置其他客户", 403)
    data = request.get_json(silent=True) or {}
    role_id = data.get("roleId")
    if not str(role_id or "").isdigit():
        return fail("请选择要添加的角色")
    role_id = int(role_id)
    role = db.query(
        f"SELECT r.data_scope, r.sort_no, r.customer_id FROM sys_role r WHERE r.id = %s "
        f"AND r.status = 1 AND COALESCE(r.created_scope, 'main') = 'main' "
        f"AND (r.customer_id = %s OR {PLATFORM_ADMIN_SQL})",
        (role_id, customer_id), one=True,
    )
    if not role:
        return fail("角色不存在、已停用或不属于本客户", 404)
    role_kind = "own" if int(role["customer_id"]) == int(customer_id) else "template"
    if db.query(
        "SELECT id FROM sys_customer_role WHERE customer_id = %s AND role_id = %s",
        (customer_id, role_id), one=True,
    ):
        return fail("该角色已添加")
    conn = get_conn()
    try:
        conn.execute(
            "INSERT INTO sys_customer_role "
            "(customer_id, role_id, role_kind, data_scope, sort_no, enabled_flag) "
            "VALUES (%s, %s, %s, %s, %s, 1)",
            (customer_id, role_id, role_kind, role["data_scope"], role["sort_no"]),
        )
        bump_permission_version(conn)
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    g.audit_customer_id = customer_id
    g.audit_sub_code = "main"
    g.audit_permission_code = AUDIT_PERMISSION
    return ok({"customerId": customer_id, "id": role_id})


@bp.delete("/<int:customer_id>/roles/<int:role_id>")
@require_login
@require_perm("system:customer:auth:save")
def remove_customer_role(customer_id, role_id):
    """从本客户已添加的角色中移除：只清客户维度登记与授权，绝不删除 sys_role。"""
    if _guard(customer_id) is None:
        return fail("无权配置其他客户", 403)
    role = db.query(
        "SELECT r.id FROM sys_role r "
        "JOIN sys_customer_role cr ON cr.role_id = r.id AND cr.customer_id = %s "
        "AND cr.enabled_flag = 1 "
        "WHERE r.id = %s AND r.status = 1 AND COALESCE(r.created_scope, 'main') = 'main'",
        (customer_id, role_id), one=True,
    )
    if not role:
        return fail("该角色不在本客户已添加的角色中", 404)
    assigned = _assigned_user_count(customer_id, role_id)
    if assigned:
        return fail(f"该角色已分配给 {assigned} 个账号，请先调整用户角色", 400)
    conn = get_conn()
    try:
        conn.execute(
            "DELETE FROM sys_role_menu WHERE customer_id = %s AND role_id = %s",
            (customer_id, role_id),
        )
        conn.execute(
            "DELETE FROM sys_role_dept WHERE customer_id = %s AND role_id = %s",
            (customer_id, role_id),
        )
        conn.execute(
            "DELETE FROM sys_customer_role WHERE customer_id = %s AND role_id = %s",
            (customer_id, role_id),
        )
        bump_permission_version(conn)
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    g.audit_customer_id = customer_id
    g.audit_sub_code = "main"
    g.audit_permission_code = AUDIT_PERMISSION
    return ok({"customerId": customer_id, "id": role_id})


@bp.get("/<int:customer_id>/subsystems/<sub_code>/permissions")
@require_login
@require_perm("system:customer:auth:view")
def customer_permissions(customer_id, sub_code):
    """角色在该子系统下的授权树；SQL 强制 sub_code 过滤。"""
    if _guard(customer_id) is None:
        return fail("无权访问其他客户", 403)
    role_id = request.args.get("roleId")
    if not str(role_id or "").isdigit():
        return fail("roleId 无效")
    role_id = int(role_id)
    if not _customer_role(customer_id, role_id):
        return fail("角色不属于该客户", 404)
    # ⚖️ 归属口径封闭：主系统菜单切片仅平台运营方可查看（与保存白名单一致）。
    if sub_code == "main" and customer_id != 1:
        return fail("主系统菜单仅平台运营方可配置", 403)
    rows = db.query(
        "SELECT m.id, m.menu_code, m.menu_type, m.title, m.parent_id, m.permission_code, "
        "CASE WHEN rm.role_id IS NULL THEN 0 ELSE 1 END AS granted "
        "FROM sys_menu m LEFT JOIN sys_role_menu rm "
        "ON rm.menu_id = m.id AND rm.role_id = %s AND rm.customer_id = %s "
        f"WHERE m.status = 1 AND {SUB_CODE_SQL % 'm.sub_code'} = %s "
        "ORDER BY m.sort_no, m.id", (role_id, customer_id, sub_code),
    )
    return ok({
        "customerId": customer_id,
        "subCode": sub_code,
        "roleId": role_id,
        "items": [{
            "id": row["id"],
            "code": row["menu_code"],
            "type": row["menu_type"],
            "title": row["title"],
            "parentId": row["parent_id"],
            "permission": row["permission_code"],
            "granted": bool(row["granted"]),
        } for row in rows],
    })


@bp.put("/<int:customer_id>/subsystems/<sub_code>/permissions")
@require_login
@require_perm("system:customer:auth:save")
def save_customer_permissions(customer_id, sub_code):
    """单事务替换该角色在目标子系统下的授权，其他子系统保持原样。"""
    if _guard(customer_id) is None:
        return fail("无权配置其他客户", 403)
    # ⚖️ 归属口径封闭（2026-12-09）：主系统菜单是平台运营方（customer_id=1）专属
    # 范畴——其他客户（含登记给客户的超级管理员）只允许配置订阅系统菜单。
    if sub_code == "main" and customer_id != 1:
        return fail("主系统菜单仅平台运营方可配置", 403)
    # 主系统不是订阅项（sys_subsystem 无 main 占位行），与分组授权树口径一致：始终可保存。
    if sub_code != "main":
        if not _subsystem_enabled(sub_code):
            return fail("子系统不存在或已停用", 400)
        if not _subscribed(customer_id, sub_code):
            return fail("客户未订阅该子系统，无法配置权限", 400)
    data = request.get_json(silent=True) or {}
    role_id = data.get("roleId")
    if not str(role_id or "").isdigit():
        return fail("roleId 无效")
    role_id = int(role_id)
    if not _customer_role(customer_id, role_id):
        return fail("角色不属于该客户", 404)
    ids, error = _parse_menu_ids(data.get("menuIds"))
    if error:
        return fail(error)
    if ids:
        marks = ",".join(["%s"] * len(ids))
        rows = db.query(
            f"SELECT id FROM sys_menu WHERE status = 1 AND id IN ({marks}) "
            f"AND {SUB_CODE_SQL % 'sub_code'} = %s",
            tuple(ids) + (sub_code,),
        )
        valid = {row["id"] for row in rows}
        invalid = [menu_id for menu_id in ids if menu_id not in valid]
        if invalid:
            return fail(
                f"菜单不属于 {sub_code} 或已停用：{', '.join(str(i) for i in invalid[:5])}"
            )
    conn = get_conn()
    try:
        # 只删除本客户、本角色、本子系统的授权行，避免清掉其他客户或视频/物业等系统的按钮权限。
        conn.execute(
            "DELETE FROM sys_role_menu WHERE role_id = %s AND customer_id = %s AND menu_id IN ("
            f"SELECT id FROM sys_menu WHERE {SUB_CODE_SQL % 'sub_code'} = %s)",
            (role_id, customer_id, sub_code),
        )
        for menu_id in ids:
            conn.execute(
                "INSERT INTO sys_role_menu (customer_id, role_id, menu_id) VALUES (%s, %s, %s)",
                (customer_id, role_id, menu_id),
            )
        bump_permission_version(conn)
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    g.audit_customer_id = customer_id
    g.audit_sub_code = sub_code
    g.audit_permission_code = AUDIT_PERMISSION
    return ok({
        "customerId": customer_id,
        "subCode": sub_code,
        "roleId": role_id,
        "count": len(ids),
    })


@bp.get("/<int:customer_id>/audit-preview")
@require_login
@require_perm("system:customer:auth:view")
def auth_audit_preview(customer_id):
    """只读预览：审计三元组 + 将新增/移除的菜单，不写库。"""
    if _guard(customer_id) is None:
        return fail("无权访问其他客户", 403)
    body = request.get_json(silent=True) or {}
    sub_code = str(request.args.get("subCode") or body.get("subCode") or "").strip()
    role_id = request.args.get("roleId") or body.get("roleId")
    if not str(role_id or "").isdigit():
        return fail("roleId 无效")
    role_id = int(role_id)
    if not _customer_role(customer_id, role_id):
        return fail("角色不属于该客户", 404)
    raw = request.args.get("menuIds")
    if raw is None and "menuIds" in body:
        value = body["menuIds"]
        raw_ids = value if isinstance(value, list) else str(value).split(",")
    else:
        raw_ids = [part for part in str(raw or "").split(",") if part]
    ids, error = _parse_menu_ids(raw_ids)
    if error:
        return fail(error)
    menu_rows = db.query(
        "SELECT id, menu_code, title FROM sys_menu "
        f"WHERE status = 1 AND {SUB_CODE_SQL % 'sub_code'} = %s ORDER BY sort_no, id",
        (sub_code,),
    ) or []
    menus = {row["id"]: row for row in menu_rows}
    current_rows = db.query(
        "SELECT rm.menu_id FROM sys_role_menu rm JOIN sys_menu m ON m.id = rm.menu_id "
        f"WHERE rm.role_id = %s AND rm.customer_id = %s AND {SUB_CODE_SQL % 'm.sub_code'} = %s",
        (role_id, customer_id, sub_code),
    ) or []
    current = {row["menu_id"] for row in current_rows}
    wanted = set(ids)
    return ok({
        "customerId": customer_id,
        "subCode": sub_code,
        "roleId": role_id,
        "audit": {
            "module": "system:customer:auth",
            "action": "update",
            "customerId": customer_id,
            "subCode": sub_code,
            "permissionCode": AUDIT_PERMISSION,
        },
        "added": [_menu_brief(menus[i]) for i in ids if i in menus and i not in current],
        "removed": [_menu_brief(menus[i]) for i in sorted(current) if i in menus and i not in wanted],
        "unchangedCount": len(wanted & current),
        "warnings": ([] if sub_code == "main" or _subscribed(customer_id, sub_code)
                     else [f"客户尚未订阅 {sub_code}，保存前需先开通订阅"]),
    })


@bp.get("/<int:customer_id>/roles/<int:role_id>/scope")
@require_login
@require_perm("system:customer:auth:view")
def customer_role_scope(customer_id, role_id):
    """按客户维度读取角色数据范围与授权部门（模板角色不污染全局定义）。"""
    if _guard(customer_id) is None:
        return fail("无权访问其他客户", 403)
    role = _customer_role(customer_id, role_id)
    if not role:
        return fail("角色不属于该客户", 404)
    reg = db.query(
        "SELECT data_scope FROM sys_customer_role WHERE customer_id = %s AND role_id = %s",
        (customer_id, role_id), one=True,
    )
    # 模板角色的数据范围在 sys_customer_role（客户维度）；自建角色回退 sys_role。
    scope = (reg["data_scope"] if reg else None) or (
        db.query("SELECT data_scope FROM sys_role WHERE id = %s", (role_id,), one=True) or {}
    ).get("data_scope") or "SELF"
    rows = db.query(
        "SELECT dept_id FROM sys_role_dept WHERE customer_id = %s AND role_id = %s",
        (customer_id, role_id),
    ) or []
    return ok({
        "customerId": customer_id, "roleId": role_id,
        "dataScope": scope,
        "deptIds": [int(row["dept_id"]) for row in rows if row["dept_id"]],
    })


@bp.put("/<int:customer_id>/roles/<int:role_id>/scope")
@require_login
@require_perm("system:customer:auth:save")
def save_customer_role_scope(customer_id, role_id):
    """按客户维度写角色数据范围与授权部门；模板角色只改客户维度登记，不改 sys_role 全局。"""
    if _guard(customer_id) is None:
        return fail("无权配置其他客户", 403)
    role = _customer_role(customer_id, role_id)
    if not role:
        return fail("角色不属于该客户", 404)
    data = request.get_json(silent=True) or {}
    scope = str(data.get("dataScope") or "SELF")
    if scope not in ("ALL", "DEPT", "DEPT_TREE", "SELF", "CUSTOM"):
        return fail("数据范围无效")
    dept_ids, error = _parse_menu_ids(data.get("deptIds") or [])
    if error:
        return fail("deptIds 必须是正整数数组")
    conn = get_conn()
    try:
        # 确保客户维度登记存在（模板角色首次配置时）。
        # 有迹可查铁律：不再存在 customer_id=0 的角色，模板/自建判定与 _customer_role
        # 保持同一口径——归属目标客户为 own，其余（平台运营方模板）为 template。
        conn.execute(
            "INSERT IGNORE INTO sys_customer_role "
            "(customer_id, role_id, role_kind, data_scope, sort_no, enabled_flag) "
            "SELECT %s, %s, CASE WHEN r.customer_id = %s THEN 'own' ELSE 'template' END, "
            "r.data_scope, r.sort_no, r.status FROM sys_role r WHERE r.id = %s",
            (customer_id, role_id, customer_id, role_id),
        )
        conn.execute(
            "UPDATE sys_customer_role SET data_scope = %s WHERE customer_id = %s AND role_id = %s",
            (scope, customer_id, role_id),
        )
        # 自建角色同步 sys_role 全局 data_scope；模板角色不动全局定义。
        if role["role_kind"] == "own":
            conn.execute("UPDATE sys_role SET data_scope = %s WHERE id = %s", (scope, role_id))
        conn.execute(
            "DELETE FROM sys_role_dept WHERE customer_id = %s AND role_id = %s",
            (customer_id, role_id),
        )
        for dept_id in dept_ids:
            conn.execute(
                "INSERT INTO sys_role_dept (customer_id, role_id, dept_id) VALUES (%s, %s, %s)",
                (customer_id, role_id, dept_id),
            )
        bump_permission_version(conn)
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    g.audit_customer_id = customer_id
    g.audit_sub_code = "main"
    g.audit_permission_code = AUDIT_PERMISSION
    return ok({"customerId": customer_id, "roleId": role_id, "dataScope": scope, "count": len(dept_ids)})
