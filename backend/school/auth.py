"""智慧校园子系统会话与租户上下文装配。

与平台共用 user_id 签名 Cookie（与 property 子系统同一套机制），
登录后从平台 `sys_role.data_scope` 推导数据权限范围，
写入 `TenantContext` 供 CRUD 引擎自动追加过滤条件。
"""
from __future__ import annotations

from functools import wraps

from flask import g, jsonify, session

from core.customer_context import customer_id_of
from core.rbac import load_identity

from .core.tenant import (
    SCOPE_ALL,
    SCOPE_CAMPUS,
    SCOPE_CLASS,
    SCOPE_CUSTOM,
    SCOPE_ORG,
    SCOPE_ORG_CHILD,
    SCOPE_SELF,
    SCOPE_TEACH_CLASS,
    TenantContext,
    current_tenant,
    set_tenant,
)
from .db import query

SESSION_KEY = "user_id"
SESSION_TOKEN_KEY = "session_token"

#: 同账号互踢提示（与平台 video/auth.py 口径一致）
KICKED_MSG = "您的账号已在其他设备登录，您已被迫下线"

#: 平台 sys_role.data_scope → 校园数据权限范围
#: 平台侧存在 DEPT / DEPT_TREE 等同义枚举，这里一并归一。
_SCOPE_MAP = {
    "ALL": SCOPE_ALL,
    "CAMPUS": SCOPE_CAMPUS,
    "ORG_CHILD": SCOPE_ORG_CHILD,
    "DEPT_TREE": SCOPE_ORG_CHILD,
    "ORG": SCOPE_ORG,
    "DEPT": SCOPE_ORG,
    "CLASS": SCOPE_CLASS,
    "TEACH_CLASS": SCOPE_TEACH_CLASS,
    "SELF": SCOPE_SELF,
    "CUSTOM": SCOPE_CUSTOM,
}


def current_user():
    """读取当前登录用户；未登录或被新登录互踢返回 None。"""
    user_id = session.get(SESSION_KEY)
    if not user_id:
        return None
    user = query(
        "SELECT id, username, role, avatar, customer_id, session_token FROM users WHERE id = %s",
        (user_id,),
        one=True,
    )
    if not user:
        return None
    # 同账号互踢：库中令牌已被新登录刷新而本会话持旧令牌 → 下线（空令牌为旧版兼容）
    if (user.get("session_token") or "") and session.get(SESSION_TOKEN_KEY) != user["session_token"]:
        return None
    return user


def build_tenant_context(user) -> TenantContext:
    """由平台角色推导校园租户上下文。

    - customer_id 来自平台用户（租户隔离的唯一依据）
    - data_scope 来自角色，用于追加组织 / 班级过滤
    - scope_org_ids 取自 school 的 sys_data_scope 自定义集合
    """
    ctx = TenantContext()
    if not user:
        return ctx

    ctx.customer_id = int(customer_id_of(user) or 0)
    ctx.user_id = int(user.get("id") or 0)

    # 主系统派驻的子系统管理员：users.is_subsystem_admin = 1。
    # 该标记来自主系统登记，校园侧无权修改；命中后数据范围过滤器在服务端旁路，
    # 等价 ALL + 治理元数据写能力（设计说明书 2.5.2）。
    admin_row = query(
        "SELECT is_subsystem_admin FROM users WHERE id = %s",
        (ctx.user_id,),
        one=True,
    )
    ctx.is_subsystem_admin = bool(admin_row and int(admin_row.get("is_subsystem_admin") or 0) == 1)

    identity = load_identity(user)
    # load_identity 返回的是角色编码列表，data_scope 需回查 sys_role。
    role_codes = [str(code) for code in (identity.get("roles") or [])]
    role_rows: list = []
    if role_codes:
        placeholders = ", ".join(["%s"] * len(role_codes))
        role_rows = query(
            f"SELECT id, role_code, data_scope FROM sys_role "
            f"WHERE customer_id = %s AND role_code IN ({placeholders}) AND status = 1",
            [ctx.customer_id] + role_codes,
        ) or []
    scope_codes = [
        _SCOPE_MAP.get(str(row.get("data_scope") or "").upper(), SCOPE_ALL)
        for row in role_rows
    ]
    # 取所有角色中最宽的范围
    order = [SCOPE_ALL, SCOPE_CAMPUS, SCOPE_ORG_CHILD, SCOPE_ORG, SCOPE_CLASS,
             SCOPE_TEACH_CLASS, SCOPE_SELF, SCOPE_CUSTOM]
    ctx.data_scope = min(scope_codes, key=lambda s: order.index(s)) if scope_codes else SCOPE_ALL

    # 派驻管理员不走 sys_role.data_scope 枚举：直接置为 ALL，
    # 后续 TEACH_CLASS / CUSTOM / CAMPUS 的范围推导分支随之全部跳过。
    if ctx.is_subsystem_admin:
        ctx.data_scope = SCOPE_ALL

    # 校园扩展档案：主组织 / 主班级 / 校区
    ext = query(
        "SELECT org_id, class_id, campus_id, person_no, person_type FROM sys_user_ext "
        "WHERE customer_id = %s AND user_id = %s AND del_flag = 0",
        (ctx.customer_id, ctx.user_id),
        one=True,
    )
    person_no = ""
    person_type = ""
    if ext:
        ctx.org_id = int(ext.get("org_id") or 0)
        ctx.scope_class_ids = [int(ext.get("class_id"))] if ext.get("class_id") else []
        ctx.campus_id = int(ext.get("campus_id") or 0)
        person_no = str(ext.get("person_no") or "")
        person_type = str(ext.get("person_type") or "")
    ctx.person_type = person_type

    # 本人在业务主数据中的实体主键：SELF 范围过滤依赖它
    if person_no:
        if person_type == "STUDENT":
            row = query(
                "SELECT id FROM stu_student WHERE customer_id = %s AND student_no = %s "
                "AND del_flag = 0",
                (ctx.customer_id, person_no),
                one=True,
            )
            ctx.self_student_id = int(row.get("id")) if row else 0
        else:
            row = query(
                "SELECT id FROM hr_employee WHERE customer_id = %s AND employee_no = %s "
                "AND del_flag = 0",
                (ctx.customer_id, person_no),
                one=True,
            )
            ctx.self_employee_id = int(row.get("id")) if row else 0
    if person_type == "STUDENT" and ctx.self_student_id:
        # ecard_account 通过 holder_user_id 关联平台账号，不存在 student_id 列。
        row = query(
            "SELECT id FROM ecard_account WHERE customer_id = %s AND holder_user_id = %s "
            "AND del_flag = 0",
            (ctx.customer_id, ctx.user_id),
            one=True,
        )
        ctx.self_card_id = int(row.get("id")) if row else 0

    # TEACH_CLASS：教师可见范围 = 其授课班级
    if ctx.data_scope == SCOPE_TEACH_CLASS:
        rows = query(
            "SELECT DISTINCT class_id FROM edu_class_course "
            "WHERE customer_id = %s AND teacher_id = %s AND del_flag = 0",
            (ctx.customer_id, ctx.user_id),
        ) or []
        class_ids = [int(row["class_id"]) for row in rows if row.get("class_id")]
        if class_ids:
            ctx.scope_class_ids = class_ids

    # 自定义数据范围：从 sys_data_scope 读取该角色允许的组织集合
    if ctx.data_scope == SCOPE_CUSTOM:
        role_ids = [int(row["id"]) for row in role_rows if row.get("id")]
        if role_ids:
            placeholders = ", ".join(["%s"] * len(role_ids))
            rows = query(
                f"SELECT DISTINCT scope_value FROM sys_data_scope "
                f"WHERE customer_id = %s AND role_id IN ({placeholders}) "
                f"AND scope_type = %s AND del_flag = 0",
                [ctx.customer_id] + role_ids + [SCOPE_CUSTOM],
            )
            org_ids: list[int] = []
            for row in rows:
                for item in str(row.get("scope_value") or "").split(","):
                    if item.strip().isdigit():
                        org_ids.append(int(item.strip()))
            ctx.scope_org_ids = org_ids

    # 校区范围：取用户所属校区
    if ctx.data_scope == SCOPE_CAMPUS and not ctx.campus_id:
        row = query(
            "SELECT id FROM sys_campus WHERE customer_id = %s AND del_flag = 0 ORDER BY sort_no LIMIT 1",
            (ctx.customer_id,),
            one=True,
        )
        ctx.campus_id = int(row.get("id")) if row else 0

    return ctx


def require_login(handler):
    """未登录返回 401；登录后装配租户上下文。"""

    @wraps(handler)
    def wrapper(*args, **kwargs):
        user = current_user()
        if not user:
            # 会话残留 user_id 但令牌失配 → 被新登录踢下线，前端弹下线提示
            if session.get(SESSION_KEY):
                return jsonify({"code": 1, "msg": KICKED_MSG, "kicked": True, "data": None}), 401
            return jsonify({"code": 1, "msg": "未登录或登录已过期", "data": None}), 401
        g.user = user
        g.school_user = user
        set_tenant(build_tenant_context(user))
        return handler(*args, **kwargs)

    return wrapper
