"""智慧校园子系统 WSGI 入口。

挂载后 URL 分区：
  /school/            智慧校园前端
  /school/api/*       业务接口（统一 code === 0 响应）
  /school/api/auth/*  当前用户 / 菜单（与平台共享签名会话）
"""
from __future__ import annotations

import os
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from flask import Flask, g, jsonify, request, send_from_directory, session
from flask.json.provider import DefaultJSONProvider
from flask_cors import CORS
from werkzeug.exceptions import HTTPException

from config import (
    CORS_ORIGINS,
    DEBUG,
    HOST,
    MAX_UPLOAD_BYTES,
    PORT,
    PROJECT_ROOT,
    SECRET_KEY,
    SESSION_LIFETIME_DAYS,
)

from core import audit
from core.customer_context import has_subscription

from .auth import current_user
from .core.responses import fail, ok
from .domains import register_blueprints

DIST_DIR = os.path.join(PROJECT_ROOT, "apps", "school", "dist")


class SchoolJSONProvider(DefaultJSONProvider):
    """业务数据的 JSON 序列化。

    MySQL 的 TIME 列会被 PyMySQL 读成 `timedelta`，标准 Flask 序列化器
    不认识这个类型，会让整个列表接口 500。这里统一转换：

    - `datetime` / `date` → ISO 8601 字符串
    - `time` → `HH:MM:SS`
    - `timedelta` → `HH:MM:SS`（TIME 列的正常形态）
    - `Decimal` → float（金额字段避免精度丢失到 JS 侧）
    """

    @staticmethod
    def default(obj):
        if isinstance(obj, datetime):
            return obj.isoformat(sep=" ", timespec="seconds")
        if isinstance(obj, date):
            return obj.isoformat()
        if isinstance(obj, time):
            return obj.strftime("%H:%M:%S")
        if isinstance(obj, timedelta):
            total = int(obj.total_seconds())
            sign = "-" if total < 0 else ""
            total = abs(total)
            return f"{sign}{total // 3600:02d}:{total % 3600 // 60:02d}:{total % 60:02d}"
        if isinstance(obj, Decimal):
            return float(obj)
        if isinstance(obj, (set, frozenset)):
            return list(obj)
        if isinstance(obj, bytes):
            return obj.decode("utf-8", errors="replace")
        return DefaultJSONProvider.default(obj)


def _validate_secret() -> None:
    if (not SECRET_KEY or len(SECRET_KEY) < 32
            or "change-me" in SECRET_KEY or "请更换" in SECRET_KEY):
        raise RuntimeError(
            "SECRET_KEY 仍是占位符或过弱，请生成 64 位随机串后写入 backend/config.py")


def _is_subsystem_admin(user_id: int) -> bool:
    """账号是否为主系统派驻的子系统管理员。

    判定依据 `users.is_subsystem_admin`，该标记由主系统登记，
    校园侧不可修改（设计说明书 2.5.1 账号可维护性）。
    """
    if not user_id:
        return False
    from .db import query

    row = query(
        "SELECT is_subsystem_admin FROM users WHERE id = %s",
        (int(user_id),),
        one=True,
    )
    return bool(row and int(row.get("is_subsystem_admin") or 0) == 1)


def _audit_route(path: str, method: str) -> tuple[str, str]:
    """把写请求映射为 (module_code, action_code)。"""
    parts = [p for p in path[len("/api/"):].split("/") if p] if path.startswith("/api/") else []
    if not parts:
        return "", ""
    resource = parts[0]
    module = f"school:{resource}"
    action = {"POST": "create", "PUT": "update", "PATCH": "update", "DELETE": "delete"}.get(method, "action")
    tail = parts[-1] if len(parts) > 2 else ""
    if tail in ("handle", "publish", "withdraw", "dispatch", "finish", "confirm",
                "rectify", "collect", "generate", "topup", "like", "read", "notify"):
        action = tail
    return module, action


def create_app() -> Flask:
    """创建并配置子系统应用。"""
    _validate_secret()
    app = Flask(__name__, static_folder=None)
    app.json = SchoolJSONProvider(app)
    if CORS_ORIGINS:
        CORS(app, origins=CORS_ORIGINS, supports_credentials=True)
    app.secret_key = SECRET_KEY
    app.config["MAX_CONTENT_LENGTH"] = MAX_UPLOAD_BYTES
    app.permanent_session_lifetime = timedelta(days=SESSION_LIFETIME_DAYS)
    app.config["SESSION_COOKIE_HTTPONLY"] = True
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

    from .db import close_request_conn
    app.teardown_appcontext(close_request_conn)

    register_blueprints(app)

    @app.before_request
    def _require_subscription():
        """业务接口校验学校订阅；身份接口放行以便前端获知登录态与权限。"""
        path = request.path or ""
        if not path.startswith("/api/") or path.startswith("/api/auth/"):
            return None
        user = current_user()
        if user and not has_subscription(user, "school"):
            return fail("当前客户未订阅智慧校园平台", 403)
        return None

    @app.before_request
    def _audit_start():
        import time
        g._audit_start = time.monotonic()
        g.audit_sub_code = "school"

    @app.after_request
    def _audit_operate(response):
        if request.path.startswith("/api/") and request.method in ("POST", "PUT", "PATCH", "DELETE"):
            module, action = _audit_route(request.path, request.method)
            if module:
                try:
                    audit.record_operate(module, action, response.status_code < 400)
                except Exception:  # noqa: BLE001 - 审计绝不影响响应
                    pass
        return response

    @app.get("/api/auth/me")
    def auth_me():
        """当前登录用户信息。

        与平台 `/api/auth/me` 保持同一套投影口径：前端路由守卫按 `permissions`
        判定菜单可见性，缺字段会导致所有页面被判定为无权限。
        """
        user = current_user()
        if not user:
            # 会话残留 user_id 但令牌失配 → 被新登录踢下线，前端弹下线提示
            from .auth import KICKED_MSG, SESSION_KEY
            if session.get(SESSION_KEY):
                return jsonify({"code": 1, "msg": KICKED_MSG, "kicked": True, "data": None}), 401
            return jsonify({"code": 1, "msg": "未登录或登录已过期", "data": None}), 401
        from core.customer_context import customer_id_of, sub_permissions
        from core.rbac import load_identity
        identity = load_identity(user)
        # 登录者是否为主系统派驻的子系统管理员。
        # 前端据此展示治理特权入口与只读态提示；该标记只读，校园侧不可修改。
        # 本接口未挂 @require_login，租户上下文未装配，故此处直接查库判定。
        is_subsystem_admin = _is_subsystem_admin(user["id"])
        return ok({
            "id": user["id"],
            "username": user["username"],
            "role": user.get("role"),
            "avatar": user.get("avatar") or "",
            "roles": identity.get("roles") or [],
            "permissions": identity.get("permissions") or [],
            "customerId": customer_id_of(user),
            "subPermissions": sub_permissions(user),
            "isSubsystemAdmin": is_subsystem_admin,
        })

    @app.get("/api/auth/menus")
    def auth_menus():
        """当前用户可见的智慧校园菜单树（源自平台 sys_menu，sub_code = school）。"""
        user = current_user()
        if not user:
            from .auth import KICKED_MSG, SESSION_KEY
            if session.get(SESSION_KEY):
                return jsonify({"code": 1, "msg": KICKED_MSG, "kicked": True, "data": None}), 401
            return jsonify({"code": 1, "msg": "未登录或登录已过期", "data": None}), 401
        from core.rbac import load_subtree_menus
        tree = load_subtree_menus(user, "school")
        return ok({"items": tree, "homeCode": "school-dashboard"})

    @app.route("/", defaults={"path": ""})
    @app.route("/<path:path>")
    def serve_frontend(path: str):
        if path and os.path.isfile(os.path.join(DIST_DIR, path)):
            return send_from_directory(DIST_DIR, path)
        if path.startswith("assets/"):
            return fail("静态资源不存在", 404)
        if path.startswith("api/"):
            return fail("接口不存在", 404)
        resp = send_from_directory(DIST_DIR, "index.html")
        resp.headers["Cache-Control"] = "no-cache"
        return resp

    @app.errorhandler(Exception)
    def handle_error(error):
        if isinstance(error, HTTPException):
            return fail(error.description, error.code)
        if "Access denied" in str(error) or "Can't connect" in str(error):
            return fail("数据库连接失败：请检查 backend/config.py 与 MySQL 服务", 500)
        try:
            audit.record_exception(error)
        except Exception:  # noqa: BLE001
            pass
        app.logger.exception(error)
        return fail("服务器内部错误，请查看后端日志", 500)

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host=HOST, port=PORT, debug=DEBUG)
