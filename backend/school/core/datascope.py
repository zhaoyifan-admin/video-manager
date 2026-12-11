"""实体锚点数据范围过滤（期 3a，hr / finance 两域先行）。

背景
----
catalog 通用 CRUD 已接 `core.tenant.scope_clause`（按 org_id / class_id /
campus_id 锚点列过滤）。但 hr / finance 两域业务表普遍没有这些锚点，
只有 employee_id / student_id **实体锚点**——实体主数据 hr_employee /
stu_student 才挂 org_id_ref / class_id。scope_clause 对无锚列表逐级降级后
静默放行，构成纵深缺口：ORG_CHILD 范围的持码角色能看到全客户薪酬/账单。

本模块按「实体归属」补口径（school 侧自建，参照 school_notice_audience
先例，不接平台 scope_clause；参数化子查询，禁止插值请求输入）：

- 子系统管理员旁路 / SCOPE_ALL：不过滤；
- ORG / ORG_CHILD / CUSTOM：实体 IN (SELECT id FROM <实体表>
  WHERE customer_id AND org_id_ref IN (scope_org_ids or [org_id]))；
- CLASS / TEACH_CLASS：student 锚点按 stu_student.class_id IN scope_class_ids；
  employee 锚点（教职工数据不挂班级）降级 ORG 分支；
- SELF：employee_id = self_employee_id / student_id = self_student_id；
  实体 id 解析不出 → ``1 = 0``（绝不退化成放开全量）。

catalog 侧接入见 `core.crud._build_where`（仅 hr / finance 两域；SELF 分支
由 scope_clause 的 SELF_COLUMN_RESOLVERS 覆盖，此处跳过避免重复过滤）。
"""
from __future__ import annotations

from typing import Collection

from .tenant import (
    SCOPE_ALL,
    SCOPE_CAMPUS,
    SCOPE_CLASS,
    SCOPE_CUSTOM,
    SCOPE_ORG,
    SCOPE_ORG_CHILD,
    SCOPE_SELF,
    SCOPE_TEACH_CLASS,
    current_tenant,
)

#: ORG / ORG_CHILD / CUSTOM 走同一组织集合分支（与 scope_clause 口径一致）
_ORG_SCOPES = (SCOPE_ORG, SCOPE_ORG_CHILD, SCOPE_CUSTOM)
#: 班级范围（employee 锚点表降级到组织分支）
_CLASS_SCOPES = (SCOPE_CLASS, SCOPE_TEACH_CLASS)

#: 实体锚点 → 实体主数据表与其组织列
_ANCHOR_ENTITY = {
    "employee_id": "hr_employee",
    "student_id": "stu_student",
}

#: 期 3a 接入范围：仅两域灰度，其余域待 hr/finance 稳定后另行排期
ENTITY_SCOPE_DOMAINS = ("hr", "finance")


def _in_clause(column: str, values: list) -> tuple[str, list]:
    placeholders = ", ".join(["%s"] * len(values))
    return f"{column} IN ({placeholders})", list(values)


def _active_org_ids() -> list[int]:
    ctx = current_tenant()
    raw = ctx.scope_org_ids or ([ctx.org_id] if ctx.org_id else [])
    return [int(v) for v in raw if v]


def org_scope_filter(org_col: str, class_col: str = "", alias: str = "") -> tuple[str, list]:
    """组织/班级范围过滤的通用形态：直接作用于本表的组织列与班级列。

    - ALL / 子系统管理员旁路：不过滤；
    - CLASS / TEACH_CLASS：优先班级列；无班级列时降级组织列；
    - ORG / ORG_CHILD / CUSTOM：组织列 IN scope_org_ids；
    - SELF：返回空（组织主数据无 SELF 行级语义；业务行级 SELF 走
      scope_clause 的 SELF_COLUMN_RESOLVERS 或 entity_scope_clause）。
    """
    ctx = current_tenant()
    if ctx.is_subsystem_admin or ctx.data_scope == SCOPE_ALL or ctx.data_scope == SCOPE_SELF:
        return "", []
    prefix = f"{alias}." if alias else ""
    org_ids = _active_org_ids()
    if ctx.data_scope in _CLASS_SCOPES:
        class_ids = [int(v) for v in (ctx.scope_class_ids or []) if v]
        if class_col and class_ids:
            return _in_clause(f"{prefix}{class_col}", class_ids)
        if org_col and org_ids:  # 班级列缺失时降级组织维度
            return _in_clause(f"{prefix}{org_col}", org_ids)
        return "", []
    if ctx.data_scope in _ORG_SCOPES and org_col and org_ids:
        return _in_clause(f"{prefix}{org_col}", org_ids)
    return "", []


def entity_scope_clause(anchor: str, alias: str = "") -> tuple[str, list]:
    """实体锚点行级过滤：employee_id / student_id（域定制路由用）。

    以实体主数据的 org_id_ref / class_id 为行级归属，
    组织/班级过滤通过参数化子查询落在实体表上。
    """
    ctx = current_tenant()
    if ctx.is_subsystem_admin or ctx.data_scope == SCOPE_ALL:
        return "", []
    prefix = f"{alias}." if alias else ""
    column = f"{prefix}{anchor}"

    # SELF：实体 id 精确匹配；解析不出 → 1 = 0，绝不放开全量
    if ctx.data_scope == SCOPE_SELF:
        self_id = ctx.self_employee_id if anchor == "employee_id" else ctx.self_student_id
        if int(self_id or 0) > 0:
            return f"{column} = %s", [int(self_id)]
        return "1 = 0", []

    entity_table = _ANCHOR_ENTITY[anchor]
    if ctx.data_scope in _CLASS_SCOPES and anchor == "student_id":
        class_ids = [int(v) for v in (ctx.scope_class_ids or []) if v]
        if class_ids:
            inner, inner_params = _in_clause("class_id", class_ids)
            return (f"{column} IN (SELECT id FROM stu_student WHERE customer_id = %s "
                    f"AND del_flag = 0 AND {inner})",
                    [ctx.customer_id] + inner_params)
        # 未装配班级集合 → 降级组织分支，避免空集合误放全量
    if ctx.data_scope in _ORG_SCOPES or (ctx.data_scope in _CLASS_SCOPES and anchor == "employee_id"):
        org_ids = _active_org_ids()
        if org_ids:
            inner, inner_params = _in_clause("org_id_ref", org_ids)
            return (f"{column} IN (SELECT id FROM {entity_table} WHERE customer_id = %s "
                    f"AND del_flag = 0 AND {inner})",
                    [ctx.customer_id] + inner_params)
        # 无可用组织集合：保守拒绝，防止越权可见
        return "1 = 0", []
    return "", []


def catalog_entity_clauses(domain: str, columns: Collection[str], alias: str = "") -> list:
    """catalog 接入口：返回该表适用的实体锚点过滤片段列表（0 ~ 1 条）。

    仅对 `ENTITY_SCOPE_DOMAINS` 两域生效（期 3a 灰度范围）：

    - ALL / 子系统管理员旁路 → 不过滤；CAMPUS 无 campus_id 锚 → 不过滤；
    - 表带 employee_id / student_id 锚 → 实体锚点过滤（SELF 分支内建：
      = 本人实体 id，解析不出 → 1 = 0，堵住 scope_clause 的 SELF 分支
      「resolver 全落空 → 放行」的缺口；与 scope_clause 已加的 SELF 条件
      叠加为 AND，语义一致）；
    - 表带 org_id_ref 直锚（hr_employee / fin_budget 等）→ 组织过滤
      （SELF 对组织主数据无行级语义，org_scope_filter 返回空）；
    - 两者都没有（fin_fee_item / fin_voucher 等治理性基础数据）→ 不过滤，
      维持「持页面权限即可见」的登记语义。
    """
    if domain not in ENTITY_SCOPE_DOMAINS:
        return []
    ctx = current_tenant()
    if ctx.is_subsystem_admin or ctx.data_scope in (SCOPE_ALL, SCOPE_CAMPUS):
        return []
    if "employee_id" in columns or "student_id" in columns:
        anchor = "employee_id" if "employee_id" in columns else "student_id"
        sql, params = entity_scope_clause(anchor, alias)
        return [(sql, params)] if sql else []
    if "org_id_ref" in columns:
        sql, params = org_scope_filter("org_id_ref", alias=alias)
        return [(sql, params)] if sql else []
    return []
