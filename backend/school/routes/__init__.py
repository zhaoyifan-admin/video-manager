"""校务子系统路由注册中心。"""
from . import auth, dashboard, menus, notice, organization, profile, regulation, schedule

BLUEPRINTS = (
    auth.bp, menus.bp, dashboard.bp, profile.bp, organization.bp,
    notice.bp, regulation.bp, schedule.bp,
)


def register_blueprints(app):
    for blueprint in BLUEPRINTS:
        app.register_blueprint(blueprint)
