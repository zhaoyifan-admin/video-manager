"""认证接口：注册 / 登录 / 退出 / 当前用户 / 修改密码 / 头像（/api/auth）。

用户与角色管理已移至主系统控制台（/api/video-admin/admin），视频侧仅保留本人账号相关操作。
"""
import os
import re
import uuid

from flask import Blueprint, g, request, send_file, session

import config
import db
from auth import (
    KICKED_MSG,
    SESSION_KEY,
    clear_login,
    current_user,
    hash_password,
    require_login,
    set_login,
    verify_password,
    video_role_level,
)
from responses import ok, fail
from core.audit import record_login
from core.rbac import has_active_role, load_identity
from core.customer_context import customer_id_of, sub_permissions
from core import captcha as captcha_core
from core import captcha_config

bp = Blueprint("auth", __name__, url_prefix="/api/auth")

# 用户名：2-50 位，中文 / 字母 / 数字 / 下划线
USERNAME_RE = re.compile(r"^[\w\u4e00-\u9fa5]{2,50}$")

# 头像允许的文件类型与体积上限（本地私人服务，限制到 5MB 即可）
ALLOWED_AVATAR_EXTS = {".png", ".jpg", ".jpeg", ".gif", ".webp"}
AVATAR_MAX_BYTES = 5 * 1024 * 1024
_AVATAR_MIME = {
    ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
    ".gif": "image/gif", ".webp": "image/webp",
}


def _public(user):
    identity = load_identity(user)
    return {
        "id": user["id"],
        "username": user["username"],
        "role": user.get("role", "user"),
        # 兼容层推导的有效角色：中控按 video 权限码授权时优先，前端 UI 用它判定入口。
        "effectiveRole": video_role_level(user),
        "avatar": user.get("avatar") or "",
        "roles": identity["roles"],
        "permissions": identity["permissions"],
        # 客户维度与按子系统切片的权限；permissions 扁平数组保持不动以兼容既有前端。
        "customerId": customer_id_of(user),
        "subPermissions": sub_permissions(user),
    }


def _avatars_root():
    """头像目录的绝对路径（uploads/avatars），不存在则创建"""
    root = os.path.realpath(os.path.join(config.BASE_DIR, "uploads", "avatars"))
    os.makedirs(root, exist_ok=True)
    return root


def _safe_avatar_path(rel_path):
    """把相对路径解析成头像目录内的绝对路径；越界或非法返回 None（防目录穿越）"""
    if not rel_path:
        return None
    full = os.path.realpath(os.path.join(config.BASE_DIR, rel_path))
    root = _avatars_root()
    if full == root or full.startswith(root + os.sep):
        return full
    return None


def _check_username(username):
    """用户名占用检测：返回 (可用, 提示语)。注册实时提示与提交校验共用。"""
    if not USERNAME_RE.match(username):
        return False, "用户名需 2-50 位，仅限中文、字母、数字、下划线"
    if db.query("SELECT id FROM users WHERE username = %s", (username,), one=True):
        return False, "该用户名已被注册"
    return True, "该用户名可用"


@bp.get("/config")
def client_config():
    """前端启动时读取的公开配置：注册开关、单用户配额、验证码开关与题型"""
    return ok({
        "registrationEnabled": bool(getattr(config, "REGISTRATION_ENABLED", True)),
        "maxVideosPerUser": int(getattr(config, "MAX_VIDEOS_PER_USER", 0) or 0),
        "captchaEnabled": bool(getattr(config, "CAPTCHA_ENABLED", False)),
        "captchaType": captcha_config.get_captcha_type(
            str(request.args.get("subsystem") or "").strip() or None
        ),
    })


@bp.get("/check-username")
def check_username():
    """注册用户名实时防重检测（输入框失焦/防抖调用）"""
    if not getattr(config, "REGISTRATION_ENABLED", True):
        return ok({"available": False, "message": "本站已关闭新用户注册"})
    username = (request.args.get("username") or "").strip()
    available, message = _check_username(username)
    return ok({"available": available, "message": message})


@bp.post("/register")
def register():
    if not getattr(config, "REGISTRATION_ENABLED", True):
        return fail("本站已关闭新用户注册，请联系管理员")
    data = request.get_json(silent=True) or {}
    username = (data.get("username") or "").strip()
    password = str(data.get("password") or "")
    available, message = _check_username(username)
    if not available:
        return fail(message)
    if len(password) < 6:
        return fail("密码至少 6 位")
    # 注册必须与默认角色绑定在同一事务内：无角色账号将被登录入口拒绝。
    from core.modules.system.support import get_conn, sync_user_roles

    conn = get_conn()
    try:
        conn.execute(
            "INSERT INTO users (username, password_hash) VALUES (%s, %s)",
            (username, hash_password(password)),
        )
        user_id = conn.lastrowid
        sync_user_roles(conn, user_id, ["user"], 1, sub_code="main")
        conn.commit()
    except Exception:
        conn.rollback()
        # 并发注册同名撞 UNIQUE 索引：按防重失败处理，避免 500。
        exists = db.query("SELECT id FROM users WHERE username = %s", (username,), one=True)
        return fail("该用户名已被注册" if exists else "注册失败，请联系管理员")
    finally:
        conn.close()
    user = db.query("SELECT id, username FROM users WHERE username = %s", (username,), one=True)
    set_login(user["id"])  # 注册即登录
    return ok(_public(user))


def _captcha_required() -> bool:
    """是否强制行为验证码：全局开关开启，且请求来自主系统（视频子系统 SCRIPT_NAME=/video 不校验）。"""
    if not bool(getattr(config, "CAPTCHA_ENABLED", False)):
        return False
    return not (request.environ.get("SCRIPT_NAME") or "").lstrip("/").startswith("video")


@bp.post("/login")
def login():
    data = request.get_json(silent=True) or {}
    username = (data.get("username") or "").strip()
    password = str(data.get("password") or "")
    # 行为验证码二次校验：主系统登录必须先通过 /api/captcha/verify。
    if _captcha_required():
        verification = captcha_core.verify_captcha(str(data.get("captchaVerification") or ""))
        if verification["repCode"] != "0000":
            return fail(verification.get("repMsg") or "请先完成安全验证")
    user = db.query(
        "SELECT id, username, role, password_hash FROM users WHERE username = %s",
        (username,),
        one=True,
    )
    # 子系统登录页复用平台统一认证时，请求体带 subsystem 标明入口；
    # 未带时按挂载前缀 / 请求路径推导（视频 /video，平台 main）。
    requested_sub = str(data.get("subsystem") or "")
    sub_code = requested_sub if requested_sub in ("main", "video", "property", "school") else ""
    if not sub_code:
        from core.customer_context import sub_code_from_request
        sub_code = sub_code_from_request(request)
    customer_id = customer_id_of(user) if user else 0
    # 供 after_request 操作日志使用：resolve_context 不覆盖已显式写入的 g.audit_*。
    g.audit_customer_id = customer_id
    g.audit_sub_code = sub_code
    g.audit_permission_code = ""
    if not user or not verify_password(user["password_hash"], password):
        # P3 登录审计：失败也记，密码错误不回传具体账号是否存在的提示。
        try:
            record_login(
                user_id=user["id"] if user else 0,
                account=username, success=False, fail_reason="用户名或密码错误",
                customer_id=customer_id, sub_code=sub_code,
            )
        except Exception:  # noqa: BLE001 - 审计不影响登录
            pass
        return fail("用户名或密码错误")
    # 无角色账号禁止登录：角色是菜单与权限码的唯一来源，空角色账号登录后没有任何可用功能。
    if not has_active_role(user["id"]):
        try:
            record_login(
                user_id=user["id"], account=username, success=False,
                fail_reason="账号未分配角色", customer_id=customer_id, sub_code=sub_code,
            )
        except Exception:  # noqa: BLE001 - 审计不影响登录
            pass
        return fail("账号未分配角色，请联系管理员")
    set_login(user["id"])
    try:
        record_login(user_id=user["id"], account=username, success=True,
                     customer_id=customer_id, sub_code=sub_code)
    except Exception:  # noqa: BLE001 - 审计不影响登录
        pass
    return ok(_public(user))


@bp.post("/logout")
@require_login
def logout():
    # 退出时清空本人「继续观看」续播进度，下次登录不再残留上次进度
    try:
        db.execute("DELETE FROM watch_history WHERE user_id = %s", (g.user["id"],))
    except Exception:
        # 续播表异常不影响正常退出
        pass
    clear_login()
    return ok()


@bp.get("/me")
def me():
    user = current_user()
    if not user:
        # 会话残留 user_id 但令牌失配 → 被新登录踢下线，前端弹下线提示
        if session.get(SESSION_KEY):
            return jsonify({"code": 1, "msg": KICKED_MSG, "kicked": True}), 401
        return fail("未登录", 401)
    return ok(_public(user))


@bp.post("/change-password")
@require_login
def change_password():
    """修改本人登录密码：校验当前密码正确且新密码合规后更新哈希"""
    data = request.get_json(silent=True) or {}
    old_pwd = str(data.get("oldPassword") or "")
    new_pwd = str(data.get("newPassword") or "")
    if not old_pwd:
        return fail("请输入当前密码")
    if len(new_pwd) < 6:
        return fail("新密码至少 6 位")
    row = db.query(
        "SELECT password_hash FROM users WHERE id = %s", (g.user["id"],), one=True
    )
    if not row or not verify_password(row["password_hash"], old_pwd):
        return fail("当前密码不正确")
    db.execute(
        "UPDATE users SET password_hash = %s WHERE id = %s",
        (hash_password(new_pwd), g.user["id"]),
    )
    return ok({"msg": "密码已修改"})


@bp.post("/avatar")
@require_login
def upload_avatar():
    """上传本人头像：仅接受图片类型，存入 uploads/avatars，并清理旧头像文件避免堆积"""
    file = request.files.get("file")
    if not file or not file.filename:
        return fail("请选择要上传的头像图片")
    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in ALLOWED_AVATAR_EXTS:
        return fail("仅支持 png / jpg / jpeg / gif / webp 格式的头像")
    file.seek(0, os.SEEK_END)
    size = file.tell()
    file.seek(0)
    if size > AVATAR_MAX_BYTES:
        return fail("头像文件过大（请控制在 5MB 以内）")
    name = f"{uuid.uuid4().hex}{ext}"
    dest = os.path.join(_avatars_root(), name)
    file.save(dest)
    # 先取旧头像路径，更新字段后再删除旧文件（保证失败也不丢当前头像）
    old = db.query("SELECT avatar FROM users WHERE id = %s", (g.user["id"],), one=True)
    old_rel = old["avatar"] if old else None
    db.execute(
        "UPDATE users SET avatar = %s WHERE id = %s",
        (f"uploads/avatars/{name}", g.user["id"]),
    )
    if old_rel:
        old_full = _safe_avatar_path(old_rel)
        if old_full and os.path.isfile(old_full):
            try:
                os.remove(old_full)
            except OSError:
                pass
    return ok({"avatar": f"uploads/avatars/{name}"})


@bp.get("/avatar")
@require_login
def get_avatar():
    """按登录态流式返回本人头像图片；未设置或文件缺失返回 404（前端回退首字母）"""
    row = db.query("SELECT avatar FROM users WHERE id = %s", (g.user["id"],), one=True)
    rel = row["avatar"] if row else None
    full = _safe_avatar_path(rel)
    if not full or not os.path.isfile(full):
        return fail("未设置头像", 404)
    mime = _AVATAR_MIME.get(os.path.splitext(full)[1].lower(), "application/octet-stream")
    return send_file(full, mimetype=mime, conditional=True)
