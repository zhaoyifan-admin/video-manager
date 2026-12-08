"""角色管理：CRUD + 菜单/按钮授权 + 用户分配。

写授权时统一递增 permission_version，确保多角色/按钮权限变更即时生效。
内置角色（built_in=1）不可删除，避免把视频子系统依赖的四个角色删空。
"""
from flask import Blueprint, g, request

import db
from auth import require_login
from responses import fail, ok
from core.security import require_perm
from core.customer_context import customer_id_of, is_platform_admin
from .support import get_conn
from .support import  bump_permission_version, page_args, VALID_ROLES

bp = Blueprint("system_roles", __name__)


def _role(row):
    return {
        "id": row["id"],
        "customerId": int(row.get("customer_id") or 0),
        "subCode": row.get("sub_code") or "main",
        "roleCode": row["role_code"],
        "roleName": row["role_name"],
        "dataScope": row["data_scope"],
        "sortNo": row["sort_no"],
        "enabled": bool(row["status"]),
        "builtIn": bool(row["built_in"]),
        "remark": row.get("remark") or "",
        "userCount": row.get("user_count", 0),
    }


def _resolve_sub_code(raw, customer_id):
    """归一化角色归属系统：缺省 main；指定子系统时该客户必须已订阅。

    客户自建角色可归属某个已订阅子系统（如「天津大学管理员」归属智慧校园平台），
    归属后仍可在主系统统一 CRUD（归属系统支持修改并迁移授权）。
    """
    code = str(raw or "main").strip() or "main"
    if customer_id <= 0:
        # 兜底：归属客户必须是真实客户（正常流程已被 _resolve_customer_id 拦截）。
        return "main", None
    if code == "main":
        return "main", None
    if not db.query("SELECT id FROM sys_subsystem WHERE sub_code = %s", (code,), one=True):
        return None, "归属系统无效"
    if not db.query(
        "SELECT id FROM sys_customer_subsystem WHERE customer_id = %s AND sub_code = %s "
        "AND enabled_flag = 1", (customer_id, code), one=True,
    ):
        return None, "该客户未订阅所选系统，不能创建其专属角色"
    return code, None


def _own_customer_id():
    return customer_id_of(g.user) or 1


def _resolve_customer_id(raw, current=None):
    """归一化角色归属：必须是真实客户（sys_customer 中存在的启用客户）。

    已取消平台模板(customer_id=0)归属——每条角色数据都必须有迹可查；
    平台自用角色归属「平台运营方」(customer_id=1)，平台超管可代任意客户建角色。
    """
    if raw in (None, ""):
        return (current if current is not None else _own_customer_id()), None
    if not str(raw).isdigit() or int(raw) <= 0:
        return None, "归属客户必须是真实客户"
    customer_id = int(raw)
    if is_platform_admin(g.user):
        row = db.query("SELECT status FROM sys_customer WHERE id = %s", (customer_id,), one=True)
        if not row:
            return None, "客户不存在"
        if not row["status"]:
            return None, "客户已停用"
        return customer_id, None
    # 客户方只能建本客户自建角色，不能跨客户。
    own = _own_customer_id()
    if customer_id != own:
        return None, "无权跨客户分配角色"
    row = db.query("SELECT status FROM sys_customer WHERE id = %s", (customer_id,), one=True)
    if not row or not row["status"]:
        return None, "客户不存在或已停用"
    return customer_id, None


def _can_manage(row):
    """平台超管可管理全部；客户方只能管理本客户角色（登记引入的外部角色只读）。"""
    if is_platform_admin(g.user):
        return True
    return (int(row.get("customer_id") or 0) == _own_customer_id()
            and not int(row.get("built_in") or 0))


@bp.get("")
@require_login
@require_perm("system:role:list")
def list_roles():
    page, size = page_args()
    # 主系统可见范围：平台模板角色 + 主系统归属角色 + 客户维度登记过的角色。
    # 归属子系统但未登记到 sys_customer_role 的角色（子系统内自建）不在主系统出现，
    # 由该子系统的超级管理员在其系统内 CRUD。
    args = []
    raw_customer = request.args.get("customerId")
    if is_platform_admin(g.user):
        # 平台方按归属精确筛选；不传则看全部角色（每条数据真实客户归属，有迹可查）。
        if raw_customer not in (None, ""):
            if not str(raw_customer).isdigit() or int(raw_customer) <= 0:
                return fail("归属客户必须是真实客户")
            conditions = [
                "(r.customer_id = %s "
                "OR EXISTS (SELECT 1 FROM sys_customer_role cr "
                "  WHERE cr.role_id = r.id AND cr.customer_id = %s))",
            ]
            args.extend([int(raw_customer), int(raw_customer)])
        else:
            conditions = []
    else:
        # 客户方只看本客户角色 + 登记给本客户的角色。
        own = _own_customer_id()
        conditions = [
            "(r.customer_id = %s "
            "OR EXISTS (SELECT 1 FROM sys_customer_role cr "
            "  WHERE cr.role_id = r.id AND cr.customer_id = %s))",
        ]
        args.extend([own, own])
        if raw_customer not in (None, ""):
            if not str(raw_customer).isdigit() or int(raw_customer) != own:
                return fail("无权查看其他客户角色", 403)
    keyword = (request.args.get("keyword") or "").strip()
    if keyword:
        conditions.append("(r.role_code LIKE %s OR r.role_name LIKE %s)")
        args.extend([f"%{keyword}%", f"%{keyword}%"])
    raw_sub = (request.args.get("subCode") or "").strip()
    if raw_sub:
        conditions.append("COALESCE(NULLIF(r.sub_code, ''), 'main') = %s")
        args.append(raw_sub)
    where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    total = db.query(f"SELECT COUNT(*) c FROM sys_role r {where}", args, one=True)["c"]
    rows = db.query(
        "SELECT r.*, (SELECT COUNT(*) FROM sys_user_role ur WHERE ur.role_id = r.id) user_count "
        f"FROM sys_role r {where} ORDER BY r.sort_no, r.id LIMIT %s OFFSET %s",
        args + [size, (page - 1) * size],
    )
    return ok({"items": [_role(row) for row in rows], "total": total,
               "page": page, "pageSize": size, "validRoles": list(VALID_ROLES)})

@bp.get("/scope-tree")
@require_login
@require_perm("system:role:list")
def role_scope_tree():
    """角色归属树：客户 → 该客户有权限的归属系统，附可见角色数。

    可见口径与 list_roles 完全一致：客户自建角色（sys_role.customer_id）
    ∪ 登记给该客户的角色（sys_customer_role），因此树上的角色数与右侧
    列表的 total 可逐条核对。

    系统集合 = 该客户订阅启用的子系统 ∪ 其可见角色归属的系统；
    平台运营方额外恒含主系统（平台自身的主系统角色归属）。
    """
    own = _own_customer_id()
    if is_platform_admin(g.user):
        customers = db.query(
            "SELECT id, customer_name FROM sys_customer WHERE status = 1 ORDER BY id"
        ) or []
    else:
        customers = db.query(
            "SELECT id, customer_name FROM sys_customer WHERE id = %s", (own,)
        ) or []
    if not customers:
        return ok({"items": []})

    customer_ids = [int(row["id"]) for row in customers]
    marks = ",".join(["%s"] * len(customer_ids))

    # 可见角色按（可见客户, 归属系统）计数：自建 ∪ 登记，UNION 去重后与列表口径一致。
    counted = db.query(
        "SELECT v.customer_id, v.sub_code, COUNT(*) AS role_count FROM ("
        "  SELECT r.id, r.customer_id, COALESCE(NULLIF(r.sub_code, ''), 'main') AS sub_code"
        "  FROM sys_role r"
        "  UNION"
        "  SELECT r.id, cr.customer_id, COALESCE(NULLIF(r.sub_code, ''), 'main')"
        "  FROM sys_role r JOIN sys_customer_role cr ON cr.role_id = r.id"
        ") v GROUP BY v.customer_id, v.sub_code"
    ) or []

    # 客户订阅启用的子系统（全局启用才可见）。
    subscribed = db.query(
        "SELECT cs.customer_id, cs.sub_code, s.sub_name, s.sort_no "
        "FROM sys_customer_subsystem cs JOIN sys_subsystem s ON s.sub_code = cs.sub_code "
        f"WHERE cs.customer_id IN ({marks}) AND cs.enabled_flag = 1 AND s.enabled_flag = 1",
        customer_ids,
    ) or []

    sub_names = {"main": "主系统"}
    sub_rank: dict[str, tuple] = {"main": (0, 0, "main")}
    for row in subscribed:
        sub_names.setdefault(row["sub_code"], row["sub_name"])
        sub_rank.setdefault(row["sub_code"], (1, int(row["sort_no"] or 0), row["sub_code"]))

    counts: dict[tuple[int, str], int] = {}
    for row in counted:
        counts[(int(row["customer_id"]), row["sub_code"])] = int(row["role_count"])

    subs_by_customer: dict[int, list[str]] = {}
    for row in subscribed:
        subs_by_customer.setdefault(int(row["customer_id"]), []).append(row["sub_code"])

    items = []
    for customer in customers:
        customer_id = int(customer["id"])
        systems: dict[str, dict] = {}

        def ensure(code: str) -> dict:
            if code not in systems:
                systems[code] = {
                    "subCode": code,
                    "subName": sub_names.get(code, code),
                    "roleCount": 0,
                }
            return systems[code]

        # 可见角色归属的系统
        for (cid, code), count in counts.items():
            if cid != customer_id:
                continue
            ensure(code)["roleCount"] = count
        # 订阅启用的系统（尚无角色也要列出，作为新建角色的落点）
        for code in subs_by_customer.get(customer_id, []):
            ensure(code)
        # 平台运营方恒含主系统
        if customer_id == 1:
            ensure("main")

        children = sorted(
            systems.values(),
            key=lambda item: sub_rank.get(item["subCode"], (2, 0, item["subCode"])),
        )
        items.append({
            "customerId": customer_id,
            "customerName": customer["customer_name"],
            "isPlatform": customer_id == 1,
            "roleCount": sum(item["roleCount"] for item in children),
            "children": children,
        })
    return ok({"items": items})


@bp.get("/options")
@require_login
@require_perm("system:role:list")
def role_options():
    """用户管理页角色下拉：目标客户自建角色 + 登记启用给该客户的角色。

    已取消平台模板(customer_id=0)归属；跨客户复用一律走 sys_customer_role
    登记启用，每条角色数据都有真实客户归属可查。
    """
    raw = request.args.get("customerId")
    # 有迹可查铁律：不传 customerId 时缺省取本客户归属（平台方即 customer_id=1），
    # 不以 0 作占位——0 不是 sys_customer 中的合法 ID。
    customer_id = (
        int(raw) if str(raw or "").isdigit() and int(raw) > 0 else _own_customer_id()
    )
    if not is_platform_admin(g.user) and customer_id != _own_customer_id():
        return fail("无权查看其他客户角色", 403)
    rows = db.query(
        "SELECT r.role_code, r.role_name, r.customer_id, "
        "COALESCE(NULLIF(r.sub_code, ''), 'main') AS sub_code FROM sys_role r "
        "WHERE r.status = 1 AND ("
        "  r.customer_id = %s "
        "  OR EXISTS (SELECT 1 FROM sys_customer_role cr0 "
        "    WHERE cr0.customer_id = %s AND cr0.role_id = r.id AND cr0.enabled_flag = 1)"
        ") ORDER BY (r.customer_id <> %s) DESC, r.sort_no, r.id",
        (customer_id, customer_id, customer_id),
    )
    options = {}
    system_names = {"main": "主系统", "property": "物业", "school": "校务"}
    for row in rows:
        # 客户自建排在模板之前，setdefault 保证同编码不被模板覆盖。
        sub_code = row["sub_code"] or "main"
        label = row["role_name"] if sub_code == "main" else (
            f"{system_names.get(sub_code, sub_code)}·{row['role_name']}"
        )
        options.setdefault(row["role_code"], {
            "code": row["role_code"], "name": label, "subCode": sub_code,
        })
    return ok(list(options.values()))


@bp.post("")
@require_login
@require_perm("system:role:create")
def create_role():
    data = request.get_json(silent=True) or {}
    code = str(data.get("roleCode") or "").strip()
    name = str(data.get("roleName") or "").strip()
    scope = str(data.get("dataScope") or "SELF")
    if not code or not name:
        return fail("角色编码与名称不能为空")
    if scope not in ("ALL", "DEPT", "DEPT_TREE", "SELF", "CUSTOM"):
        return fail("数据范围无效")
    customer_id, error = _resolve_customer_id(data.get("customerId"))
    if error:
        return fail(error, 403 if "无权" in error else 400)
    # 归属系统：客户可把自建角色挂到已订阅子系统（如「天津大学管理员」归属智慧校园平台）。
    sub_code, error = _resolve_sub_code(data.get("subCode"), customer_id)
    if error:
        return fail(error, 400)
    # 复合唯一键 (customer_id, role_code)：内置模板与其他客户自有角色允许同编码。
    if db.query("SELECT id FROM sys_role WHERE role_code = %s AND customer_id = %s",
                (code, customer_id), one=True):
        return fail("角色编码已存在")
    result = db.execute(
        "INSERT INTO sys_role (role_code, role_name, data_scope, sort_no, status, remark, "
        "customer_id, sub_code, built_in) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 0)",
        (code, name, scope, int(data.get("sortNo") or 0), 1 if data.get("enabled", True) else 0,
         str(data.get("remark") or ""), customer_id, sub_code),
    )
    role_id = result["lastrowid"]
    # 客户自建角色需登记到 sys_customer_role，才能被该客户的用户下拉与授权台选中。
    if customer_id > 0:
        db.execute(
            "INSERT IGNORE INTO sys_customer_role "
            "(customer_id, role_id, role_kind, data_scope, sort_no, enabled_flag) "
            "VALUES (%s, %s, 'own', %s, %s, %s)",
            (customer_id, role_id, scope, int(data.get("sortNo") or 0),
             1 if data.get("enabled", True) else 0),
        )
    menu_ids = data.get("menuIds") or []
    if menu_ids:
        _replace_role_menus(customer_id, role_id, menu_ids, _subscribed_sub_codes(customer_id))
    bump_permission_version()
    return ok({"id": role_id, "customerId": customer_id, "subCode": sub_code})


@bp.put("/<int:role_id>")
@require_login
@require_perm("system:role:update")
def update_role(role_id):
    data = request.get_json(silent=True) or {}
    row = db.query("SELECT * FROM sys_role WHERE id = %s", (role_id,), one=True)
    if not row:
        return fail("角色不存在", 404)
    if not _can_manage(row):
        return fail("无权修改该角色", 403)
    if row["built_in"] and data.get("enabled") is False:
        return fail("内置角色不可停用")
    # 归属系统允许修改（模板角色除外）：改归属后同事务迁移授权行，跨系统菜单授权丢弃。
    current_sub = row.get("sub_code") or "main"
    cust_id = int(row.get("customer_id") or 0)
    new_sub = current_sub
    raw_sub = data.get("subCode")
    if raw_sub is not None and str(raw_sub).strip() and str(raw_sub).strip() != current_sub:
        if cust_id <= 0:
            return fail("平台模板角色仅可归属主系统")
        new_sub, error = _resolve_sub_code(raw_sub, cust_id)
        if error:
            return fail(error, 400)
    name = str(data.get("roleName") or row["role_name"]).strip()
    scope = str(data.get("dataScope") or row["data_scope"])
    if scope not in ("ALL", "DEPT", "DEPT_TREE", "SELF", "CUSTOM"):
        return fail("数据范围无效")
    enabled = 1 if data.get("enabled", True) else 0
    sort_no = int(data.get("sortNo") or row["sort_no"])
    conn = get_conn()
    try:
        conn.execute(
            "UPDATE sys_role SET role_name = %s, data_scope = %s, sort_no = %s, status = %s, "
            "remark = %s, sub_code = %s WHERE id = %s",
            (name, scope, sort_no, enabled, str(data.get("remark") or ""), new_sub, role_id),
        )
        if new_sub != current_sub:
            # 归属系统变更后，原系统菜单授权全部失效，统一清除；新系统授权由随后的 menuIds 重建。
            conn.execute(
                "DELETE rm FROM sys_role_menu rm JOIN sys_menu m ON m.id = rm.menu_id "
                "WHERE rm.role_id = %s AND COALESCE(NULLIF(m.sub_code, ''), 'main') <> %s",
                (role_id, new_sub),
            )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    # 客户维度登记项（自建或模板）同步数据范围/排序/启停，供鉴权与下拉使用。
    cust_id = int(row.get("customer_id") or 0)
    if cust_id > 0:
        db.execute(
            "UPDATE sys_customer_role SET data_scope = %s, sort_no = %s, enabled_flag = %s "
            "WHERE customer_id = %s AND role_id = %s",
            (scope, sort_no, enabled, cust_id, role_id),
        )
    if "menuIds" in data:
        # 归属系统迁移场景：授权随新归属系统重建（单系统切片）。
        _replace_role_menus(cust_id, role_id, data["menuIds"], [new_sub])
    bump_permission_version()
    return ok({"id": role_id, "subCode": new_sub})


@bp.delete("/<int:role_id>")
@require_login
@require_perm("system:role:delete")
def delete_role(role_id):
    row = db.query("SELECT built_in, customer_id FROM sys_role WHERE id = %s", (role_id,), one=True)
    if not row:
        return fail("角色不存在", 404)
    if not _can_manage(row):
        return fail("无权删除该角色", 403)
    if row["built_in"]:
        return fail("内置角色不可删除")
    db.execute("DELETE FROM sys_role WHERE id = %s", (role_id,))
    bump_permission_version()
    return ok({"id": role_id})


def _subscribed_sub_codes(customer_id):
    """角色授权范围：主系统 + 该客户订阅启用的子系统（分配权限分组树同口径）。"""
    codes = ["main"]
    if customer_id > 0:
        rows = db.query(
            "SELECT c.sub_code FROM sys_customer_subsystem c "
            "JOIN sys_subsystem s ON s.sub_code = c.sub_code "
            "WHERE c.customer_id = %s AND c.enabled_flag = 1 AND s.enabled_flag = 1 "
            "ORDER BY s.sort_no, s.id", (customer_id,),
        ) or []
        codes.extend(row["sub_code"] for row in rows if row["sub_code"] != "main")
    return codes


def _replace_role_menus(customer_id, role_id, menu_ids, allowed_subs=("main",)):
    """重建角色-菜单授权（指定客户维度）；menu_ids 为空表示清空。

    菜单按 allowed_subs 白名单过滤：角色授权分配传「主系统 + 客户订阅系统」
    （分组授权范围），归属迁移传 [new_sub]（单系统迁移）；范围外 menu_id
    一律丢弃，避免通过授权完成跨范围提权。
    """
    ids = [int(value) for value in menu_ids if str(value).isdigit()]
    subs = list(dict.fromkeys(allowed_subs or ("main",)))
    conn = get_conn()
    try:
        conn.execute(
            "DELETE FROM sys_role_menu WHERE role_id = %s AND customer_id = %s",
            (role_id, customer_id),
        )
        if ids:
            marks = ",".join(["%s"] * len(ids))
            sub_marks = ",".join(["%s"] * len(subs))
            valid = [row["id"] for row in conn.execute(
                f"SELECT id FROM sys_menu WHERE id IN ({marks}) "
                f"AND COALESCE(NULLIF(sub_code, ''), 'main') IN ({sub_marks})",
                ids + subs
            ).fetchall()]
            for menu_id in valid:
                conn.execute(
                    "INSERT INTO sys_role_menu (customer_id, role_id, menu_id) VALUES (%s, %s, %s)",
                    (customer_id, role_id, menu_id),
                )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


@bp.get("/<int:role_id>/menus")
@require_login
@require_perm("system:role:list")
def role_menus(role_id):
    role = db.query("SELECT customer_id, sub_code FROM sys_role WHERE id = %s", (role_id,), one=True)
    if not role:
        return fail("角色不存在", 404)
    if not _can_manage(role):
        return fail("无权查看该角色", 403)
    raw_customer = request.args.get("customerId")
    customer_id = int(raw_customer) if str(raw_customer or "").isdigit() else int(role["customer_id"] or 0)
    sub_code = role.get("sub_code") or "main"
    # 回显范围与保存白名单一致：主系统 + 客户订阅启用的子系统（分组授权）。
    allowed = _subscribed_sub_codes(customer_id)
    sub_marks = ",".join(["%s"] * len(allowed))
    rows = db.query(
        "SELECT m.id, m.menu_code, m.menu_type, m.title, m.parent_id, m.permission_code, "
        "COALESCE(NULLIF(m.sub_code, ''), 'main') AS sub_code, "
        "CASE WHEN rm.role_id IS NULL THEN 0 ELSE 1 END AS granted "
        f"FROM sys_menu m LEFT JOIN sys_role_menu rm "
        "ON rm.menu_id = m.id AND rm.role_id = %s AND rm.customer_id = %s "
        f"WHERE COALESCE(NULLIF(m.sub_code, ''), 'main') IN ({sub_marks}) "
        "ORDER BY m.sort_no, m.id", (role_id, customer_id) + tuple(allowed),
    )
    return ok({"items": [{
        "id": row["id"], "code": row["menu_code"], "type": row["menu_type"],
        "title": row["title"], "parentId": row["parent_id"],
        "permission": row["permission_code"], "granted": bool(row["granted"]),
    } for row in rows], "subCode": sub_code})


@bp.put("/<int:role_id>/menus")
@require_login
@require_perm("system:role:assign")
def assign_menus(role_id):
    role = db.query("SELECT customer_id, sub_code FROM sys_role WHERE id = %s", (role_id,), one=True)
    if not role:
        return fail("角色不存在", 404)
    if not _can_manage(role):
        return fail("无权授权该角色", 403)
    body = request.get_json(silent=True) or {}
    raw_customer = body.get("customerId", request.args.get("customerId"))
    customer_id = int(raw_customer) if str(raw_customer or "").isdigit() else int(role["customer_id"] or 0)
    sub_code = role.get("sub_code") or "main"
    # 分组授权范围：主系统 + 该客户订阅启用的子系统（与分配权限树分组一致）。
    _replace_role_menus(customer_id, role_id, body.get("menuIds") or [],
                        _subscribed_sub_codes(customer_id))
    bump_permission_version()
    return ok({"roleId": role_id, "customerId": customer_id, "subCode": sub_code})


@bp.get("/<int:role_id>/depts")
@require_login
@require_perm("system:role:list")
def role_depts(role_id):
    role = db.query("SELECT customer_id FROM sys_role WHERE id = %s", (role_id,), one=True)
    if not role:
        return fail("角色不存在", 404)
    if not _can_manage(role):
        return fail("无权查看该角色", 403)
    raw_customer = request.args.get("customerId")
    customer_id = int(raw_customer) if str(raw_customer or "").isdigit() else int(role["customer_id"] or 0)
    rows = db.query(
        "SELECT d.id, d.dept_code, d.dept_name, d.parent_id, "
        "CASE WHEN rd.role_id IS NULL THEN 0 ELSE 1 END AS granted "
        "FROM sys_dept d LEFT JOIN sys_role_dept rd "
        "ON rd.dept_id = d.id AND rd.role_id = %s AND rd.customer_id = %s "
        "ORDER BY d.sort_no, d.id", (role_id, customer_id),
    )
    return ok({"items": [{
        "id": row["id"], "code": row["dept_code"], "name": row["dept_name"],
        "parentId": row["parent_id"], "granted": bool(row["granted"]),
    } for row in rows]})


@bp.put("/<int:role_id>/depts")
@require_login
@require_perm("system:role:assign")
def assign_depts(role_id):
    role = db.query("SELECT customer_id FROM sys_role WHERE id = %s", (role_id,), one=True)
    if not role:
        return fail("角色不存在", 404)
    if not _can_manage(role):
        return fail("无权授权该角色", 403)
    body = request.get_json(silent=True) or {}
    raw_customer = body.get("customerId", request.args.get("customerId"))
    customer_id = int(raw_customer) if str(raw_customer or "").isdigit() else int(role["customer_id"] or 0)
    ids = [int(value) for value in (body.get("deptIds") or []) if str(value).isdigit()]
    conn = get_conn()
    try:
        conn.execute(
            "DELETE FROM sys_role_dept WHERE role_id = %s AND customer_id = %s",
            (role_id, customer_id),
        )
        if ids:
            marks = ",".join(["%s"] * len(ids))
            valid = [row["id"] for row in conn.execute(
                f"SELECT id FROM sys_dept WHERE id IN ({marks})", ids
            ).fetchall()]
            for dept_id in valid:
                conn.execute(
                    "INSERT INTO sys_role_dept (customer_id, role_id, dept_id) VALUES (%s, %s, %s)",
                    (customer_id, role_id, dept_id),
                )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    return ok({"roleId": role_id, "customerId": customer_id})
