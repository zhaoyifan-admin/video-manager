"""认证工具：密码哈希、会话登录态、登录校验装饰器"""
import secrets
from functools import wraps

from flask import g, has_app_context, jsonify, session
from werkzeug.security import check_password_hash, generate_password_hash

import db

SESSION_KEY = "user_id"
SESSION_TOKEN_KEY = "session_token"

KICKED_MSG = "您的账号已在其他设备登录，您已被迫下线"


def hash_password(password):
    """生成密码哈希（pbkdf2，自动加盐）"""
    return generate_password_hash(password)


def verify_password(password_hash, password):
    """校验密码与哈希是否匹配"""
    return check_password_hash(password_hash, password)


def set_login(user_id):
    """写入登录态（cookie 签名会话）并登记会话令牌。

    同账号互踢：每次登录生成新令牌写入 users.session_token，旧会话所持
    旧令牌在下次请求校验时失配，即被判定下线（配合 require_login 的提示）。
    """
    token = secrets.token_hex(16)
    db.execute("UPDATE users SET session_token = %s WHERE id = %s", (token, user_id))
    session[SESSION_KEY] = user_id
    session[SESSION_TOKEN_KEY] = token
    session.permanent = True  # 配合 PERMANENT_SESSION_LIFETIME 长效保持


def clear_login():
    """清除登录态"""
    session.pop(SESSION_KEY, None)
    session.pop(SESSION_TOKEN_KEY, None)


def current_user():
    """返回当前登录用户（dict：id/username/role/created_at/avatar），未登录或被踢返回 None"""
    uid = session.get(SESSION_KEY)
    if not uid:
        return None
    user = db.query(
        "SELECT id, username, role, created_at, avatar, session_token FROM users WHERE id = %s", (uid,), one=True
    )
    if not user:
        return None
    # 同账号互踢：库中令牌已被新登录刷新，而本会话仍持旧令牌（或未登记）→ 视为已下线。
    # 库中令牌为空串（从未在新版登录）时保持兼容，不判定下线。
    if (user.get("session_token") or "") and session.get(SESSION_TOKEN_KEY) != user["session_token"]:
        return None
    return user


def is_super_admin(user):
    """判断是否视频子系统超管：权限码 video:admin:* 或 users.role 快照 admin。"""
    return bool(user) and video_role_level(user) == "admin"


# 角色层级：admin 超级管理员(3) > manager 管理员(2) > user 普通用户(1)
# （reviewer 审核员已并入 manager：审核能力统一由 manager 承担）
ROLE_LEVELS = {"admin": 3, "manager": 2, "user": 1}

# 「平级及以下」的角色集合：管理员可见/可审这些用户上传的视频
LOWER_ROLES = ("manager", "user")
LOWER_ROLES_SQL = "('manager', 'user')"

# 视频子系统权限码 → 角色的推导规则（中控按 sub_code 切片授权）
# admin 专属：站点/存储管理；audit/taxonomy 为审核与分类管理，推导 manager。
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
    - 含 video:audit:* / video:taxonomy:* → manager（审核/分类管理）；
    - 无任何 video 权限码 → 回退 users.role 快照，保证现网账号行为不变。

    reviewer 审核员角色已并入 manager：凡持有审核类权限码的用户一律按
    manager 推导，可见范围统一走「平级及以下」规则。
    """
    if not user:
        return "user"
    codes = _video_permission_codes(user)
    if any(code in codes for code in ADMIN_PERMISSION_CODES):
        return "admin"
    if any(code in codes for code in AUDIT_PERMISSION_CODES):
        return "manager"
    return user.get("role") or "user"


def role_level(user):
    """返回角色层级数字，用于平级及以下判断；未知角色按普通用户处理"""
    return ROLE_LEVELS.get(video_role_level(user), 1)


def can_audit(user):
    """是否有审核权：超管 admin 或管理员 manager（reviewer 已并入 manager）"""
    return bool(user) and video_role_level(user) in ("admin", "manager")


def visible_sql(user):
    """「可观看」SQL 条件片段。列名统一带 videos 别名 `v.`

    （videos 与 tags 现都含 audit_status 列，多表 JOIN 查询中必须加表前缀，否则列歧义；
    为保持所有调用点一致，单表查询也已统一写成 `FROM videos v`。）

    - 超管：全部视频可见；
    - 管理员（manager）：平级及以下用户（manager / user）的全部视频可见（含待审核），
      超管上传的视频不可见；
    - 普通用户：本人视频 OR 已通过审核的公开视频。

    角色判定走 video_role_level 兼容层：中控按 video 子系统授予的权限码优先，
    无权限码时回退 users.role 快照。"""
    role = video_role_level(user)
    if role == "admin":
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
    """视图装饰器：仅超级管理员可访问（普通用户/管理员返回 403），需在 require_login 之后使用"""

    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not is_super_admin(g.user):
            return jsonify({"code": 1, "msg": "需要管理员权限"}), 403
        return fn(*args, **kwargs)

    return wrapper


def require_auditor(fn):
    """视图装饰器：超管或管理员可执行审核动作，需在 require_login 之后使用"""

    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not can_audit(g.user):
            return jsonify({"code": 1, "msg": "需要审核权限"}), 403
        return fn(*args, **kwargs)

    return wrapper


def require_login(fn):
    """视图装饰器：未登录返回 401；登录后通过 g.user 注入当前用户。

    会话残留 user_id 但令牌校验失败（同账号新登录互踢）时，返回带
    kicked 标记的 401，前端据此弹出「已在其他设备登录」的下线提示。
    """

    @wraps(fn)
    def wrapper(*args, **kwargs):
        user = current_user()
        if not user:
            if session.get(SESSION_KEY):
                return jsonify({"code": 1, "msg": KICKED_MSG, "kicked": True, "data": None}), 401
            return jsonify({"code": 1, "msg": "未登录或登录已过期"}), 401
        g.user = user
        return fn(*args, **kwargs)

    return wrapper
