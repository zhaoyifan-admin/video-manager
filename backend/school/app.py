"""校务子系统 WSGI 入口。

挂载后 URL 分区：
  /school/            校务前端
  /school/api/*       校务业务接口（统一 code === 0 响应）
  /school/api/auth/*  当前用户/菜单（平台统一会话）
"""
import os
from datetime import timedelta

from flask import Flask, g, jsonify, request, send_from_directory
from flask_cors import CORS
from werkzeug.exceptions import HTTPException

import db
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
from .responses import fail
from .routes import register_blueprints

DIST_DIR = os.path.join(PROJECT_ROOT, "apps", "school", "dist")


def _validate_secret():
    if (not SECRET_KEY or len(SECRET_KEY) < 32
            or "change-me" in SECRET_KEY or "请更换" in SECRET_KEY):
        raise RuntimeError("SECRET_KEY 仍是占位符或过弱，请生成 64 位随机串后写入 backend/config.py")


def _audit_route(path, method):
    """把校务写请求映射为 (module_code, action_code)。"""
    parts = [p for p in path[len("/api/"):].split("/") if p] if path.startswith("/api/") else []
    if not parts:
        return "", ""
    resource = parts[0]
    if resource == "system":
        resource = parts[1] if len(parts) > 1 else "system"
    module = f"school:{resource}"
    action = {"POST": "create", "PUT": "update", "PATCH": "update", "DELETE": "delete"}.get(method, "action")
    tail = parts[-1] if len(parts) > 2 else ""
    if tail in ("withdraw", "read", "swap", "publish", "members", "versions"):
        action = tail
    return module, action


def create_app():
    _validate_secret()
    app = Flask(__name__, static_folder=None)
    if CORS_ORIGINS:
        CORS(app, origins=CORS_ORIGINS, supports_credentials=True)
    app.secret_key = SECRET_KEY
    app.config["MAX_CONTENT_LENGTH"] = MAX_UPLOAD_BYTES
    app.permanent_session_lifetime = timedelta(days=SESSION_LIFETIME_DAYS)
    app.config["SESSION_COOKIE_HTTPONLY"] = True
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
    app.teardown_appcontext(db.close_request_conn)

    register_blueprints(app)

    @app.before_request
    def _require_subscription():
        """业务接口校验学校订阅；身份接口放行以便前端获知登录态与权限。"""
        path = request.path or ""
        if not path.startswith("/api/") or path.startswith("/api/auth/"):
            return None
        user = current_user()
        if user and not has_subscription(user, "school"):
            return fail("当前客户未订阅校务平台", 403)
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

    @app.route("/", defaults={"path": ""})
    @app.route("/<path:path>")
    def serve_frontend(path):
        if path and os.path.isfile(os.path.join(DIST_DIR, path)):
            return send_from_directory(DIST_DIR, path)
        if path.startswith("assets/"):
            return fail("静态资源不存在", 404)
        if path.startswith("api/"):
            return fail("接口不存在", 404)
        return send_from_directory(DIST_DIR, "index.html")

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
