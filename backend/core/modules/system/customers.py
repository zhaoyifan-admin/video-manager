"""客户管理：客户主体 CRUD 与账号归属视图。

权限边界：归属「平台运营方」(customer_id=1) 且持有 admin 角色的账号视为
平台超管，可跨客户操作；其余账号只能查看/修改自身所属客户。
新建客户时按传入 roleIds 登记启用角色（落 sys_customer_role，有迹可查），
后续由中控配置台按子系统分配权限。
"""
import re
from datetime import datetime

from flask import Blueprint, g, request

import db
from auth import current_user, require_login
from responses import fail, ok
from core.security import require_perm
from core.customer_context import customer_id_of, is_platform_admin
from ...rbac import load_identity
from .support import bump_permission_version, get_conn, like

bp = Blueprint("system_customers", __name__)

# 新建客户可登记引入的初始化角色：仅平台超级管理员（归属平台运营方，全局通行）。
BUILTIN_ROLE_CODES = ("admin",)
CODE_PATTERN = re.compile(r"^[A-Za-z0-9_-]{2,64}$")


def _own_customer_id():
    """读取当前账号的客户归属；current_user() 的投影不含该列，需单独查询。"""
    return customer_id_of(current_user())


def _platform_admin():
    """平台超管判定，统一走 core.customer_context，避免多处口径不一致。"""
    return is_platform_admin(current_user())


def _guard(customer_id):
    """校验目标客户是否在操作范围内；越界返回 None。"""
    if _platform_admin():
        return customer_id
    if customer_id and customer_id == _own_customer_id():
        return customer_id
    return None


def _page_args():
    """兼容 pageNum（接口契约）与 page（既有系统管理接口）。"""
    try:
        page = max(1, int(request.args.get("pageNum") or request.args.get("page") or 1))
    except (TypeError, ValueError):
        page = 1
    try:
        size = min(200, max(1, int(request.args.get("pageSize") or 10)))
    except (TypeError, ValueError):
        size = 10
    return page, size


def _customer(row):
    return {
        "id": row["id"],
        "code": row["customer_code"],
        "name": row["customer_name"],
        "shortName": row.get("short_name") or "",
        "contactName": row.get("contact_name") or "",
        "contactPhone": row.get("contact_phone") or "",
        "status": int(row["status"]),
        "remark": row.get("remark") or "",
        "createdAt": row.get("created_at"),
        "subsystemCount": row.get("subsystem_count") or 0,
        "userCount": row.get("user_count") or 0,
    }


def _payload(data, existing=None):
    """合并表单与旧值；校验失败返回 (None, 错误信息)。"""
    old = existing or {}
    code = str(data.get("code") or old.get("customer_code") or "").strip()
    name = str(data.get("name") or old.get("customer_name") or "").strip()
    if not code or not name:
        return None, "客户编码与名称不能为空"
    if not CODE_PATTERN.fullmatch(code):
        return None, "客户编码只能包含字母、数字、下划线与连字符（2-64 位）"
    return {
        "customer_code": code,
        "customer_name": name,
        "short_name": str(data.get("shortName") or old.get("short_name") or "").strip(),
        "contact_name": str(data.get("contactName") or old.get("contact_name") or "").strip(),
        "contact_phone": str(data.get("contactPhone") or old.get("contact_phone") or "").strip(),
        "status": 1 if data.get("status", old.get("status", 1)) else 0,
        "remark": str(data.get("remark") or old.get("remark") or "").strip(),
    }, None


@bp.get("")
@require_login
@require_perm("system:customer:list")
def list_customers():
    page, size = _page_args()
    where, args = ["1 = 1"], []
    if not _platform_admin():
        where.append("c.id = %s")
        args.append(_own_customer_id())
    keyword = like(request.args.get("keyword"))
    if keyword:
        where.append("(c.customer_code LIKE %s OR c.customer_name LIKE %s OR c.contact_name LIKE %s)")
        args.extend([keyword, keyword, keyword])
    status = request.args.get("status")
    if status in ("0", "1"):
        where.append("c.status = %s")
        args.append(int(status))
    clause = " AND ".join(where)
    total = db.query(f"SELECT COUNT(*) c FROM sys_customer c WHERE {clause}", args, one=True)["c"]
    rows = db.query(
        "SELECT c.*, "
        "(SELECT COUNT(*) FROM sys_customer_subsystem s WHERE s.customer_id = c.id AND s.enabled_flag = 1) subsystem_count, "
        "(SELECT COUNT(*) FROM users u WHERE u.customer_id = c.id) user_count "
        f"FROM sys_customer c WHERE {clause} ORDER BY c.id LIMIT %s OFFSET %s",
        args + [size, (page - 1) * size],
    )
    return ok({"items": [_customer(row) for row in rows], "total": total,
               "pageNum": page, "pageSize": size})


@bp.post("")
@require_login
@require_perm("system:customer:create")
def create_customer():
    data = request.get_json(silent=True) or {}
    values, error = _payload(data)
    if error:
        return fail(error)
    if db.query("SELECT id FROM sys_customer WHERE customer_code = %s",
                (values["customer_code"],), one=True):
        return fail("客户编码已存在")
    conn = get_conn()
    try:
        result = conn.execute(
            "INSERT INTO sys_customer "
            "(customer_code, customer_name, short_name, contact_name, contact_phone, status, remark) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s)",
            (values["customer_code"], values["customer_name"], values["short_name"],
             values["contact_name"], values["contact_phone"], values["status"], values["remark"]),
        )
        customer_id = result.lastrowid
        # 角色登记模型：新建客户可携带 roleIds 登记启用角色，登记记录落
        # sys_customer_role（有迹可查）。登记引入仅限平台超级管理员——其余角色
        # 必须归属本客户自建（角色管理页创建），避免虚拟模板归属回流。
        role_ids = data.get("roleIds") or []
        if not isinstance(role_ids, list):
            role_ids = []
        for role_id in role_ids:
            if not str(role_id).isdigit():
                continue
            tpl = conn.execute(
                "SELECT data_scope, sort_no, status FROM sys_role "
                "WHERE id = %s AND status = 1 "
                "AND customer_id = 1 AND role_code IN (%s) AND built_in = 1",
                (int(role_id), ",".join(BUILTIN_ROLE_CODES)),
            ).fetchone()
            if tpl:
                conn.execute(
                    "INSERT IGNORE INTO sys_customer_role "
                    "(customer_id, role_id, role_kind, data_scope, sort_no, enabled_flag) "
                    "VALUES (%s, %s, 'template', %s, %s, %s)",
                    (customer_id, int(role_id), tpl["data_scope"], tpl["sort_no"], tpl["status"]),
                )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    bump_permission_version()
    return ok({"id": customer_id})


@bp.get("/<int:customer_id>")
@require_login
@require_perm("system:customer:list")
def get_customer(customer_id):
    if _guard(customer_id) is None:
        return fail("无权访问其他客户", 403)
    row = db.query(
        "SELECT c.*, "
        "(SELECT COUNT(*) FROM sys_customer_subsystem s WHERE s.customer_id = c.id AND s.enabled_flag = 1) subsystem_count, "
        "(SELECT COUNT(*) FROM users u WHERE u.customer_id = c.id) user_count "
        "FROM sys_customer c WHERE c.id = %s", (customer_id,), one=True,
    )
    if not row:
        return fail("客户不存在", 404)
    return ok(_customer(row))


@bp.put("/<int:customer_id>")
@require_login
@require_perm("system:customer:update")
def update_customer(customer_id):
    if _guard(customer_id) is None:
        return fail("无权修改其他客户", 403)
    old = db.query("SELECT * FROM sys_customer WHERE id = %s", (customer_id,), one=True)
    if not old:
        return fail("客户不存在", 404)
    values, error = _payload(request.get_json(silent=True) or {}, old)
    if error:
        return fail(error)
    duplicate = db.query(
        "SELECT id FROM sys_customer WHERE customer_code = %s AND id <> %s",
        (values["customer_code"], customer_id), one=True,
    )
    if duplicate:
        return fail("客户编码已存在")
    conn = get_conn()
    try:
        conn.execute(
            "UPDATE sys_customer SET customer_code = %s, customer_name = %s, short_name = %s, "
            "contact_name = %s, contact_phone = %s, status = %s, remark = %s WHERE id = %s",
            (values["customer_code"], values["customer_name"], values["short_name"],
             values["contact_name"], values["contact_phone"], values["status"],
             values["remark"], customer_id),
        )
        if not values["status"]:
            conn.execute(
                "UPDATE sys_customer_subsystem SET enabled_flag = 0 WHERE customer_id = %s",
                (customer_id,),
            )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    bump_permission_version()
    return ok({"id": customer_id})


@bp.delete("/<int:customer_id>")
@require_login
@require_perm("system:customer:delete")
def delete_customer(customer_id):
    if customer_id == 1:
        return fail("平台运营方不可删除")
    if _guard(customer_id) is None:
        return fail("无权删除其他客户", 403)
    if not db.query("SELECT id FROM sys_customer WHERE id = %s", (customer_id,), one=True):
        return fail("客户不存在", 404)
    blockers = {
        "账号": ("SELECT COUNT(*) c FROM users WHERE customer_id = %s", customer_id),
        "部门": ("SELECT COUNT(*) c FROM sys_dept WHERE customer_id = %s", customer_id),
        "操作日志": ("SELECT COUNT(*) c FROM sys_operate_log WHERE customer_id = %s", customer_id),
        "登录日志": ("SELECT COUNT(*) c FROM sys_login_log WHERE customer_id = %s", customer_id),
        "异常日志": ("SELECT COUNT(*) c FROM sys_exception_log WHERE customer_id = %s", customer_id),
    }
    for label, (sql, arg) in blockers.items():
        count = db.query(sql, (arg,), one=True)["c"]
        if count:
            return fail(f"仍有 {count} 条{label}关联该客户，请先迁移后再删除")
    conn = get_conn()
    try:
        # 客户维度的授权与登记按 customer_id 清理（含模板角色在该客户下的授权）。
        conn.execute("DELETE FROM sys_role_menu WHERE customer_id = %s", (customer_id,))
        conn.execute("DELETE FROM sys_role_dept WHERE customer_id = %s", (customer_id,))
        conn.execute("DELETE FROM sys_customer_role WHERE customer_id = %s", (customer_id,))
        # 本客户自建角色（built_in=0）随客户删除；平台模板角色不动。
        conn.execute(
            "DELETE FROM sys_role WHERE customer_id = %s AND built_in = 0", (customer_id,)
        )
        conn.execute("DELETE FROM sys_customer_subsystem WHERE customer_id = %s", (customer_id,))
        conn.execute("DELETE FROM sys_customer WHERE id = %s", (customer_id,))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    bump_permission_version()
    return ok({"id": customer_id})


@bp.get("/<int:customer_id>/users")
@require_login
@require_perm("system:customer:list")
def customer_users(customer_id):
    if _guard(customer_id) is None:
        return fail("无权访问其他客户", 403)
    rows = db.query(
        "SELECT u.id, u.username, u.role, u.customer_id, p.display_name, p.enabled_flag "
        "FROM users u LEFT JOIN sys_user_profile p ON p.user_id = u.id "
        "WHERE u.customer_id = %s AND (COALESCE(NULLIF(u.sub_code, ''), 'main') = 'main' "
        "OR u.is_subsystem_admin = 1) "
        "ORDER BY u.id", (customer_id,),
    )
    return ok({"items": [{
        "id": row["id"],
        "username": row["username"],
        "primaryRole": row["role"],
        "displayName": row.get("display_name") or "",
        "enabled": bool(row.get("enabled_flag", 1)),
    } for row in rows]})


# ---------------------------------------------------------------------------
# 客户 × 子系统订阅：配置台以子系统全表为骨架，订阅表只存「已勾选」的行。
# ---------------------------------------------------------------------------

def _parse_expires(value):
    """归一化到期时间；空值表示长期有效，返回 (值, 错误信息)。"""
    if value in (None, ""):
        return None, None
    text = str(value).strip()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(text, fmt).strftime("%Y-%m-%d %H:%M:%S"), None
        except ValueError:
            continue
    return None, "到期时间格式应为 YYYY-MM-DD 或 YYYY-MM-DD HH:MM:SS"


def _subscription(row):
    subscribed = row.get("sub_id") is not None
    expires = row.get("sub_expires_at")
    expired = bool(expires and str(expires) < datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    return {
        "subCode": row["sub_code"],
        "subName": row["sub_name"],
        "path": row.get("sub_path") or "",
        "globalEnabled": bool(row["enabled_flag"]),
        "subscribed": subscribed,
        "enabled": bool(subscribed and row.get("sub_enabled_flag")),
        "expiresAt": expires,
        "expired": expired,
        "remark": row.get("sub_remark") or "",
    }


@bp.get("/<int:customer_id>/subsystems")
@require_login
@require_perm("system:subscription:list")
def list_subscriptions(customer_id):
    """订阅勾选项：子系统全表左连该客户订阅，未订阅行 subscribed=false。"""
    if _guard(customer_id) is None:
        return fail("无权访问其他客户", 403)
    if not db.query("SELECT id FROM sys_customer WHERE id = %s", (customer_id,), one=True):
        return fail("客户不存在", 404)
    rows = db.query(
        "SELECT s.sub_code, s.sub_name, s.sub_path, s.enabled_flag, "
        "c.id AS sub_id, c.enabled_flag AS sub_enabled_flag, c.expires_at AS sub_expires_at, "
        "c.remark AS sub_remark "
        "FROM sys_subsystem s LEFT JOIN sys_customer_subsystem c "
        "ON c.sub_code = s.sub_code AND c.customer_id = %s "
        "ORDER BY s.sort_no, s.id", (customer_id,),
    )
    return ok({"items": [_subscription(row) for row in rows], "customerId": customer_id})


@bp.put("/<int:customer_id>/subsystems")
@require_login
@require_perm("system:subscription:assign")
def assign_subscriptions(customer_id):
    """单事务全量替换订阅；items 为空表示清空该客户全部订阅。"""
    if _guard(customer_id) is None:
        return fail("无权配置其他客户", 403)
    customer = db.query(
        "SELECT status FROM sys_customer WHERE id = %s", (customer_id,), one=True
    )
    if not customer:
        return fail("客户不存在", 404)
    if not customer["status"]:
        return fail("客户已停用，无法配置订阅")
    data = request.get_json(silent=True) or {}
    items = data.get("items")
    if not isinstance(items, list):
        return fail("items 必须是数组")
    normalized: dict[str, dict] = {}
    for item in items:
        if not isinstance(item, dict):
            return fail("订阅项格式错误")
        code = str(item.get("subCode") or "").strip()
        if not code:
            return fail("subCode 不能为空")
        expires, error = _parse_expires(item.get("expiresAt"))
        if error:
            return fail(f"{code}：{error}")
        normalized[code] = {
            "enabled": 1 if item.get("enabled") else 0,
            "expires": expires,
            "remark": str(item.get("remark") or "")[:255],
        }
    if normalized:
        marks = ",".join(["%s"] * len(normalized))
        found_rows = db.query(
            f"SELECT sub_code FROM sys_subsystem WHERE sub_code IN ({marks})",
            tuple(normalized),
        ) or []
        found = {row["sub_code"] for row in found_rows}
        missing = [code for code in normalized if code not in found]
        if missing:
            return fail(f"子系统不存在：{', '.join(missing)}")
    conn = get_conn()
    try:
        conn.execute("DELETE FROM sys_customer_subsystem WHERE customer_id = %s", (customer_id,))
        for code, values in normalized.items():
            conn.execute(
                "INSERT INTO sys_customer_subsystem "
                "(customer_id, sub_code, enabled_flag, expires_at, remark) "
                "VALUES (%s, %s, %s, %s, %s)",
                (customer_id, code, values["enabled"], values["expires"], values["remark"]),
            )
        bump_permission_version(conn)
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    # 审计钩子在 after_request 读取以下上下文写入日志表 P0 补列。
    g.audit_customer_id = customer_id
    return ok({"customerId": customer_id, "count": len(normalized)})


def _active_subsystem_codes(user, customer_id):
    """有效子系统：客户订阅启用且未过期 + 全局启用 + 用户在该系统下有菜单权限。

    主系统正式标识为 main，历史空串菜单归并为它；超管（权限码 '*'）只受
    订阅与全局启用约束。后续 /api/system/subsystems/active 可委托本函数。
    """
    customer = db.query(
        "SELECT status FROM sys_customer WHERE id = %s", (customer_id,), one=True
    )
    if not customer or not customer["status"]:
        return []
    rows = db.query(
        "SELECT s.sub_code FROM sys_customer_subsystem c "
        "JOIN sys_subsystem s ON s.sub_code = c.sub_code "
        "WHERE c.customer_id = %s AND c.enabled_flag = 1 AND s.enabled_flag = 1 "
        "AND (c.expires_at IS NULL OR c.expires_at > NOW()) "
        "ORDER BY s.sort_no, s.id", (customer_id,),
    ) or []
    codes = [row["sub_code"] for row in rows]
    if not codes:
        return []
    permissions = set(load_identity(user)["permissions"])
    if "*" in permissions:
        return codes
    marks = ",".join(["%s"] * len(codes))
    menu_rows = db.query(
        f"SELECT DISTINCT COALESCE(NULLIF(m.sub_code, ''), 'main') AS sub_code, "
        f"m.permission_code FROM sys_menu m WHERE m.status = 1 AND m.permission_code <> '' "
        f"AND COALESCE(NULLIF(m.sub_code, ''), 'main') IN ({marks})",
        tuple(codes),
    ) or []
    granted = {row["sub_code"] for row in menu_rows if row["permission_code"] in permissions}
    return [code for code in codes if code in granted]


@bp.get("/<int:customer_id>/subsystems/active")
@require_login
def active_subscriptions(customer_id):
    """配置台预览：该客户视角下当前用户实际可用的子系统。"""
    if _guard(customer_id) is None:
        return fail("无权访问其他客户", 403)
    codes = _active_subsystem_codes(current_user(), customer_id)
    if not codes:
        return ok({"items": []})
    marks = ",".join(["%s"] * len(codes))
    rows = db.query(
        f"SELECT * FROM sys_subsystem WHERE sub_code IN ({marks}) ORDER BY sort_no, id",
        tuple(codes),
    )
    return ok({"items": [{
        "code": row["sub_code"],
        "name": row["sub_name"],
        "path": row.get("sub_path") or "",
        "icon": row.get("icon_key") or "settings",
        "group": row.get("group_name") or "接入系统",
        "sortNo": row.get("sort_no") or 0,
    } for row in rows]})
