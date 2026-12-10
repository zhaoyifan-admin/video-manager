"""D19 平台治理域：学校档案、组织树、字典、数据权限、编码规则。"""
from __future__ import annotations

from flask import Blueprint, request

from ..auth import require_login
from ..core.governance import guard_write
from ..core.security import require_perm
from ..core.responses import fail, ok
from ..core.tenant import current_tenant, scope_clause, tenant_clause
from ..db import execute, query

bp = Blueprint("domain_platform", __name__)


@bp.get("/sys/overview")
@require_login
@require_perm("school:sys:profile:list")
def overview():
    """治理总览：校区数、组织数、用户数、角色数。"""
    ctx = current_tenant()
    where, params = tenant_clause()
    stats = {
        "campus": query(f"SELECT COUNT(*) c FROM sys_campus WHERE {where}", params, one=True)["c"],
        "org": query(f"SELECT COUNT(*) c FROM sys_org WHERE {where}", params, one=True)["c"],
        "role": query(
            "SELECT COUNT(*) c FROM sys_role WHERE customer_id = %s AND sub_code = 'school'",
            (ctx.customer_id,), one=True)["c"],
        "user": query(
            "SELECT COUNT(*) c FROM users WHERE customer_id = %s AND sub_code = 'school'",
            (ctx.customer_id,), one=True)["c"],
    }
    profile = query(
        f"SELECT * FROM sys_tenant_profile WHERE {where}", params, one=True)
    return ok({"stats": stats, "profile": profile})


@bp.get("/sys/orgs/tree")
@require_login  # 豁免读权限：组织树公共底座，各业务页组织筛选依赖
def org_tree():
    """组织树：返回扁平节点 + 父子关系，前端自行构树。"""
    where, params = tenant_clause()
    rows = query(
        f"SELECT id, parent_id, org_code, org_name, org_type, leader_user_id, sort_no, status "
        f"FROM sys_org WHERE {where} ORDER BY sort_no, id", params)
    return ok(rows)


@bp.get("/sys/orgs/children")
@require_login  # 豁免读权限：组织树懒加载公共底座
def org_children():
    """下级组织：用于组织树懒加载。"""
    parent_id = int(request.args.get("parentId") or 0)
    where, params = tenant_clause()
    rows = query(
        f"SELECT id, parent_id, org_code, org_name, org_type, leader_user_id, sort_no, status "
        f"FROM sys_org WHERE {where} AND parent_id = %s ORDER BY sort_no, id",
        params + [parent_id])
    return ok(rows)


@bp.get("/sys/dict/options")
@require_login  # 豁免读权限：字典元数据，页面渲染依赖
def dict_options():
    """字典选项：按字典编码取平台字典项（sys_dict_type / sys_dict_item）。"""
    dict_code = request.args.get("dictCode") or ""
    ctx = current_tenant()
    if not dict_code:
        return ok([])
    type_row = query(
        "SELECT id FROM sys_dict_type WHERE dict_code = %s AND enabled_flag = 1",
        (dict_code,), one=True)
    if not type_row:
        return ok([])
    rows = query(
        "SELECT item_value, item_label FROM sys_dict_item "
        "WHERE dict_type_id = %s AND enabled_flag = 1 ORDER BY sort_no",
        (type_row["id"],))
    return ok(rows)


@bp.post("/sys/profile/update")
@require_login
@guard_write("sys_tenant_profile", "sys", ("profile",), "PUT")
def update_profile():
    """更新学校档案。"""
    payload = request.get_json(silent=True) or {}
    allowed = {
        "school_name", "school_type", "stage", "education_years", "term_pattern",
        "week_start", "principal_user_id", "slogan", "logo_url", "status",
    }
    data = {k: v for k, v in payload.items() if k in allowed}
    if not data:
        return fail("没有需要更新的字段")
    ctx = current_tenant()
    where, params = tenant_clause()
    exists = query(
        f"SELECT id FROM sys_tenant_profile WHERE {where}", params, one=True)
    if not exists:
        return fail("学校档案不存在，请先初始化")
    sets = ", ".join(f"`{k}` = %s" for k in data)
    execute(
        f"UPDATE sys_tenant_profile SET {sets}, update_by = %s WHERE id = %s",
        list(data.values()) + [ctx.user_id, exists["id"]])
    return ok({"id": exists["id"]})


@bp.get("/sys/next-code")
@require_login  # 豁免读权限：表单编码生成依赖（含流水号自增副作用，写收敛期评估）
def next_code():
    """按编码规则生成下一个业务编号。

    规则取自 sys_code_rule，流水号按日/月/年重置。
    """
    rule_code = request.args.get("ruleCode") or ""
    ctx = current_tenant()
    where, params = tenant_clause()
    rule = query(
        f"SELECT * FROM sys_code_rule WHERE {where} AND rule_code = %s",
        params + [rule_code], one=True)
    if not rule:
        return fail("编码规则不存在")

    prefix = rule.get("prefix") or ""
    date_format = rule.get("date_format") or ""
    length = int(rule.get("seq_length") or 4)
    reset = rule.get("seq_reset") or "DAY"

    from datetime import datetime
    now = datetime.now()
    date_part = ""
    if date_format:
        date_part = {
            "yyyyMMdd": now.strftime("%Y%m%d"),
            "yyyyMM": now.strftime("%Y%m"),
            "yyyy": now.strftime("%Y"),
        }.get(date_format, now.strftime("%Y%m%d"))

    # 流水号重置：按周期判断是否归零
    current_value = int(rule.get("current_value") or 0)
    reset_needed = False
    if reset == "DAY" and not str(rule.get("remark") or "").endswith(now.strftime("%Y%m%d")):
        reset_needed = True
    elif reset == "MONTH" and not str(rule.get("remark") or "").endswith(now.strftime("%Y%m")):
        reset_needed = True
    elif reset == "YEAR" and not str(rule.get("remark") or "").endswith(now.strftime("%Y")):
        reset_needed = True
    if reset_needed:
        current_value = 0

    current_value += 1
    marker = {"DAY": now.strftime("%Y%m%d"),
              "MONTH": now.strftime("%Y%m"),
              "YEAR": now.strftime("%Y"),
              "NEVER": ""}.get(reset, "")
    execute(
        "UPDATE sys_code_rule SET current_value = %s, remark = %s, update_by = %s WHERE id = %s",
        (current_value, marker, ctx.user_id, rule["id"]))

    serial = str(current_value).zfill(length)
    return ok({"code": f"{prefix}{date_part}{serial}"})
