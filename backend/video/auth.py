"""认证工具：密码哈希、会话登录态、登录校验装饰器"""
from functools import wraps

from flask import g, has_app_context, jsonify, session
from werkzeug.security import check_password_hash, generate_password_hash

import db

SESSION_KEY = "user_id"


def hash_password(password):
    """生成密码哈希（pbkdf2，自动加盐）"""
    return generate_password_hash(password)


def verify_password(password_hash, password):
    """校验密码与哈希是否匹配"""
    return check_password_hash(password_hash, password)


def set_login(user_id):
    """写入登录态（cookie 签名会话）"""
    session[SESSION_KEY] = user_id
    session.permanent = True  # 配合 PERMANENT_SESSION_LIFETIME 长效保持


def clear_login():
    """清除登录态"""
    session.pop(SESSION_KEY, None)


def current_user():
    """返回当前登录用户（dict：id/username/role/created_at/avatar），未登录返回 None"""
    uid = session.get(SESSION_KEY)
    if not uid:
        return None
    return db.query(
        "SELECT id, username, role, created_at, avatar FROM users WHERE id = %s", (uid,), one=True
    )


def is_super_admin(user):
    """判断是否视频子系统超管：权限码 video:admin:* 或 users.role 快照 admin。"""
    return bool(user) and video_role_level(user) == "admin"


# 角色层级：admin 超级管理员(3) > manager 管理员(2) / reviewer 审核员(2) > user 普通用户(1)
ROLE_LEVELS = {"admin": 3, "manager": 2, "reviewer": 2, "user": 1}

# 「平级及以下」的角色集合：管理员可见/可审这些用户上传的视频（reviewer 归入平级）
LOWER_ROLES = ("manager", "reviewer", "user")
LOWER_ROLES_SQL = "('manager', 'reviewer', 'user')"

# 视频子系统权限码 → 角色的推导规则（中控按 sub_code 切片授权）
# admin 专属：站点/存储管理；audit/taxonomy 为审核与分类管理，推导 reviewer。
ADMIN_PERMISSION_CODES = ("video:admin:view", "video:admin:manage", "video:admin:log")
AUDIT_PERMISSION_CODES = (
    "video:audit:list", "video:audit:review",
    "video:taxonomy:list", "video:taxonomy:manage", "video:taxonomy:review",
)


def _video_permission_codes(user):
    """取用户在 video 子系统下的权限码；读取失败返回空集，回退 users.role 快照。"""
    if not user:
        return set()
    try:
        from core.customer_context import permissions_for
        return set(permissions_for(user, "video") or [])
    except Exception:  # noqa: BLE001 - RBAC 不可用时维持旧行为
        return set()


def video_role_level(user):
    """兼容层：返回视频子系统的有效角色编码。

    优先按用户在 video 子系统下的权限码推导：
    - 含 video:admin:* → admin（超管）；
    - 含 video:audit:* / video:taxonomy:* → reviewer（审核/分类管理）；
    - 无任何 video 权限码 → 回退 users.role 快照，保证现网账号行为不变。

    现网 manager/reviewer 分配的权限码完全一致（audit + taxonomy），无法仅凭权限码
    区分；两者审核权相同。保留 manager 快照时按 manager 返回以维持其「平级及以下」
    可见范围，其余快照按 reviewer（全量可见）推导。
    """
    if not user:
        return "user"
    codes = _video_permission_codes(user)
    if any(code in codes for code in ADMIN_PERMISSION_CODES):
        return "admin"
    if any(code in codes for code in AUDIT_PERMISSION_CODES):
        # 快照为 manager 时保留 manager 的受限可见范围，其余按 reviewer。
        snapshot = user.get("role")
        return "manager" if snapshot == "manager" else "reviewer"
    return user.get("role") or "user"


def role_level(user):
    """返回角色层级数字，用于平级及以下判断；未知角色按普通用户处理"""
    return ROLE_LEVELS.get(video_role_level(user), 1)


def can_audit(user):
    """是否有审核权：超管 admin、管理员 manager（限平级及以下）与独立审核员 reviewer"""
    return bool(user) and video_role_level(user) in ("admin", "reviewer", "manager")


def visible_sql(user):
    """「可观看」SQL 条件片段。列名统一带 videos 别名 `v.`

    （videos 与 tags 现都含 audit_status 列，多表 JOIN 查询中必须加表前缀，否则列歧义；
    为保持所有调用点一致，单表查询也已统一写成 `FROM videos v`。）

    - 超管 / 审核员：全部视频可见；
    - 管理员（manager）：平级及以下用户（manager / reviewer / user）的全部视频可见（含待审核），
      超管上传的视频不可见；
    - 普通用户：本人视频 OR 已通过审核的公开视频。

    角色判定走 video_role_level 兼容层：中控按 video 子系统授予的权限码优先，
    无权限码时回退 users.role 快照。"""
    role = video_role_level(user)
    if role in ("admin", "reviewer"):
        return "TRUE", []
    if role == "manager":
        return (
            f"v.user_id IN (SELECT id FROM users WHERE role IN {LOWER_ROLES_SQL})",
            [],
        )
    return "(v.user_id = %s OR (v.is_public = 1 AND v.audit_status = 1))", [user["id"]]


def manageable_sql(user):
    """「可管理」SQL 条件片段（编辑/删除/公开设置）：本人视频 OR 超管全部"""
    if is_super_admin(user):
        return "TRUE", []
    return "user_id = %s", [user["id"]]


def require_admin(fn):
    """视图装饰器：仅超级管理员可访问（普通用户/审核员返回 403），需在 require_login 之后使用"""

    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not is_super_admin(g.user):
            return jsonify({"code": 1, "msg": "需要管理员权限"}), 403
        return fn(*args, **kwargs)

    return wrapper


def require_auditor(fn):
    """视图装饰器：超管或独立审核员可执行审核动作，需在 require_login 之后使用"""

    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not can_audit(g.user):
            return jsonify({"code": 1, "msg": "需要审核权限"}), 403
        return fn(*args, **kwargs)

    return wrapper


def require_login(fn):
    """视图装饰器：未登录返回 401；登录后通过 g.user 注入当前用户"""

    @wraps(fn)
    def wrapper(*args, **kwargs):
        user = current_user()
        if not user:
            return jsonify({"code": 1, "msg": "未登录或登录已过期"}), 401
        g.user = user
        return fn(*args, **kwargs)

    return wrapper
