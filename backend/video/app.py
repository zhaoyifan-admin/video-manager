"""视频管理系统后端服务 —— 应用入口
技术栈：Flask + PyMySQL + MySQL

结构：
  config.py     连接与路径配置
  db.py         数据库访问层
  responses.py  统一响应 {code, msg, data}
  storage.py    文件路径工具
  thumbnails.py ffmpeg 缩略图
  routes/       各领域路由蓝图（tags / types / videos / media / paths）

启动方式：python app.py（默认 http://127.0.0.1:8000）
"""
from datetime import timedelta

from flask import Flask, jsonify
from flask_cors import CORS
from werkzeug.exceptions import HTTPException

from core.tab_session import install_tab_session

from config import (
    CORS_ORIGINS, DEBUG, HOST, MAX_UPLOAD_BYTES, PORT,
    SECRET_KEY, SESSION_LIFETIME_DAYS,
)
import db
from routes import register_blueprints


def create_app():
    app = Flask(__name__)
    # 前后端同源部署时不需要 CORS；仅在配置了可信来源时才开放跨域
    if CORS_ORIGINS:
        CORS(app, origins=CORS_ORIGINS, supports_credentials=True)
    app.config["MAX_CONTENT_LENGTH"] = MAX_UPLOAD_BYTES
    if not SECRET_KEY or len(SECRET_KEY) < 32 or "change-me" in SECRET_KEY or "请更换" in SECRET_KEY:
        raise RuntimeError(
            "SECRET_KEY 仍是占位符或过弱，请执行 "
            "python3 -c \"import secrets; print(secrets.token_hex(32))\" 生成后写入 backend/config.py"
        )
    app.secret_key = SECRET_KEY
    # 请求结束时把复用的数据库连接归还池中（见 db.py），避免连接泄漏
    app.teardown_appcontext(db.close_request_conn)
    app.permanent_session_lifetime = timedelta(days=SESSION_LIFETIME_DAYS)
    app.config["SESSION_COOKIE_HTTPONLY"] = True
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"  # 缓解跨站携带会话 cookie
    install_tab_session(app)  # 按标签页隔离会话 cookie
    # 若部署在 HTTPS 下，可再加：app.config["SESSION_COOKIE_SECURE"] = True

    # 注册所有业务路由（/api 下）
    register_blueprints(app)

    # 纯 API 后端：不再托管前端产物。未注册路由（含根路径与 /api/*）
    # 统一由下方 HTTPException 处理器返回 JSON 404。

    # ---------- 全局错误处理 ----------
    @app.errorhandler(Exception)
    def handle_error(e):
        if isinstance(e, HTTPException):
            return jsonify({"code": 1, "msg": e.description}), e.code
        if "Access denied" in str(e) or "Can't connect" in str(e):
            return jsonify({"code": 1, "msg": "数据库连接失败：请检查 backend/config.py 中的密码，并确认 MySQL 服务已启动"}), 500
        # 异常原文只写日志，不回显给客户端（避免泄露 SQL、本机路径等）
        app.logger.exception(e)
        return jsonify({"code": 1, "msg": "服务器内部错误，请查看后端日志"}), 500

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host=HOST, port=PORT, debug=DEBUG)
