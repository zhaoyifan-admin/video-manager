"""中型管理系统唯一外层入口（WSGI）。

目录约定：backend/ 为主系统后端，各子系统后端作为其子目录（如 backend/video/）；
apps/ 为 pnpm monorepo 前端应用，各子系统前端作为其子应用（如 apps/video/）。

URL 分区：
  /                 平台前端（登录 / 管理控制台）
  /api/auth/*       平台登录态（与子系统共享 users 表与会话）
  /api/system/*     平台基座接口（菜单 / 权限）
  /video/           视频子系统前端
  /video/api/*      视频子系统接口

实现：主 Flask 应用负责平台；子系统作为独立 Flask 应用通过
DispatcherMiddleware 挂载到各自路径前缀。新增子系统时在 backend/ 与
apps/ 下各建一个同名应用，并在此处按同样方式挂载即可。
"""
import importlib
import importlib.util
import os
import re
import sys
from datetime import timedelta

from flask import Flask, jsonify, send_from_directory
from flask_cors import CORS
from werkzeug.exceptions import HTTPException
from werkzeug.middleware.dispatcher import DispatcherMiddleware

BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(BACKEND_DIR)
VIDEO_BACKEND_DIR = os.path.join(BACKEND_DIR, "video")
PLATFORM_DIST = os.path.join(PROJECT_ROOT, "apps", "platform", "dist")

# 平台内核在 backend/core；子系统内部仍使用 import db / import config 的写法。
sys.path.insert(0, BACKEND_DIR)
sys.path.insert(1, VIDEO_BACKEND_DIR)

import config  # noqa: E402
import db  # noqa: E402
from core import audit  # noqa: E402
from core import i18n_store  # noqa: E402
from core.modules.system import bp as system_bp  # noqa: E402
from core.modules.system.captcha import bp as captcha_bp  # noqa: E402
from core.modules.log import bp as log_bp  # noqa: E402
from core.modules.video import bp as video_admin_bp  # noqa: E402
from routes import auth_bp  # noqa: E402


def _audit_route(request):
    """把写请求映射为 (module_code, action_code)，仅审计平台 API。"""
    path = request.path
    method = request.method
    if not path.startswith("/api/"):
        return "", ""
    # /api/auth/login → auth:login；/api/system/users → system:user
    parts = [p for p in path[len("/api/"):].split("/") if p]
    if not parts:
        return "", ""
    module = parts[0]
    resource = parts[1] if len(parts) > 1 else ""
    # 只审计平台自身接口；日志查询是 GET，不会进入这里。
    if module not in ("auth", "system") and not path.startswith("/api/logs/"):
        return "", ""
    code = f"{module}:{resource or 'api'}"
    # 中控写操作归属独立审计模块，便于按「系统:功能」检索配置行为。
    if path.startswith("/api/system/customers/"):
        if path.rstrip("/").endswith("/permissions"):
            code = "system:customer:auth"
        elif "/subsystems" in path:
            code = "system:subscription"
    if method == "POST":
        action = "create" if resource and not path.rstrip("/").endswith(("publish", "withdraw", "read", "refresh")) else "action"
        tail = parts[-1] if len(parts) > 2 else ""
        action = tail if tail in ("publish", "withdraw", "read", "refresh", "import") else action
    elif method in ("PUT", "PATCH"):
        action = "update"
    elif method == "DELETE":
        action = "delete"
    else:
        action = method.lower()
    return code, action


def _validate_secret():
    if (not config.SECRET_KEY or len(config.SECRET_KEY) < 32
            or "change-me" in config.SECRET_KEY or "请更换" in config.SECRET_KEY):
        raise RuntimeError(
            "SECRET_KEY 仍是占位符或过弱，请执行 "
            "python3 -c \"import secrets; print(secrets.token_hex(32))\" 生成后写入 "
            "backend/config.py"
        )


def create_platform_app():
    _validate_secret()
    app = Flask(__name__, static_folder=None)
    if config.CORS_ORIGINS:
        CORS(app, origins=config.CORS_ORIGINS, supports_credentials=True)
    app.secret_key = config.SECRET_KEY
    app.config["MAX_CONTENT_LENGTH"] = config.MAX_UPLOAD_BYTES
    app.permanent_session_lifetime = timedelta(days=config.SESSION_LIFETIME_DAYS)
    app.config["SESSION_COOKIE_HTTPONLY"] = True
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
    app.teardown_appcontext(db.close_request_conn)

    # 国际化词条按语言独立分表：启动时迁移旧混合表，并为已登记语言补齐表。
    try:
        i18n_store.ensure_schema()
    except Exception as exc:  # noqa: BLE001 - 表结构自检失败不阻断服务启动
        app.logger.warning("国际化词条表自检失败：%s", exc)

    # 平台登录与基座接口；视频子系统不在此注册，避免路由前缀重复。
    app.register_blueprint(auth_bp, url_prefix="/api/auth")
    app.register_blueprint(captcha_bp)
    app.register_blueprint(system_bp)
    app.register_blueprint(log_bp)
    app.register_blueprint(video_admin_bp)

    # P3 审计埋点：写操作记操作日志，未捕获异常记异常日志；两者失败都不影响主流程。
    @app.before_request
    def _audit_start():
        from flask import g
        import time
        g._audit_start = time.monotonic()

    @app.after_request
    def _audit_operate(response):
        from flask import request
        if request.path.startswith("/api/") and request.method in ("POST", "PUT", "PATCH", "DELETE"):
            module, action = _audit_route(request)
            if module:
                try:
                    success = response.status_code < 400
                    audit.record_operate(module, action, success)
                except Exception:  # noqa: BLE001 - 审计绝不影响响应
                    pass
        return response

    @app.route("/", defaults={"path": ""})
    @app.route("/<path:path>")
    def platform_spa(path):
        if path and os.path.isfile(os.path.join(PLATFORM_DIST, path)):
            return send_from_directory(PLATFORM_DIST, path)
        if path.startswith("assets/"):
            return jsonify({"code": 1, "msg": "静态资源不存在"}), 404
        if path.startswith("api/"):
            return jsonify({"code": 1, "msg": "接口不存在"}), 404
        # index.html 强制协商缓存：热替换 dist 后用户刷新即拿到新入口，hash 资源不受影响。
        resp = send_from_directory(PLATFORM_DIST, "index.html")
        resp.headers["Cache-Control"] = "no-cache"
        return resp

    @app.errorhandler(Exception)
    def handle_error(e):
        if isinstance(e, HTTPException):
            return jsonify({"code": 1, "msg": e.description}), e.code
        if "Access denied" in str(e) or "Can't connect" in str(e):
            return jsonify({
                "code": 1,
                "msg": "数据库连接失败：请检查 backend/config.py 中的密码，并确认 MySQL 服务已启动",
            }), 500
        app.logger.exception(e)
        # P3 异常审计：只记类型与摘要，完整堆栈仍留在服务端日志；未登录用户记 0。
        try:
            audit.record_exception(e)
        except Exception:  # noqa: BLE001 - 审计绝不影响错误响应
            pass
        return jsonify({"code": 1, "msg": "服务器内部错误，请查看后端日志"}), 500

    return app


def load_subsystem_app(code):
    """按约定加载 backend/<code>/app.py，避免与根入口 app.py 同名冲突。

    video 保留历史加载方式；其余子系统按独立包加载，子模块使用相对导入，
    避免 routes / responses / auth 等通用名与视频子系统在 sys.modules 中冲突。
    """
    if code == "video":
        path = os.path.join(VIDEO_BACKEND_DIR, "app.py")
        spec = importlib.util.spec_from_file_location("video_subsystem_app", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module.create_app()

    package_name = f"{code}_subsystem"
    subsystem_dir = os.path.join(BACKEND_DIR, code)
    if package_name not in sys.modules:
        spec = importlib.util.spec_from_file_location(
            package_name,
            os.path.join(subsystem_dir, "__init__.py"),
            submodule_search_locations=[subsystem_dir],
        )
        module = importlib.util.module_from_spec(spec)
        sys.modules[package_name] = module
        spec.loader.exec_module(module)
    return importlib.import_module(f"{package_name}.app").create_app()


def load_video_app():
    """保留旧入口名，实际走通用的子系统加载约定。"""
    return load_subsystem_app("video")


def load_static_subsystem_app(code):
    """纯前端子系统：托管 apps/<code>/dist，与平台共享签名会话。"""
    dist_dir = os.path.join(PROJECT_ROOT, "apps", code, "dist")
    sub_app = Flask(f"static_subsystem_{code}", static_folder=None)
    sub_app.secret_key = config.SECRET_KEY
    sub_app.permanent_session_lifetime = timedelta(days=config.SESSION_LIFETIME_DAYS)
    sub_app.config["SESSION_COOKIE_HTTPONLY"] = True
    sub_app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
    sub_app.teardown_appcontext(db.close_request_conn)

    @sub_app.route("/", defaults={"path": ""})
    @sub_app.route("/<path:path>")
    def spa(path):
        if path and os.path.isfile(os.path.join(dist_dir, path)):
            return send_from_directory(dist_dir, path)
        if path.startswith("assets/"):
            return jsonify({"code": 1, "msg": "静态资源不存在"}), 404
        if path.startswith("api/"):
            return jsonify({"code": 1, "msg": "接口不存在"}), 404
        resp = send_from_directory(dist_dir, "index.html")
        resp.headers["Cache-Control"] = "no-cache"
        return resp

    return sub_app


def subsystem_mounts():
    """按 sys_subsystem 登记自动挂载内部子系统；外链与平台 /main 不在此处理。"""
    mounts = {}
    if os.path.isfile(os.path.join(VIDEO_BACKEND_DIR, "app.py")):
        mounts["/video"] = load_video_app()
    try:
        rows = db.query("SELECT sub_code, sub_path FROM sys_subsystem WHERE sub_path <> ''") or []
    except Exception:  # noqa: BLE001 - 表未建立时仍保留视频子系统，不阻断主系统启动
        return mounts
    for row in rows:
        code = str(row.get("sub_code") or "").strip()
        sub_path = str(row.get("sub_path") or "").strip()
        # 主系统不是子系统；防御性跳过误登记记录。
        if code == "main" or not re.fullmatch(r"[A-Za-z0-9_-]+", code):
            continue
        if not sub_path.startswith("/") or sub_path.startswith("//"):
            continue
        prefix = f"/{sub_path.split('/')[1]}"
        if prefix in mounts or prefix in ("/api", "/main"):
            continue
        try:
            if os.path.isfile(os.path.join(BACKEND_DIR, code, "app.py")):
                mounts[prefix] = load_subsystem_app(code)
            elif os.path.isfile(os.path.join(PROJECT_ROOT, "apps", code, "dist", "index.html")):
                mounts[prefix] = load_static_subsystem_app(code)
        except Exception as exc:  # noqa: BLE001 - 单个子系统故障不影响其余系统
            app.logger.warning("子系统 %s 挂载失败：%s", code, exc)
    return mounts


app = create_platform_app()
application = DispatcherMiddleware(app, subsystem_mounts())

if __name__ == "__main__":
    from werkzeug.serving import run_simple
    run_simple(
        config.HOST, config.PORT, application,
        use_debugger=config.DEBUG, use_reloader=False,
    )
