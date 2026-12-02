"""物业管理子系统 WSGI 入口。

挂载后 URL 分区：
  /property/            物业前端
  /property/api/auth/*  当前登录用户与权限
  /property/api/dashboard/* 经营看板接口
"""
import os
from datetime import timedelta

from flask import Flask, jsonify, send_from_directory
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
import db

from core.customer_context import has_subscription
from .auth import current_user
from .responses import fail
from .routes import register_blueprints

DIST_DIR = os.path.join(PROJECT_ROOT, "apps", "property", "dist")

# SPA 业务路由前缀白名单：前端路由 /assets/*（项目/楼栋/单元/房屋）与 Vite
# 构建产物目录 assets/ 同名。未命中实体文件、且路径末段不含扩展名（即不是
# 静态文件名）时按前端路由回退 index.html；真实静态资源缺失仍返回 404 JSON。
# 新增同前缀业务路由无需改动此处；接口 /api/assets/* 走独立的 api/ 分支。
SPA_ROUTE_PREFIXES = ("assets/",)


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

    @app.route("/", defaults={"path": ""})
    @app.route("/<path:path>")
    def serve_frontend(path):
        if path and os.path.isfile(os.path.join(DIST_DIR, path)):
            return send_from_directory(DIST_DIR, path)
        is_spa_route = (
            any(path.startswith(prefix) for prefix in SPA_ROUTE_PREFIXES)
            and "." not in path.rsplit("/", 1)[-1]
        )
        if path.startswith("assets/") and not is_spa_route:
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
        app.logger.exception(error)
        return fail("服务器内部错误，请查看后端日志", 500)

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host=HOST, port=PORT, debug=DEBUG)
