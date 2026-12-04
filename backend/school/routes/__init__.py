"""校务子系统路由注册中心。"""
from . import (
    academic, analytics, auth, catalog, dashboard, mentorship, menus, notice,
    organization, profile, regulation, schedule, system_admin, workflow,
)

BLUEPRINTS = (
    auth.bp, menus.bp, dashboard.bp, profile.bp, organization.bp,
    notice.bp, regulation.bp, schedule.bp,
    catalog.bp, academic.bp, workflow.bp, mentorship.bp, analytics.bp,
    system_admin.bp,
)


def register_blueprints(app):
    for blueprint in BLUEPRINTS:
        app.register_blueprint(blueprint)
