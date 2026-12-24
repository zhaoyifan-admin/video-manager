"""物业管理子系统 WSGI 入口。

挂载后 URL 分区（后端纯 API：前端产物由外部静态服务器 / vite 托管）：
  /property/api/auth/*  当前登录用户与权限
  /property/api/dashboard/* 经营看板接口
"""
from datetime import timedelta

from flask import Flask, jsonify
from flask_cors import CORS
from werkzeug.exceptions import HTTPException

from config import (
    CORS_ORIGINS,
    DEBUG,
    HOST,
    MAX_UPLOAD_BYTES,
    PORT,
    SECRET_KEY,
    SESSION_LIFETIME_DAYS,
)
import db

from core.customer_context import has_subscription
from core.tab_session import install_tab_session
from .auth import current_user
from .responses import fail
from .routes import register_blueprints


def _validate_secret():
    if (not SECRET_KEY or len(SECRET_KEY) < 32
            or "change-me" in SECRET_KEY or "请更换" in SECRET_KEY):
        raise RuntimeError(
            "SECRET_KEY 仍是占位符或过弱，请生成 64 位随机串后写入 backend/config.py"
        )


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
    install_tab_session(app)  # 按标签页隔离会话 cookie
    app.teardown_appcontext(db.close_request_conn)

    register_blueprints(app)

    @app.before_request
    def _require_subscription():
        """业务接口校验客户订阅；身份接口放行以便前端获知登录态与权限后跳转。

        平台运营方（customer_id=1）恒放行，未登录交由各路由的 require_login 返回 401。
        """
        from flask import request
        path = request.path or ""
        if not path.startswith("/api/") or path.startswith("/api/auth/"):
            return None
        user = current_user()
        if user and not has_subscription(user, "property"):
            return fail("当前客户未订阅物业管理系统", 403)
        return None

    # 纯 API 后端：不再托管前端产物。未注册路由统一由 HTTPException 处理器返回 JSON 404。

    @app.errorhandler(Exception)
    def handle_error(error):
        if isinstance(error, HTTPException):
            return fail(error.description, error.code)
        if "Access denied" in str(error) or "Can't connect" in str(error):
            return fail("数据库连接失败：请检查 backend/config.py 与 MySQL 服务", 500)
        app.logger.exception(error)
        return fail("服务器内部错误，请查看后端日志", 500)

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host=HOST, port=PORT, debug=DEBUG)
