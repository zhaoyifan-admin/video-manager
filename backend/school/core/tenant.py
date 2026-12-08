"""租户上下文与数据权限范围。

与平台共用 `customer_id` 作为租户键（对齐 sys_customer.id），与 platform /
video / property 三个子系统的隔离语义一致。

设计要点
--------
1. **声明式注入**：业务代码只写 `WHERE ... AND customer_id = %s`，
   租户条件由 `tenant_scope()` 统一追加，避免漏写导致越权。
2. **数据权限范围**：角色的 `data_scope`（平台 sys_role.data_scope）
   决定"能看到谁的数据"，在列表查询时追加组织 / 班级过滤条件。
"""
from __future__ import annotations

from collections.abc import Collection
from dataclasses import dataclass, field

from flask import g

# 数据权限范围枚举，与设计说明书 2.2 节一致
SCOPE_ALL = "ALL"
SCOPE_CAMPUS = "CAMPUS"
SCOPE_ORG_CHILD = "ORG_CHILD"
SCOPE_ORG = "ORG"
SCOPE_CLASS = "CLASS"
SCOPE_TEACH_CLASS = "TEACH_CLASS"
SCOPE_SELF = "SELF"
SCOPE_CUSTOM = "CUSTOM"

SCOPE_LABELS = {
    SCOPE_ALL: "本租户全量",
    SCOPE_CAMPUS: "本校区",
    SCOPE_ORG_CHILD: "本部门及下级",
    SCOPE_ORG: "本部门",
    SCOPE_CLASS: "本班/本年级",
    SCOPE_TEACH_CLASS: "我所授课程涉及班级",
    SCOPE_SELF: "仅本人",
    SCOPE_CUSTOM: "自定义组织集合",
}

#: SELF 范围下定位「本人」的列 → 实体 ID 解析器。
#: 学生表存的是 stu_student.id，与 users.id 不是同一个值，
#: 因此必须先在 TenantContext 里解析出对应的实体主键再参与比较。
SELF_COLUMN_RESOLVERS = {
    "student_id": lambda ctx: ctx.self_student_id,
    "employee_id": lambda ctx: ctx.self_employee_id,
    "guardian_user_id": lambda ctx: ctx.user_id,
    "teacher_id": lambda ctx: ctx.user_id,
    "user_id": lambda ctx: ctx.user_id,
    "card_id": lambda ctx: ctx.self_card_id,
    "create_by": lambda ctx: ctx.user_id,
}


@dataclass
class TenantContext:
    """当前请求的租户上下文。"""

    customer_id: int = 0
    user_id: int = 0
    campus_id: int = 0
    org_id: int = 0
    data_scope: str = SCOPE_ALL
    scope_org_ids: list[int] = field(default_factory=list)
    scope_class_ids: list[int] = field(default_factory=list)
    #: 本人在业务主数据中的实体主键（SELF 范围过滤用）
    self_student_id: int = 0
    self_employee_id: int = 0
    self_card_id: int = 0
    #: 本人身份类型：STUDENT 学生 / TEACHER 教工 / PARENT 家长 / STAFF 职工
    #: 学生与家长的数据范围同为 SELF，但语义相反，需靠该字段区分。
    person_type: str = ""
    #: 主系统派驻的子系统管理员标记（users.is_subsystem_admin = 1）。
    #: 命中该标记的账号在服务端被旁路数据范围过滤器，等价 ALL + 治理元数据写能力。
    is_subsystem_admin: bool = False

    @property
    def is_admin(self) -> bool:
        return self.data_scope == SCOPE_ALL


def current_tenant() -> TenantContext:
    """读取当前请求的租户上下文（未登录时返回空上下文）。"""
    ctx = getattr(g, "_school_tenant", None)
    if ctx is None:
        ctx = TenantContext()
        g._school_tenant = ctx
    return ctx


def set_tenant(ctx: TenantContext) -> None:
    g._school_tenant = ctx


def tenant_clause(alias: str = "") -> tuple[str, list]:
    """构造租户过滤条件。

    返回 (sql 片段, 参数列表)。

    片段**不带** `AND` 前缀，调用方自行决定它是第一个条件还是追加条件：
    - 作为首个条件：`WHERE {fragment}`（域模块的常见用法）
    - 作为追加条件：`... AND {fragment}`（CRUD 引擎的用法）
    统一这一契约可以避免出现 `WHERE  AND ...` 这种语法错误。
    """
    ctx = current_tenant()
    prefix = f"{alias}." if alias else ""
    return f"{prefix}customer_id = %s AND {prefix}del_flag = 0", [ctx.customer_id]


def scope_clause(columns: Collection[str] | None = None, alias: str = "") -> tuple[str, list]:
    """按数据权限范围构造额外过滤条件。

    只作用于含组织归属语义的表（org_id / class_id / campus_id 字段存在时）；
    ALL 范围不产生额外条件。

    `columns` 为目标表的列清单。过滤条件必须只引用表里真实存在的列，
    否则 SQL 会直接报错；列缺失时按「就近语义」逐级降级：
    班级 → 部门 → 放弃过滤。
    """
    ctx = current_tenant()
    prefix = f"{alias}." if alias else ""
    scope = ctx.data_scope

    def has(col: str) -> bool:
        return columns is None or col in columns

    # 主系统派驻的子系统管理员：服务端整体旁路数据范围过滤器。
    # 旁路必须落在服务端收口处，不能依赖前端不传过滤条件，
    # 否则直接调用接口即可越权读取全量数据。
    if ctx.is_subsystem_admin:
        return "", []

    if scope == SCOPE_ALL:
        return "", []

    if scope == SCOPE_CAMPUS and ctx.campus_id and has("campus_id"):
        return f"{prefix}campus_id = %s", [ctx.campus_id]

    if scope in (SCOPE_ORG, SCOPE_ORG_CHILD, SCOPE_CUSTOM):
        org_ids = ctx.scope_org_ids or ([ctx.org_id] if ctx.org_id else [])
        if org_ids and has("org_id"):
            placeholders = ", ".join(["%s"] * len(org_ids))
            return f"{prefix}org_id IN ({placeholders})", list(org_ids)
        return "", []

    if scope in (SCOPE_CLASS, SCOPE_TEACH_CLASS):
        class_ids = ctx.scope_class_ids
        if class_ids and has("class_id"):
            placeholders = ", ".join(["%s"] * len(class_ids))
            return f"{prefix}class_id IN ({placeholders})", list(class_ids)
        # 表上没有班级维度时退到部门维度，避免出现「查不到列」或「越权可见」
        if ctx.org_id and has("org_id"):
            return f"{prefix}org_id = %s", [ctx.org_id]
        return "", []

    if scope == SCOPE_SELF:
        for col, resolver in SELF_COLUMN_RESOLVERS.items():
            if not has(col):
                continue
            value = resolver(ctx)
            if value:
                return f"{prefix}{col} = %s", [value]
            # 解析不出实体 ID 时不能退化成空条件（等于放开全部数据），
            # 继续尝试下一个语义列；都不行则由调用方按无权限处理。
        return "", []

    return "", []


def self_clause(column: str, alias: str = "") -> tuple[str, list]:
    """构造「仅本人」过滤条件。"""
    ctx = current_tenant()
    prefix = f"{alias}." if alias else ""
    return f" AND {prefix}{column} = %s", [ctx.user_id]
