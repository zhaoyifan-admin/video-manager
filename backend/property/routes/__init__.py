"""物业子系统路由注册中心。"""
from . import assets, auth, billing, customers, dashboard, menus, system_admin

BLUEPRINTS = (auth.bp, dashboard.bp, assets.bp, customers.bp, billing.bp, menus.bp, system_admin.bp)


def register_blueprints(app):
    for blueprint in BLUEPRINTS:
        app.register_blueprint(blueprint)
