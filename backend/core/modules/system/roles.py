"""角色管理：CRUD + 菜单/按钮授权 + 用户分配。

写授权时统一递增 permission_version，确保多角色/按钮权限变更即时生效。
内置角色（built_in=1）不可删除，避免把视频子系统依赖的四个角色删空。
"""
from flask import Blueprint, g, request

import db
from auth import require_login
from responses import fail, ok
from core.security import require_perm
from core.customer_context import PLATFORM_CUSTOMER_ID, customer_id_of, is_platform_admin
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


# ⚖️ 角色管理口径（2026-12-09 定，最高优先级）：
# 主系统是角色唯一建档与管理入口，按「归属客户 × 归属系统」两级归属树分组管理；
# 归属以 sys_role (customer_id, sub_code) 字段为唯一真源——树节点、列表筛选、
# 计数三者严格同源；登记分配（sys_customer_role）只用于用户分配，不参与归属展示。
# ⚖️ 子系统隐私红线：子系统管理员在其系统内自建的角色（created_scope=子系统编码）
# 属子系统隐私数据，主系统一律不下发、不可经主系统 CRUD；主系统建立的角色
# （created_scope='main'，含代客户建的子系统归属角色）均可见可管。
MAIN_ROLE_SCOPE = "main"


def _resolve_sub_code(raw, customer_id):
    """归一化角色归属系统：主系统归属仅平台运营方；子系统归属须该客户已订阅。

    ⚖️ 归属口径封闭（2026-12-09）：sub_code='main' ⇔ customer_id=1——主系统是
    平台运营方专属范畴，客户只能建立其订阅子系统归属的角色；主系统可代任意
    已订阅客户建立子系统归属角色（如给天津大学建「智慧校园平台」管理员角色）。
    """
    code = str(raw or "").strip()
    if customer_id <= 0:
        # 兜底：归属客户必须是真实客户（正常流程已被 _resolve_customer_id 拦截）。
        return "main", None
    if not code:
        if customer_id == PLATFORM_CUSTOMER_ID:
            return "main", None
        return None, "请选择归属系统"
    if code == "main":
        if customer_id != PLATFORM_CUSTOMER_ID:
            return None, "主系统归属角色仅平台运营方可建立"
        return "main", None
    if not db.query("SELECT id FROM sys_subsystem WHERE sub_code = %s", (code,), one=True):
        return None, "归属系统无效"
    if not db.query(
        "SELECT id FROM sys_customer_subsystem WHERE customer_id = %s AND sub_code = %s "
        "AND enabled_flag = 1", (customer_id, code), one=True,
    ):
        return None, "该客户未订阅所选系统，不能建立其专属角色"
    return code, None


def _main_scope_where(alias="r"):
    """主系统可见谓词：仅主系统建立的角色（created_scope='main'）。

    子系统管理员自建的角色（created_scope=子系统编码）属子系统隐私，不下发。
    """
    return (f"COALESCE({alias}.created_scope, 'main') = %s", [MAIN_ROLE_SCOPE])


def _ensure_main_role(row):
    """按 role_id 直访时校验创建来源：子系统自建角色拒绝在主系统操作。"""
    if (row.get("created_scope") or "main") != MAIN_ROLE_SCOPE:
        return fail("子系统自建角色属子系统隐私数据，不在主系统管理范围内", 403)
    return None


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
    args = []
    raw_customer = request.args.get("customerId")
    if is_platform_admin(g.user):
        # 平台方按归属精确筛选（严格 customer_id 匹配——登记分配不改变角色归属，
        # 分配给客户的模板角色仍挂在归属客户节点下）；不传则看全部角色。
        conditions = []
        if raw_customer not in (None, ""):
            if not str(raw_customer).isdigit() or int(raw_customer) <= 0:
                return fail("归属客户必须是真实客户")
            conditions.append("r.customer_id = %s")
            args.append(int(raw_customer))
    else:
        # 客户方只看本客户归属角色（严格匹配，登记分配不改变归属）。
        own = _own_customer_id()
        conditions = ["r.customer_id = %s"]
        args.append(own)
        if raw_customer not in (None, ""):
            if not str(raw_customer).isdigit() or int(raw_customer) != own:
                return fail("无权查看其他客户角色", 403)
    keyword = (request.args.get("keyword") or "").strip()
    if keyword:
        conditions.append("(r.role_code LIKE %s OR r.role_name LIKE %s)")
        args.extend([f"%{keyword}%", f"%{keyword}%"])
    # ⚖️ 子系统隐私红线：仅下发主系统建立的角色（created_scope='main'）；
    # 子系统管理员自建角色不下发。归属筛选（customerId/subCode）在其上叠加。
    cond, params = _main_scope_where()
    conditions.append(cond)
    args.extend(params)
    # subCode 为归属系统条件筛选参数（与归属树系统节点同口径）。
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
    """角色归属树：客户 → 归属系统，附角色数。

    ⚖️ 归属唯一真源：按 sys_role (customer_id, sub_code) 严格分组——登记分配
    （sys_customer_role）不改变角色归属，不参与树计数；节点计数与列表
    （customerId + subCode 严格匹配）逐条一致。主系统节点仅平台运营方恒保留
    （主系统是其专属范畴）；客户节点只挂订阅启用的子系统（尚无角色也列出，
    作为新建落点）。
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
    counted = db.query(
        "SELECT customer_id, COALESCE(NULLIF(sub_code, ''), 'main') AS sub_code, "
        f"COUNT(*) AS role_count FROM sys_role WHERE customer_id IN ({marks}) "
        "AND COALESCE(created_scope, 'main') = 'main' "
        "GROUP BY customer_id, COALESCE(NULLIF(sub_code, ''), 'main')",
        customer_ids,
    ) or []

    # 客户订阅启用的子系统（尚无角色也列出，作为新建角色落点）；
    # 系统显示名一并从订阅行取——计数为 0 的系统（如 video）也要有正确名称，
    # 不然 sub_names 缺项会兜底显示原始编码。
    subscribed = db.query(
        "SELECT cs.customer_id, cs.sub_code, s.sub_name "
        "FROM sys_customer_subsystem cs JOIN sys_subsystem s ON s.sub_code = cs.sub_code "
        f"WHERE cs.customer_id IN ({marks}) AND cs.enabled_flag = 1 AND s.enabled_flag = 1",
        customer_ids,
    ) or []

    sub_names = {"main": "主系统"}
    for row in subscribed:
        sub_names.setdefault(row["sub_code"], row["sub_name"])
    # 计数中出现但不在可见订阅集合的系统（异常态兜底）也补齐名称。
    codes = sorted({row["sub_code"] for row in counted} - set(sub_names))
    if codes:
        sub_marks = ",".join(["%s"] * len(codes))
        rows = db.query(
            f"SELECT sub_code, sub_name FROM sys_subsystem WHERE sub_code IN ({sub_marks})",
            codes,
        ) or []
        sub_names.update({row["sub_code"]: row["sub_name"] for row in rows})

    counts: dict[tuple[int, str], int] = {}
    for row in counted:
        counts[(int(row["customer_id"]), row["sub_code"])] = int(row["role_count"])
    subs_by_customer: dict[int, set[str]] = {}
    for row in subscribed:
        subs_by_customer.setdefault(int(row["customer_id"]), set()).add(row["sub_code"])

    items = []
    for customer in customers:
        customer_id = int(customer["id"])
        codes_for_customer = {code for (cid, code) in counts if cid == customer_id}
        # ⚖️ 归属口径封闭：主系统节点仅平台运营方恒保留（新建落点）；
        # 客户节点只挂订阅子系统，计数中出现的 main（异常脏数据）不下发。
        if customer_id == PLATFORM_CUSTOMER_ID:
            codes_for_customer.add("main")
        else:
            codes_for_customer.discard("main")
        codes_for_customer |= subs_by_customer.get(customer_id, set())
        children = [{
            "subCode": code,
            "subName": sub_names.get(code, code),
            "roleCount": counts.get((customer_id, code), 0),
        } for code in sorted(codes_for_customer, key=lambda c: (c != "main", c))]
        items.append({
            "customerId": customer_id,
            "customerName": customer["customer_name"],
            "isPlatform": customer_id == 1,
            "roleCount": sum(child["roleCount"] for child in children),
            "children": children,
        })
    return ok({"items": items})


@bp.get("/options")
@require_login
@require_perm("system:role:list")
def role_options():
    """用户管理页角色下拉：目标客户名下「主系统建立」的角色 + 登记启用给该客户的角色。

    ⚖️ 子系统隐私红线：仅下发 created_scope='main'（主系统建立，含代客建的
    子系统归属角色与登记引入的角色）；子系统自建角色（created_scope=子系统
    编码）为子系统私有数据，主系统账号分配一律不可见。
    """
    raw = request.args.get("customerId")
    # 有迹可查铁律：不传 customerId 时缺省取本客户归属（平台方即 customer_id=1），
    # 不以 0 作占位——0 不是 sys_customer 中的合法 ID。
    customer_id = (
        int(raw) if str(raw or "").isdigit() and int(raw) > 0 else _own_customer_id()
    )
    if not is_platform_admin(g.user) and customer_id != _own_customer_id():
        return fail("无权查看其他客户角色", 403)
    # ⚖️ 归属口径封闭：main 归属角色仅平台运营方（customer 1）可见可用，其他
    # 客户的账号分配下拉不得出现任何主系统归属角色（含登记引入的平台模板）。
    main_excluded = (
        "" if customer_id == PLATFORM_CUSTOMER_ID
        else " AND COALESCE(NULLIF(r.sub_code, ''), 'main') <> 'main'"
    )
    rows = db.query(
        "SELECT r.role_code, r.role_name, r.customer_id, "
        "COALESCE(NULLIF(r.sub_code, ''), 'main') AS sub_code FROM sys_role r "
        "WHERE r.status = 1 AND COALESCE(NULLIF(r.created_scope, ''), 'main') = 'main'"
        f"{main_excluded} AND ("
        "  r.customer_id = %s "
        "  OR EXISTS (SELECT 1 FROM sys_customer_role cr0 "
        "    WHERE cr0.customer_id = %s AND cr0.role_id = r.id AND cr0.enabled_flag = 1)"
        ") ORDER BY (r.customer_id <> %s) DESC, r.sort_no, r.id",
        (customer_id, customer_id, customer_id),
    )
    options = {}
    # 系统前缀名以 sys_subsystem 登记名为准（与归属树同口径，避免新增子系统漏配显示原始编码）。
    system_names = {"main": "主系统"}
    for row in db.query("SELECT sub_code, sub_name FROM sys_subsystem WHERE enabled_flag = 1") or []:
        system_names[row["sub_code"]] = row["sub_name"]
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
    # 归属系统：主系统可代任意已订阅客户建立子系统归属角色（客户方仅限本客户订阅范围）。
    sub_code, error = _resolve_sub_code(data.get("subCode"), customer_id)
    if error:
        return fail(error, 400)
    # 复合唯一键 (customer_id, role_code)：内置模板与其他客户自有角色允许同编码。
    if db.query("SELECT id FROM sys_role WHERE role_code = %s AND customer_id = %s",
                (code, customer_id), one=True):
        return fail("角色编码已存在")
    result = db.execute(
        "INSERT INTO sys_role (role_code, role_name, data_scope, sort_no, status, remark, "
        "customer_id, sub_code, created_scope, built_in) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, 0)",
        (code, name, scope, int(data.get("sortNo") or 0), 1 if data.get("enabled", True) else 0,
         str(data.get("remark") or ""), customer_id, sub_code, MAIN_ROLE_SCOPE),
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
    # ⚖️ 子系统隐私红线：子系统自建角色不可经主系统操作。
    guard = _ensure_main_role(row)
    if guard is not None:
        return guard
    if row["built_in"] and data.get("enabled") is False:
        return fail("内置角色不可停用")
    # 归属系统不可迁移（前端 editDisabled 锁定）：保持原 sub_code 不变，
    # 避免迁移导致既有授权切片失效。
    new_sub = row.get("sub_code") or MAIN_ROLE_SCOPE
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
        # 归属系统迁移场景：授权随新归属系统重建（单系统切片）；主系统下发口径
        # 同步写入各生效客户维度，避免客户/子系统账号读到旧切片。
        targets = _role_target_customers(role_id, row, None)
        conn = get_conn()
        try:
            for customer_id in targets:
                _replace_role_menus(customer_id, role_id, data["menuIds"], [new_sub], conn=conn)
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
    bump_permission_version()
    return ok({"id": role_id, "subCode": new_sub})


@bp.delete("/<int:role_id>")
@require_login
@require_perm("system:role:delete")
def delete_role(role_id):
    row = db.query(
        "SELECT built_in, customer_id, sub_code FROM sys_role WHERE id = %s", (role_id,), one=True,
    )
    if not row:
        return fail("角色不存在", 404)
    if not _can_manage(row):
        return fail("无权删除该角色", 403)
    # ⚖️ 子系统隐私红线：子系统自建角色不可经主系统删除。
    guard = _ensure_main_role(row)
    if guard is not None:
        return guard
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


def _role_target_customers(role_id, role, explicit=None):
    """角色授权落库的客户维度集合（主系统下发口径）。

    ⚖️ 2026-12-18 修复：授权按客户维度隔离存储（sys_role_menu.customer_id），
    运行时鉴权读的是「账号所属客户」的切片。若主系统调整角色授权时只写角色
    归属切片（平台模板角色归属 customer_id=1），客户/子系统账号读自己的切片
    → 主系统改完权限，子系统登录后按钮依旧可见。

    因此未显式指定维度时，授权写入以下全部维度：
      1. 角色归属客户；
      2. 登记引入该角色的客户（sys_customer_role 启用项）；
      3. 已绑定该角色账号所属客户。
    显式传 customerId 时只写该维度（客户权限配置等精确场景）。
    """
    if explicit is not None and str(explicit or "").isdigit() and int(explicit) > 0:
        return [int(explicit)]
    targets = {int(role.get("customer_id") or 0)}
    targets.discard(0)
    registered = db.query(
        "SELECT DISTINCT customer_id FROM sys_customer_role "
        "WHERE role_id = %s AND enabled_flag = 1", (role_id,),
    ) or []
    targets.update(
        int(row["customer_id"]) for row in registered if int(row["customer_id"] or 0) > 0
    )
    bound = db.query(
        "SELECT DISTINCT u.customer_id FROM sys_user_role ur "
        "JOIN users u ON u.id = ur.user_id WHERE ur.role_id = %s", (role_id,),
    ) or []
    targets.update(int(row["customer_id"]) for row in bound if int(row["customer_id"] or 0) > 0)
    return sorted(targets)


def _replace_role_menus(customer_id, role_id, menu_ids, allowed_subs=("main",), conn=None):
    """重建角色-菜单授权（指定客户维度）；menu_ids 为空表示清空。

    菜单按 allowed_subs 白名单过滤：角色授权分配传「主系统 + 客户订阅系统」
    （分组授权范围），归属迁移传 [new_sub]（单系统迁移）；范围外 menu_id
    一律丢弃，避免通过授权完成跨范围提权。

    conn 传入时复用调用方事务（多客户维度扇出需同事务保证一致）；
    为 None 时自建连接并自行提交。
    """
    ids = [int(value) for value in menu_ids if str(value).isdigit()]
    subs = list(dict.fromkeys(allowed_subs or ("main",)))
    own_conn = conn is None
    if own_conn:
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
                f"AND COALESCE(NULLIF(sub_code, ''), 'main') IN ({sub_marks}) "
                # 孤儿行（父菜单已删）不参与授权。
                "AND (parent_id = 0 OR EXISTS (SELECT 1 FROM sys_menu p WHERE p.id = sys_menu.parent_id))",
                ids + subs
            ).fetchall()]
            for menu_id in valid:
                conn.execute(
                    "INSERT INTO sys_role_menu (customer_id, role_id, menu_id) VALUES (%s, %s, %s)",
                    (customer_id, role_id, menu_id),
                )
        if own_conn:
            conn.commit()
    except Exception:
        if own_conn:
            conn.rollback()
        raise
    finally:
        if own_conn:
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
    # ⚖️ 子系统隐私红线：子系统自建角色不可经主系统查看授权。
    guard = _ensure_main_role(role)
    if guard is not None:
        return guard
    raw_customer = request.args.get("customerId")
    explicit = int(raw_customer) if str(raw_customer or "").isdigit() else None
    customer_id = explicit if explicit else int(role["customer_id"] or 0)
    # 回显口径 = 授权在各生效客户维度的并集：主系统看到的是该角色当前实际
    # 生效的权限集，保存时按同一口径写回全部维度（读写一致，避免回显偏窄）。
    targets = _role_target_customers(role_id, role, explicit)
    sub_code = role.get("sub_code") or "main"
    # 回显范围与保存白名单一致，且按角色归属系统收口：main 归属角色 = 主系统 +
    # 订阅系统（分组授权）；子系统归属角色（如校务管理员）仅其归属系统组——
    # 主系统菜单不出现（主系统除外）。
    allowed = _subscribed_sub_codes(customer_id) if sub_code == "main" else [sub_code]
    sub_marks = ",".join(["%s"] * len(allowed))
    target_marks = ",".join(["%s"] * len(targets)) if targets else "0"
    rows = db.query(
        "SELECT m.id, m.menu_code, m.menu_type, m.title, m.parent_id, m.permission_code, "
        "COALESCE(NULLIF(m.sub_code, ''), 'main') AS sub_code, "
        "CASE WHEN rm.menu_id IS NULL THEN 0 ELSE 1 END AS granted "
        f"FROM sys_menu m LEFT JOIN (SELECT DISTINCT menu_id FROM sys_role_menu "
        f"WHERE role_id = %s AND customer_id IN ({target_marks})) rm ON rm.menu_id = m.id "
        f"WHERE COALESCE(NULLIF(m.sub_code, ''), 'main') IN ({sub_marks}) "
        # 过滤孤儿行：parent_id 指向已删除的菜单（历史单页下线后按钮残留），
        # 孤儿行进入授权树后前端找不到父节点，会被当作根节点渲染。
        "AND (m.parent_id = 0 OR EXISTS (SELECT 1 FROM sys_menu p WHERE p.id = m.parent_id)) "
        "ORDER BY m.sort_no, m.id", (role_id,) + tuple(targets) + tuple(allowed),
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
    # ⚖️ 子系统隐私红线：子系统自建角色不可经主系统授权。
    guard = _ensure_main_role(role)
    if guard is not None:
        return guard
    body = request.get_json(silent=True) or {}
    raw_customer = body.get("customerId", request.args.get("customerId"))
    # ⚖️ 主系统下发口径：授权写入全部生效客户维度（归属客户 + 登记客户 +
    # 已绑定账号所属客户）。只写归属切片会导致「主系统调整后子系统仍看到
    # 旧按钮」——模板角色归属平台运营方，而子系统账号读的是自己客户的切片。
    targets = _role_target_customers(role_id, role, raw_customer)
    if not targets:
        return fail("角色无可用授权客户维度", 400)
    sub_code = role.get("sub_code") or "main"
    conn = get_conn()
    try:
        for customer_id in targets:
            # 分组授权范围按角色归属系统收口：main 归属角色 = 主系统 + 订阅系统；
            # 子系统归属角色仅其归属系统——主系统菜单不可经主系统授权给子系统角色。
            allowed = _subscribed_sub_codes(customer_id) if sub_code == "main" else [sub_code]
            _replace_role_menus(customer_id, role_id, body.get("menuIds") or [], allowed, conn=conn)
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    bump_permission_version()
    return ok({
        "roleId": role_id,
        "customerId": int(role["customer_id"] or 0),
        "customerIds": targets,
        "subCode": sub_code,
    })


@bp.get("/<int:role_id>/depts")
@require_login
@require_perm("system:role:list")
def role_depts(role_id):
    role = db.query(
        "SELECT customer_id, sub_code FROM sys_role WHERE id = %s", (role_id,), one=True,
    )
    if not role:
        return fail("角色不存在", 404)
    if not _can_manage(role):
        return fail("无权查看该角色", 403)
    # ⚖️ 子系统隐私红线：子系统自建角色不可经主系统查看数据权限。
    guard = _ensure_main_role(role)
    if guard is not None:
        return guard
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
    role = db.query(
        "SELECT customer_id, sub_code FROM sys_role WHERE id = %s", (role_id,), one=True,
    )
    if not role:
        return fail("角色不存在", 404)
    if not _can_manage(role):
        return fail("无权授权该角色", 403)
    # ⚖️ 子系统隐私红线：子系统自建角色不可经主系统分配数据权限。
    guard = _ensure_main_role(role)
    if guard is not None:
        return guard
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
