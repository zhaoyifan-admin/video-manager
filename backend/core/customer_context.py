"""统一鉴权上下文：客户归属、子系统订阅与按子系统切片的功能权限。

供三个入口共用：
1. 切换器 /api/system/subsystems/active —— 当前用户可见子系统；
2. 各子系统 /api/auth/me —— 下发 customerId 与 subPermissions；
3. 子系统 API 守卫 require_subscribed —— 未订阅子系统返回 403。

关键取舍：平台运营方（customer_id=1）豁免订阅约束。开发库历史账号均归该客户，
故平台方按「全局启用的子系统」放行，新客户（customer_id>1）才执行「订阅 + 菜单权限」过滤。

主系统正式标识为 main；空 sub_code 表示未指定，由统一归一层落到它。
"""
from functools import wraps

from flask import g, jsonify

import db
from . import cache
from .rbac import load_identity
from .subsystem_code import MAIN_CODE, normalize as _normalize_sub_code

PLATFORM_CUSTOMER_ID = 1

# 全局启用子系统编码缓存：key 纳入 permission_version，子系统增删改/启停自动失效。
SUBSYSTEM_TTL = 300


def _permission_version_snapshot():
    try:
        row = db.query(
            "SELECT config_value FROM sys_config WHERE config_key = 'permission_version' LIMIT 1",
            one=True,
        )
        return str((row or {}).get("config_value") or "0")
    except Exception:  # noqa: BLE001 - 缺表/库不可用时退化为 0，靠 TTL 兜底
        return "0"


def customer_id_of(user):
    """读取用户客户归属；current_user() 的投影不含该列，需单独查询。"""
    if not user:
        return 0
    row = db.query(
        "SELECT customer_id FROM users WHERE id = %s", (user["id"],), one=True
    )
    return int((row or {}).get("customer_id") or 0)


def is_platform_customer(customer_id):
    """平台运营方豁免订阅约束，避免现网切换器因历史数据只剩控制台。"""
    return int(customer_id or 0) == PLATFORM_CUSTOMER_ID


def is_platform_admin(user):
    """平台超管判定：账号归属平台运营方(customer_id=1)且持有 admin 角色。

    共用角色模型下 admin 模板被所有客户引用，不能再用 role.customer_id=0 判定，
    否则客户方 admin 会被误判为平台超管。平台归属是唯一可靠的隔离边界。
    """
    if not user:
        return False
    cid = customer_id_of(user)
    if not is_platform_customer(cid):
        return False
    related = db.query(
        "SELECT 1 FROM sys_user_role ur JOIN sys_role r ON r.id = ur.role_id "
        "WHERE ur.user_id = %s AND r.role_code = 'admin' AND r.status = 1",
        (user["id"],), one=True,
    )
    return bool(related) or user.get("role") == "admin"


def sub_code_from_request(request):
    """从挂载前缀或请求路径推导子系统编码；平台自身的 API 归为主系统。"""
    script = (request.environ.get("SCRIPT_NAME") or "").strip("/").split("/")[0]
    if script in ("video", "property", "school"):
        return script
    path = request.path or ""
    if path.startswith("/video/"):
        return "video"
    if path.startswith("/property/"):
        return "property"
    if path.startswith("/school/"):
        return "school"
    return MAIN_CODE


def _subscribed_codes(customer_id):
    """客户已订阅且有效、全局启用的子系统编码（按子系统排序）。"""
    rows = db.query(
        "SELECT s.sub_code FROM sys_customer_subsystem c "
        "JOIN sys_subsystem s ON s.sub_code = c.sub_code "
        "WHERE c.customer_id = %s AND c.enabled_flag = 1 AND s.enabled_flag = 1 "
        "AND (c.expires_at IS NULL OR c.expires_at > NOW()) "
        "ORDER BY s.sort_no, s.id",
        (customer_id,),
    ) or []
    return [row["sub_code"] for row in rows]


def _global_codes():
    """全局启用的子系统编码；平台运营方使用（读多写少，走版本号失效缓存）。"""
    version = _permission_version_snapshot()
    return cache.remember(f"system:subs:{version}", SUBSYSTEM_TTL, _query_global_codes)


def _query_global_codes():
    rows = db.query(
        "SELECT sub_code FROM sys_subsystem WHERE enabled_flag = 1 ORDER BY sort_no, id"
    ) or []
    return [row["sub_code"] for row in rows]


def _permitted_codes(user, codes):
    """在候选子系统中，按用户菜单权限进一步过滤；超管只受候选集约束。"""
    permissions = set(load_identity(user)["permissions"])
    if "*" in permissions:
        return list(codes)
    if not codes:
        return []
    marks = ",".join(["%s"] * len(codes))
    rows = db.query(
        f"SELECT DISTINCT COALESCE(NULLIF(m.sub_code, ''), 'main') AS sub_code, "
        "m.permission_code FROM sys_menu m WHERE m.status = 1 AND m.permission_code <> '' "
        f"AND COALESCE(NULLIF(m.sub_code, ''), 'main') IN ({marks})",
        tuple(codes),
    ) or []
    granted = {
        _normalize_sub_code(row["sub_code"])
        for row in rows if row["permission_code"] in permissions
    }
    return [code for code in codes if code in granted]


def active_subsystem_codes(user, customer_id=None):
    """当前用户可见子系统编码：平台方看全部，客户按订阅 + 该系统的菜单权限。"""
    if not user:
        return []
    resolved = customer_id_of(user) if customer_id is None else int(customer_id or 0)
    if is_platform_customer(resolved):
        return _global_codes()
    customer = db.query(
        "SELECT status FROM sys_customer WHERE id = %s", (resolved,), one=True
    )
    if not customer or not customer["status"]:
        return []
    return _permitted_codes(user, _subscribed_codes(resolved))


def permissions_for(user, sub_code):
    """用户在指定子系统下的权限码列表；超管返回该系统全部权限码。"""
    if not user:
        return []
    code = _normalize_sub_code(sub_code)
    permissions = load_identity(user)["permissions"]
    if "*" in permissions:
        rows = db.query(
            "SELECT DISTINCT permission_code FROM sys_menu WHERE status = 1 "
            "AND permission_code <> '' "
            "AND COALESCE(NULLIF(sub_code, ''), 'main') = %s",
            (code,),
        ) or []
        return [row["permission_code"] for row in rows]
    if not permissions:
        return []
    marks = ",".join(["%s"] * len(permissions))
    rows = db.query(
        "SELECT DISTINCT permission_code FROM sys_menu WHERE status = 1 "
        "AND permission_code <> '' "
        f"AND COALESCE(NULLIF(sub_code, ''), 'main') = %s "
        f"AND permission_code IN ({marks})",
        (code,) + tuple(permissions),
    ) or []
    return [row["permission_code"] for row in rows]


def sub_permissions(user):
    """按子系统分组的权限码，供前端按 subCode 判定功能可见性。"""
    result = {}
    if not user:
        return result
    permissions = load_identity(user)["permissions"]
    if "*" in permissions:
        rows = db.query(
            "SELECT DISTINCT COALESCE(NULLIF(sub_code, ''), 'main') AS sub_code, "
            "permission_code FROM sys_menu WHERE status = 1 AND permission_code <> ''"
        ) or []
        for row in rows:
            result.setdefault(_normalize_sub_code(row["sub_code"]), []).append(row["permission_code"])
        return result
    if not permissions:
        return result
    marks = ",".join(["%s"] * len(permissions))
    rows = db.query(
        "SELECT DISTINCT COALESCE(NULLIF(sub_code, ''), 'main') AS sub_code, "
        "permission_code FROM sys_menu WHERE status = 1 AND permission_code <> '' "
        f"AND permission_code IN ({marks})",
        tuple(permissions),
    ) or []
    for row in rows:
        result.setdefault(_normalize_sub_code(row["sub_code"]), []).append(row["permission_code"])
    return result


def has_subscription(user, sub_code):
    """用户所属客户是否可访问子系统：平台方恒放行，客户需订阅有效。"""
    if not user:
        return False
    resolved = customer_id_of(user)
    if is_platform_customer(resolved):
        return True
    return sub_code in _subscribed_codes(resolved)


def require_subscribed(sub_code):
    """子系统 API 守卫：平台方放行；客户未订阅该系统返回 403。"""
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            user = getattr(g, "user", None)
            if not user:
                return jsonify({"code": 1, "msg": "未登录或登录已过期", "data": None}), 401
            if not has_subscription(user, sub_code):
                return jsonify({
                    "code": 1, "msg": "当前客户未订阅该子系统", "data": None
                }), 403
            return fn(*args, **kwargs)
        return wrapper
    return decorator


def resolve_context(user, request):
    """推导审计三元组写入 g.audit_*；已显式设置的字段不覆盖。

    有迹可查铁律：主体未知（未登录）时客户归属为 None（落库 NULL），
    不以 0 充当归属占位——0 不是 sys_customer 中的合法 ID。
    """
    if not hasattr(g, "audit_customer_id"):
        g.audit_customer_id = (customer_id_of(user) or None) if user else None
    if not hasattr(g, "audit_sub_code"):
        g.audit_sub_code = sub_code_from_request(request) if user else ""
    if not hasattr(g, "audit_permission_code"):
        g.audit_permission_code = ""
    return {
        "customer_id": g.audit_customer_id,
        "sub_code": g.audit_sub_code,
        "permission_code": g.audit_permission_code,
    }
