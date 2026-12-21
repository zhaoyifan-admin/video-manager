"""子系统自有权限管理的内核逻辑（物业 / 校务共用）。

边界（用户已确认的口径）：
- 菜单由主系统建立：本模块只读返回 sub_code 子树；管理员可在菜单页给本系统角色分配菜单；
- 管理账号由主系统创建分配（users.is_subsystem_admin=1）：子系统侧只读，不可删改；
- 子系统可自建/编辑本系统角色，可增删查改本系统用户（users.sub_code=当前系统）；
- 授权范围严格隔离：角色只能勾本子系统菜单，账号只能分配本子系统角色。

所有函数接收显式 sub_code / customer_id，不依赖 g，便于两个子系统蓝图复用与测试。
"""
import re

import db
from auth import hash_password
from .modules.system.support import (
    bump_permission_version, like, sync_user_roles, validate_password, write_password_history,
)

USERNAME_RE = re.compile(r"^[a-zA-Z0-9_.-]{3,64}$")

ROLE_CODE_RE = re.compile(r"^[a-zA-Z0-9_-]{2,64}$")

#: 角色数据范围白名单：按归属系统区分口径。
#: 主系统/物业用「部门」口径；智慧校园用「校区」口径（与 school/auth.py 的
#: _SCOPE_MAP 对齐：ALL/CAMPUS/ORG_CHILD/ORG/CLASS/TEACH_CLASS/SELF/CUSTOM）。
#: ⚖️ 早前统一按部门口径校验，导致校园角色（ORG/ORG_CHILD/CLASS/TEACH_CLASS）
#: 一律被判「无效的数据范围」而无法编辑，此处分系统放行。
ROLE_SCOPE_WHITELIST = {
    "school": ("ALL", "CAMPUS", "ORG_CHILD", "ORG", "CLASS", "TEACH_CLASS", "SELF", "CUSTOM"),
}
DEFAULT_ROLE_SCOPES = ("ALL", "DEPT_TREE", "DEPT", "CUSTOM", "SELF")


def role_row(row):
    return {
        "id": row["id"],
        "roleCode": row["role_code"],
        "roleName": row["role_name"],
        "dataScope": row.get("data_scope") or "SELF",
        "sortNo": row.get("sort_no") or 0,
        "enabled": bool(row.get("status")),
        "builtIn": bool(row.get("built_in")),
        # ⚖️ 主系统下发标识：created_scope='main' = 主系统建立/下发（含平台模板
        # 角色），其授权由主系统控制，子系统只读。
        "fromMain": (row.get("created_scope") or "main") == "main",
        "remark": row.get("remark") or "",
        "userCount": row.get("user_count") or 0,
    }


def _role_list_sql(sub_code, customer_id, keyword=""):
    """角色列表的 FROM + WHERE 片段：全量读取与分页读取共用同一口径。

    可见范围：本客户自建 + 登记启用给本客户的角色，且 sub_code 匹配。
    """
    sql = (
        "FROM sys_role r WHERE r.sub_code = %s AND (r.customer_id = %s "
        "OR EXISTS (SELECT 1 FROM sys_customer_role cr WHERE cr.customer_id = %s "
        "AND cr.role_id = r.id AND cr.enabled_flag = 1))"
    )
    args = [sub_code, customer_id, customer_id]
    if keyword:
        sql += " AND (r.role_code LIKE %s OR r.role_name LIKE %s)"
        args.extend([f"%{keyword}%", f"%{keyword}%"])
    return sql, args


def list_roles(sub_code, customer_id, keyword=""):
    """本子系统可见角色：本客户自建 + 登记启用给本客户的角色，且 sub_code 匹配。"""
    from_sql, args = _role_list_sql(sub_code, customer_id, keyword)
    sql = (
        "SELECT r.*, (SELECT COUNT(*) FROM sys_user_role ur WHERE ur.role_id = r.id) AS user_count "
        f"{from_sql} ORDER BY r.built_in DESC, r.sort_no, r.id"
    )
    return [role_row(row) for row in (db.query(sql, args) or [])]


def list_roles_paged(sub_code, customer_id, keyword="", page=1, page_size=10):
    """角色列表（分页）：与主系统 /api/system/roles 契约一致，返回 items + total。

    内置角色排在前面（子系统自建角色随后），翻页时顺序稳定。
    """
    from_sql, args = _role_list_sql(sub_code, customer_id, keyword)
    total = db.query(f"SELECT COUNT(*) AS c {from_sql}", args, one=True)["c"]
    rows = db.query(
        "SELECT r.*, (SELECT COUNT(*) FROM sys_user_role ur WHERE ur.role_id = r.id) AS user_count "
        f"{from_sql} ORDER BY r.built_in DESC, r.sort_no, r.id LIMIT %s OFFSET %s",
        args + [page_size, (page - 1) * page_size],
    ) or []
    return {"items": [role_row(row) for row in rows], "total": int(total or 0)}


def _validate_role(sub_code, customer_id, body, current=None):
    """返回 (数据字典, 错误文案)。role_code 在同一 sub_code 内唯一（含模板）。"""
    code = str(body.get("roleCode") or "").strip()
    name = str(body.get("roleName") or "").strip()
    if not ROLE_CODE_RE.match(code):
        return None, "角色编码为 2-64 位字母、数字、下划线或短横线"
    if not name:
        return None, "角色名称不能为空"
    existing = db.query(
        "SELECT id FROM sys_role WHERE sub_code = %s AND role_code = %s AND customer_id IN (0, %s)",
        (sub_code, code, customer_id), one=True,
    )
    if existing and (not current or existing["id"] != current["id"]):
        return None, "角色编码已存在"

    # 内置角色只允许改名称/备注/排序和启停，编码与 dataScope 保持只读语义。
    if current and current.get("built_in"):
        code = current["role_code"]
        scope = current.get("data_scope") or "SELF"
    else:
        # ⚖️ 缺省沿用原值（与主系统 update_role 同口径）：表单未携带 dataScope /
        # sortNo 时不得把角色的数据范围静默重置为 SELF、排序归零。
        scope = str(body.get("dataScope") or (current or {}).get("data_scope") or "SELF").upper()
        allowed = ROLE_SCOPE_WHITELIST.get(sub_code, DEFAULT_ROLE_SCOPES)
        if scope not in allowed:
            return None, "无效的数据范围"

    try:
        sort_no = int(body.get("sortNo") or (current or {}).get("sort_no") or 0)
    except (TypeError, ValueError):
        sort_no = 0
    status = 1 if body.get("enabled", True) else 0
    return {
        "role_code": code,
        "role_name": name,
        "data_scope": scope,
        "sort_no": max(0, min(9999, sort_no)),
        "status": status,
        "remark": str(body.get("remark") or "")[:255],
    }, None


def create_role(sub_code, customer_id, body):
    data, err = _validate_role(sub_code, customer_id, body)
    if err:
        return None, err
    # 子系统自建角色归属本客户，不建平台模板（模板由主系统维护）；
    # created_scope 标记创建来源——子系统自建角色属子系统隐私数据，主系统不下发。
    result = db.execute(
        "INSERT INTO sys_role (customer_id, sub_code, role_code, role_name, data_scope, "
        "sort_no, status, built_in, remark, created_scope) VALUES (%s, %s, %s, %s, %s, %s, %s, 0, %s, %s)",
        (customer_id, sub_code, data["role_code"], data["role_name"], data["data_scope"],
         data["sort_no"], data["status"], data["remark"], sub_code),
    )
    bump_permission_version()
    return (result or {}).get("lastrowid"), None


def _role_guard(sub_code, customer_id, role_id, action):
    """取可写角色并给出准确拒绝原因。

    本客户自建角色可写（内置角色除外）；登记引入的外部角色（归属平台运营方
    或其他客户）只读，需在主系统调整。
    """
    current = db.query(
        "SELECT * FROM sys_role WHERE id = %s AND sub_code = %s",
        (role_id, sub_code), one=True,
    )
    if not current:
        return None, "角色不存在或无权操作"
    if int(current.get("customer_id") or 0) != int(customer_id):
        return None, f"登记引入的角色不可在子系统{action}，请在主系统调整"
    # ⚖️ 主系统下发红线：主系统建立/下发的角色（created_scope='main'）由主系统
    # 控制，子系统只读——避免主系统与子系统双写同一角色产生权限漂移。
    if (current.get("created_scope") or "main") != sub_code:
        return None, f"该角色由主系统下发，不可在子系统{action}，请在主系统调整"
    if current.get("built_in"):
        return None, f"内置角色不可{action}，请在主系统调整"
    return current, None


def update_role(sub_code, customer_id, role_id, body):
    current, err = _role_guard(sub_code, customer_id, role_id, "编辑")
    if err:
        return None, err
    data, err = _validate_role(sub_code, customer_id, body, current)
    if err:
        return None, err
    db.execute(
        "UPDATE sys_role SET role_name=%s, data_scope=%s, sort_no=%s, status=%s, remark=%s "
        "WHERE id=%s AND sub_code=%s AND customer_id=%s",
        (data["role_name"], data["data_scope"], data["sort_no"], data["status"],
         data["remark"], role_id, sub_code, customer_id),
    )
    bump_permission_version()
    return True, None


def delete_role(sub_code, customer_id, role_id):
    current, err = _role_guard(sub_code, customer_id, role_id, "删除")
    if err:
        return None, err
    used = db.query("SELECT COUNT(*) AS n FROM sys_user_role WHERE role_id = %s", (role_id,), one=True)
    if used and used["n"]:
        return None, "该角色已分配给账号，请先移除分配"
    conn = db.get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM sys_role_menu WHERE role_id = %s AND customer_id = %s",
                        (role_id, customer_id))
            cur.execute("DELETE FROM sys_role WHERE id = %s AND sub_code = %s AND customer_id = %s",
                        (role_id, sub_code, customer_id))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    bump_permission_version()
    return True, None


def menu_tree(sub_code):
    """只读返回本系统菜单树（DIR/MENU/BUTTON），供菜单管理页展示与角色勾选。"""
    rows = db.query(
        "SELECT id, menu_code, parent_id, menu_type, title, route_path, permission_code, sort_no "
        "FROM sys_menu WHERE sub_code = %s AND status = 1 ORDER BY sort_no, id",
        (sub_code,),
    ) or []
    by_parent = {}
    for row in rows:
        by_parent.setdefault(row["parent_id"] or 0, []).append({
            "id": row["id"], "code": row["menu_code"], "parentId": row["parent_id"] or 0,
            "type": row["menu_type"], "title": row["title"], "path": row["route_path"] or "",
            "permission": row["permission_code"] or "", "sort": row["sort_no"] or 0,
        })
    for children in by_parent.values():
        children.sort(key=lambda node: (node["sort"], node["id"]))

    def grow(parent_id):
        return [{**node, "children": grow(node["id"])} for node in by_parent.get(parent_id, [])]

    return grow(0)


def _role_readable(sub_code, customer_id, role_id):
    """菜单授权视图的角色可见口径：与 list_roles 一致——本客户归属 + 登记启用给本客户。

    ⚖️ 口径对齐说明：角色列表（list_roles）包含「登记引入的外部角色」（归属平台
    运营方或其他客户），菜单授权视图若仅认 customer_id IN (0, 本客户)，会出现
    「列表可见、点授权报角色不存在」的不一致。sys_role_menu 按 (role_id,
    customer_id) 隔离存储，登记角色在各客户侧独立授权本子系统菜单正是设计内行为。
    """
    return db.query(
        "SELECT id, built_in FROM sys_role WHERE id=%s AND sub_code=%s AND ("
        "customer_id IN (0, %s) OR EXISTS (SELECT 1 FROM sys_customer_role cr "
        "WHERE cr.customer_id = %s AND cr.role_id = sys_role.id AND cr.enabled_flag = 1))",
        (role_id, sub_code, customer_id, customer_id), one=True,
    )


def _role_writable(sub_code, customer_id, role_id):
    """子系统可写角色：仅本子系统自建（created_scope=sub_code）且归属本客户。

    ⚖️ 主系统下发红线（2026-12-18）：主系统建立/下发的角色（created_scope='main'，
    含平台模板角色）授权由主系统控制，子系统只读。否则会出现「主系统改了权限、
    子系统登录后按钮依旧可见」的双写漂移。
    """
    role = db.query(
        "SELECT id, built_in, customer_id, created_scope FROM sys_role "
        "WHERE id = %s AND sub_code = %s",
        (role_id, sub_code), one=True,
    )
    if not role:
        return None, "角色不存在或无权授权"
    if int(role.get("customer_id") or 0) != int(customer_id):
        return None, "登记引入的角色不可在子系统授权，请在主系统调整"
    if (role.get("created_scope") or "main") != sub_code:
        return None, "该角色由主系统下发，请在主系统调整授权"
    if role.get("built_in"):
        return None, "内置角色不可在子系统授权，请在主系统调整"
    return role, None


def role_menus(sub_code, customer_id, role_id):
    """角色授权视图：只列本子系统菜单，granted 标记已勾选。"""
    role = _role_readable(sub_code, customer_id, role_id)
    if not role:
        return None, "角色不存在或无权查看"
    rows = db.query(
        "SELECT m.id, m.menu_code, m.menu_type, m.title, m.parent_id, m.permission_code, "
        "CASE WHEN rm.role_id IS NULL THEN 0 ELSE 1 END AS granted "
        "FROM sys_menu m LEFT JOIN sys_role_menu rm ON rm.menu_id = m.id "
        "AND rm.role_id = %s AND rm.customer_id = %s "
        "WHERE m.sub_code = %s AND m.status = 1 "
        # 过滤孤儿行：parent_id 指向已删除的菜单（历史单页下线后按钮残留）。
        # 孤儿行若进入授权视图，前端建树时找不到父节点会把它当根节点渲染。
        "AND (m.parent_id = 0 OR EXISTS (SELECT 1 FROM sys_menu p WHERE p.id = m.parent_id)) "
        "ORDER BY m.sort_no, m.id",
        (role_id, customer_id, sub_code),
    ) or []
    return [{
        "id": row["id"], "code": row["menu_code"], "type": row["menu_type"],
        "title": row["title"], "parentId": row["parent_id"] or 0,
        "permission": row["permission_code"] or "", "granted": bool(row["granted"]),
    } for row in rows], None


def assign_menus(sub_code, customer_id, role_id, menu_ids):
    """重建角色-菜单授权：menu_ids 中非本子系统的 id 一律丢弃，杜绝跨系统提权。

    ⚖️ 主系统下发红线：主系统下发的角色授权只能由主系统调整，子系统侧直接
    拒绝（_role_writable）；可见但不写，避免主/子双写同一角色造成权限漂移。
    """
    role, error = _role_writable(sub_code, customer_id, role_id)
    if error:
        return None, error
    ids = [int(v) for v in (menu_ids or []) if str(v).isdigit()]
    valid = []
    if ids:
        marks = ",".join(["%s"] * len(ids))
        valid = [row["id"] for row in db.query(
            f"SELECT id FROM sys_menu WHERE id IN ({marks}) AND sub_code = %s AND status = 1 "
            # 孤儿行（父菜单已删）不参与授权，避免把历史残留按钮重新写回授权表。
            "AND (parent_id = 0 OR EXISTS (SELECT 1 FROM sys_menu p WHERE p.id = sys_menu.parent_id))",
            ids + [sub_code],
        ) or []]
    conn = db.get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM sys_role_menu WHERE role_id = %s AND customer_id = %s",
                        (role_id, customer_id))
            for menu_id in valid:
                cur.execute(
                    "INSERT INTO sys_role_menu (customer_id, role_id, menu_id) VALUES (%s, %s, %s)",
                    (customer_id, role_id, menu_id),
                )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    bump_permission_version()
    return {"roleId": role_id, "count": len(valid)}, None


def _user_list_sql(sub_code, customer_id, keyword=""):
    """账号列表查询片段：客户隔离 + 本系统范围；keyword 跨列模糊（账号 / 姓名）。

    与主系统 /api/system/users 的检索口径一致：账号或姓名任一命中即返回。
    """
    sql = (
        "FROM users u LEFT JOIN sys_user_profile p ON p.user_id = u.id "
        "WHERE u.customer_id = %s AND (u.is_subsystem_admin = 1 "
        "OR COALESCE(NULLIF(u.sub_code, ''), 'main') = %s)"
    )
    args = [customer_id, sub_code]
    if keyword:
        sql += " AND (u.username LIKE %s OR p.display_name LIKE %s)"
        args.extend([like(keyword), like(keyword)])
    return sql, args


def _user_select_sql():
    """账号列表输出列：账号基本信息 + 角色编码聚合。"""
    return (
        "SELECT u.id, u.username, u.role AS primary_role, u.customer_id, u.sub_code, "
        "u.is_subsystem_admin, "
        "COALESCE(p.display_name, '') AS display_name, COALESCE(p.phone, '') AS phone, "
        "COALESCE(p.email, '') AS email, COALESCE(p.enabled_flag, 1) AS enabled_flag, "
        "(SELECT GROUP_CONCAT(r.role_code ORDER BY r.sort_no) FROM sys_user_role ur "
        " JOIN sys_role r ON r.id = ur.role_id WHERE ur.user_id = u.id) AS role_codes "
    )


def _user_row(row):
    """账号行 → 接口字段。"""
    return {
        "id": row["id"], "username": row["username"],
        "primaryRole": row["primary_role"] or "user",
        "displayName": row["display_name"], "phone": row["phone"], "email": row["email"],
        "enabled": bool(row["enabled_flag"]),
        "isSubsystemAdmin": bool(row.get("is_subsystem_admin")),
        "subCode": row.get("sub_code") or "main",
        "roleCodes": [code for code in (row["role_codes"] or "").split(",") if code],
    }


def list_users(sub_code, customer_id, keyword=""):
    """账号列表（全量，物业侧沿用）：主系统分配的管理账号 + 本子系统自建用户，按当前客户隔离。

    isSubsystemAdmin=1 的账号由主系统创建，子系统侧只读（编辑/删除/重置密码接口会拒绝）；
    sub_code=本系统的账号为子系统自建用户，可完整增删查改。
    """
    from_sql, args = _user_list_sql(sub_code, customer_id, keyword)
    sql = (
        f"{_user_select_sql()}{from_sql} "
        "ORDER BY u.is_subsystem_admin DESC, u.id LIMIT 500"
    )
    rows = db.query(sql, args) or []
    return [_user_row(row) for row in rows]


def list_users_paged(sub_code, customer_id, keyword="", page=1, page_size=10):
    """账号列表（分页）：与主系统 /api/system/users 契约一致，返回 items + total。

    管理账号排在前面（子系统自建账号随后），翻页时顺序稳定。
    """
    from_sql, args = _user_list_sql(sub_code, customer_id, keyword)
    total = db.query(f"SELECT COUNT(*) AS c {from_sql}", args, one=True)["c"]
    rows = db.query(
        f"{_user_select_sql()}{from_sql} "
        "ORDER BY u.is_subsystem_admin DESC, u.id LIMIT %s OFFSET %s",
        args + [page_size, (page - 1) * page_size],
    ) or []
    return {"items": [_user_row(row) for row in rows], "total": int(total or 0)}


def _user_for_write(sub_code, customer_id, user_id, allow_admin=False):
    """取可写用户：本子系统自建用户；管理账号默认只读。"""
    row = db.query(
        "SELECT u.*, p.display_name, p.phone, p.email, p.enabled_flag "
        "FROM users u LEFT JOIN sys_user_profile p ON p.user_id = u.id "
        "WHERE u.id = %s AND u.customer_id = %s",
        (user_id, customer_id), one=True,
    )
    if not row:
        return None, "账号不存在或无权操作"
    if not allow_admin and row.get("is_subsystem_admin"):
        return None, "该账号由主系统创建分配，请在主系统修改"
    if (row.get("sub_code") or "main") != sub_code:
        return None, "只能操作本子系统自建用户"
    return row, None


def _validate_user_payload(body, current=None):
    username = str(body.get("username") or "").strip()
    if not USERNAME_RE.match(username):
        return None, "账号为 3-64 位字母、数字、下划线、点或短横线"
    name = str(body.get("displayName") or "").strip()
    if not name:
        return None, "姓名不能为空"
    data = {
        "username": username, "display_name": name,
        "phone": str(body.get("phone") or "")[:32],
        "email": str(body.get("email") or "")[:128],
        "enabled": 1 if body.get("enabled", True) else 0,
    }
    if current is None or body.get("password"):
        error = validate_password(str(body.get("password") or ""))
        if error:
            return None, error
        data["password"] = str(body.get("password") or "")
    return data, None


def _sync_self_roles(conn, sub_code, customer_id, user_id, role_ids):
    """仅重建本子系统角色关联，主系统与其他子系统角色保持不变。

    可分配口径与 list_roles 一致：本客户归属 + 登记启用给本客户的角色；
    越范围 role_ids 静默丢弃，杜绝跨系统/跨客户提权。
    """
    ids = [int(v) for v in (role_ids or []) if str(v).isdigit()]
    codes = []
    if ids:
        marks = ",".join(["%s"] * len(ids))
        rows = conn.execute(
            f"SELECT role_code FROM sys_role WHERE id IN ({marks}) "
            "AND sub_code = %s AND status = 1 AND ("
            "customer_id IN (0, %s) OR EXISTS (SELECT 1 FROM sys_customer_role cr "
            "WHERE cr.customer_id = %s AND cr.role_id = sys_role.id AND cr.enabled_flag = 1))",
            ids + [sub_code, customer_id, customer_id],
        ).fetchall()
        codes = [row["role_code"] for row in rows]
    sync_user_roles(conn, user_id, codes, customer_id, sub_code=sub_code)


def create_user(sub_code, customer_id, body):
    """创建本子系统自建用户：强制 sub_code=当前系统、is_subsystem_admin=0。"""
    data, err = _validate_user_payload(body)
    if err:
        return None, err
    if db.query("SELECT id FROM users WHERE username = %s", (data["username"],), one=True):
        return None, "该账号已被注册"
    from .modules.system.support import get_conn
    conn = get_conn()
    try:
        conn.execute(
            "INSERT INTO users (username, password_hash, customer_id, sub_code, is_subsystem_admin, role) "
            "VALUES (%s, %s, %s, %s, 0, 'user')",
            (data["username"], hash_password(data["password"]), customer_id, sub_code),
        )
        user_id = conn.lastrowid
        conn.execute(
            "INSERT INTO sys_user_profile (user_id, display_name, phone, email, enabled_flag, "
            "force_pwd_flag, pwd_updated_at) VALUES (%s, %s, %s, %s, %s, 0, NOW())",
            (user_id, data["display_name"], data["phone"], data["email"], data["enabled"]),
        )
        _sync_self_roles(conn, sub_code, customer_id, user_id, body.get("roleIds"))
        write_password_history(conn, user_id, data["password"])
        conn.commit()
    except ValueError as exc:
        conn.rollback()
        return None, str(exc)
    except Exception as exc:
        conn.rollback()
        if "Duplicate entry" in str(exc):
            return None, "该账号已被注册"
        raise
    finally:
        conn.close()
    bump_permission_version()
    return user_id, None


def update_user(sub_code, customer_id, user_id, body):
    current, err = _user_for_write(sub_code, customer_id, user_id)
    if err:
        return None, err
    data, err = _validate_user_payload(body, current)
    if err:
        return None, err
    duplicate = db.query("SELECT id FROM users WHERE username = %s AND id <> %s",
                         (data["username"], user_id), one=True)
    if duplicate:
        return None, "该账号已被注册"
    from .modules.system.support import get_conn
    conn = get_conn()
    try:
        conn.execute("UPDATE users SET username = %s WHERE id = %s", (data["username"], user_id))
        conn.execute(
            "INSERT INTO sys_user_profile (user_id, display_name, phone, email, enabled_flag) "
            "VALUES (%s, %s, %s, %s, %s) ON DUPLICATE KEY UPDATE "
            "display_name = VALUES(display_name), phone = VALUES(phone), "
            "email = VALUES(email), enabled_flag = VALUES(enabled_flag)",
            (user_id, data["display_name"], data["phone"], data["email"], data["enabled"]),
        )
        if data.get("password"):
            conn.execute("UPDATE users SET password_hash = %s WHERE id = %s",
                         (hash_password(data["password"]), user_id))
            conn.execute(
                "UPDATE sys_user_profile SET pwd_updated_at = NOW(), failed_attempts = 0, "
                "locked_until = NULL WHERE user_id = %s", (user_id,),
            )
            write_password_history(conn, user_id, data["password"])
        if "roleIds" in body:
            _sync_self_roles(conn, sub_code, customer_id, user_id, body.get("roleIds"))
        conn.commit()
    except ValueError as exc:
        conn.rollback()
        return None, str(exc)
    except Exception as exc:
        conn.rollback()
        if "Duplicate entry" in str(exc):
            return None, "该账号已被注册"
        raise
    finally:
        conn.close()
    bump_permission_version()
    return True, None


def delete_user(sub_code, customer_id, user_id):
    _, err = _user_for_write(sub_code, customer_id, user_id)
    if err:
        return None, err
    conn = db.get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM sys_user_role WHERE user_id = %s", (user_id,))
            cur.execute("DELETE FROM sys_user_post WHERE user_id = %s", (user_id,))
            cur.execute("DELETE FROM sys_password_history WHERE user_id = %s", (user_id,))
            cur.execute("DELETE FROM sys_user_profile WHERE user_id = %s", (user_id,))
            cur.execute("DELETE FROM users WHERE id = %s", (user_id,))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    bump_permission_version()
    return True, None


def reset_password(sub_code, customer_id, user_id, password):
    _, err = _user_for_write(sub_code, customer_id, user_id)
    if err:
        return None, err
    raw = str(password or "")
    error = validate_password(raw, user_id=user_id)
    if error:
        return None, error
    from .modules.system.support import get_conn
    conn = get_conn()
    try:
        conn.execute("UPDATE users SET password_hash = %s WHERE id = %s",
                     (hash_password(raw), user_id))
        conn.execute(
            "UPDATE sys_user_profile SET pwd_updated_at = NOW(), failed_attempts = 0, "
            "locked_until = NULL WHERE user_id = %s", (user_id,),
        )
        write_password_history(conn, user_id, raw)
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    return True, None


def user_roles(sub_code, customer_id, user_id):
    """账号在本子系统的角色分配视图；目标账号必须属于本客户。"""
    user = db.query("SELECT id FROM users WHERE id = %s AND customer_id = %s",
                    (user_id, customer_id), one=True)
    if not user:
        return None, "账号不存在或无权查看"
    rows = db.query(
        "SELECT r.id, r.role_code, r.role_name, "
        "CASE WHEN ur.user_id IS NULL THEN 0 ELSE 1 END AS granted "
        "FROM sys_role r LEFT JOIN sys_user_role ur ON ur.role_id = r.id AND ur.user_id = %s "
        "WHERE r.sub_code = %s AND (r.customer_id = %s "
        "OR EXISTS (SELECT 1 FROM sys_customer_role cr2 WHERE cr2.customer_id = %s "
        "AND cr2.role_id = r.id AND cr2.enabled_flag = 1)) "
        "ORDER BY r.built_in DESC, r.sort_no, r.id",
        (user_id, sub_code, customer_id, customer_id),
    ) or []
    return [{
        "id": row["id"], "roleCode": row["role_code"], "roleName": row["role_name"],
        "granted": bool(row["granted"]),
    } for row in rows], None


def assign_user_roles(sub_code, customer_id, user_id, role_ids, assigner):
    """只重建本子系统角色关联，主系统角色与其他子系统角色保持不变。

    派驻管理账号（is_subsystem_admin=1）在子系统侧只读，
    其角色由主系统统一分配，子系统侧不得追加或改写——对应设计说明书
    2.5.3 不可做清单中的「为自己追加超出授权菜单的按钮权限」。
    """
    user = db.query(
        "SELECT id, is_subsystem_admin FROM users WHERE id = %s AND customer_id = %s",
        (user_id, customer_id), one=True,
    )
    if not user:
        return None, "账号不存在或无权分配"
    if int(user.get("is_subsystem_admin") or 0) == 1:
        return None, "该账号由主系统创建分配，其角色请在主系统调整"
    ids = [int(v) for v in (role_ids or []) if str(v).isdigit()]
    valid = []
    if ids:
        marks = ",".join(["%s"] * len(ids))
        valid = [row["id"] for row in db.query(
            f"SELECT id FROM sys_role WHERE id IN ({marks}) AND sub_code = %s "
            "AND (customer_id = %s OR EXISTS (SELECT 1 FROM sys_customer_role cr3 "
            "WHERE cr3.customer_id = %s AND cr3.role_id = sys_role.id AND cr3.enabled_flag = 1)) "
            "AND status = 1",
            ids + [sub_code, customer_id, customer_id],
        ) or []]
    conn = db.get_conn()
    try:
        with conn.cursor() as cur:
            # 删除当前用户持有的所有本子系统角色（登记引入的外部角色也可能被分配）。
            cur.execute("SELECT id FROM sys_role WHERE sub_code = %s", (sub_code,))
            sub_role_ids = [row["id"] for row in (cur.fetchall() or [])]
            if sub_role_ids:
                marks = ",".join(["%s"] * len(sub_role_ids))
                cur.execute(
                    f"DELETE FROM sys_user_role WHERE user_id = %s AND role_id IN ({marks})",
                    [user_id] + sub_role_ids,
                )
            for role_id in valid:
                cur.execute("INSERT INTO sys_user_role (user_id, role_id) VALUES (%s, %s)",
                            (user_id, role_id))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    bump_permission_version()
    return {"userId": user_id, "count": len(valid)}, None
