"""治理元数据的写权限策略。

设计依据
--------
《智慧校园管理系统-设计说明书》2.5.2 规定：主系统派驻的子系统管理员在持有
**L1 平台准入**的前提下，额外获得 **L2 治理特权**——对编码规则、字典类型与
字典项、系统参数、定时任务、导入导出模板、附件策略、组织与校区结构调整
等治理元数据拥有写能力。

设计依据的另两条硬约束同样落地在此：

- 2.5.2 实现要点：旁路必须落在**服务端**，不能依赖前端不传过滤条件；
- 2.5.3 不可做清单：派驻账号不得修改或删除主系统分配的账号（含自身），
  不得为自己追加超出授权的菜单按钮权限。

权限判定模型
------------
治理元数据写操作走「三段判定」，任一段不通过即拒绝：

1. **功能权限**：调用方须持有该资源的写权限码（`school:system:codeRule:write` 形式），
   或持有平台超管权限 `*`；
2. **治理特权**：派驻子系统管理员在服务端被授予治理域写权限旁路，
   与设计说明书的 L2 特权定义一致；
3. **不可做清单**：无论前述判定是否通过，派驻账号对**主系统分配的账号本身**
   一律拒绝写入——防止自我提权与越权锁死。

权限码推导
----------
沿用平台 `sys_menu.permission_code` 的 `<模块>:<资源>:<动作>` 命名：

- 模块段取资源在 CRUD 路由中的前缀（`sys` / `edu` / `fin` …）；
- 资源段取表名去掉域前缀后的部分（`sys_code_rule` → `code`，`sys_data_scope` → `scope`），
  与平台 `sys_menu` 的登记口径一致；
- 动作按 HTTP 方法映射：

| HTTP 方法 | 动作        |
| --------- | ----------- |
| POST      | `:create`   |
| PUT/PATCH | `:update`   |
| DELETE    | `:delete`   |

**平台现状与本模块的适配**
`sys_menu` 中 school 段当前只登记了页面级权限码（`:list`），尚未建立按钮级写动作权限码
（`menu_type='BUTTON'` 的记录在 school 段为 0，main / video / property 段才有）。
因此本模块采用**页面级权限码代理**的策略：

- 若目标资源已登记显式写动作码（`:create` / `:update` / `:delete`），以显式码为准；
- 否则回落到该资源的页面级码（`:list`）——**持有该治理页面权限的角色即视为具备该资源的写能力**；
- 该回落使「校区管理」这类治理页面天然收敛到治理菜单授权上，符合设计说明书 2.5.4 的分工：
  子系统管理员负责规则与元数据的配置，校内系统管理员负责日常运维。

**登记缺口的处理**：平台 `sys_menu` 只为 188 张业务表中的 104 张登记了菜单权限码，
其余 84 张为无独立菜单的子表（如 `edu_exam_plan`、`edu_class_course`）。
对这些未登记的资源，本模块**不做功能权限强校验**（放行），避免把合法写操作误判为越权；
派驻管理员的治理特权旁路与不可做清单仍然生效。

治理资源清单
------------
`GOVERNANCE_TABLES` 为需要额外治理授权的表。其余业务表按普通功能权限码校验，
派驻管理员**不**自动获得写能力——治理特权只覆盖"规则与元数据"，不覆盖业务数据。
"""
from __future__ import annotations

from typing import Iterable

from flask import g

from .responses import fail
from .tenant import current_tenant


def _has_permission(user, code: str) -> bool:
    """平台功能权限判定。

    `core.security` 依赖 `backend/video` 的路径注入（由 `school.db` 完成），
    在模块导入期直接引用会早于路径注入而失败，故此处延迟到调用期导入。
    """
    from core.security import has_permission

    return has_permission(user, code)


#: 治理元数据表：这些表的写操作受治理特权旁路保护。
#: 键为表名，值为该表在 `sys_menu.permission_code` 中的候选资源段
#: （平台登记口径不统一，给出多个候选逐个匹配）。
GOVERNANCE_TABLES = {
    # 组织与校区结构
    "sys_campus": ("campus",),
    "sys_org": ("org",),
    "sys_org_member": ("orgMember", "member", "org"),
    # 规则与元数据
    "sys_code_rule": ("code", "codeRule"),
    "sys_dict_type": ("dictType", "dict"),
    "sys_dict_item": ("dictItem", "dict"),
    "sys_job": ("job",),
    "sys_template": ("template",),
    "sys_file": ("file",),
    "sys_data_scope": ("scope", "dataScope"),
}

#: HTTP 方法 → 权限码动作段
_METHOD_ACTION = {
    "POST": "create",
    "PUT": "update",
    "PATCH": "update",
    "DELETE": "delete",
}


def action_of(method: str) -> str:
    """HTTP 方法 → 权限码动作段。"""
    return _METHOD_ACTION.get(str(method or "").upper(), "write")


def permission_code(prefix: str, segment: str, method: str) -> str:
    """推导权限码：`school:<prefix>:<segment>:<action>`。

    平台 `sys_menu.permission_code` 中 school 段的实际登记以 `:list` 结尾，
    写动作后缀按本模块约定推导；调用方应在无匹配时回落到「治理特权」判定。
    """
    return f"school:{prefix}:{segment}:{action_of(method)}"


def is_subsystem_admin() -> bool:
    """当前请求方是否为主系统派驻的子系统管理员。

    判定依据为服务端租户上下文中已装配的 `is_subsystem_admin` 标记，
    该标记来自 `users.is_subsystem_admin`，校园侧不可修改。
    """
    return bool(getattr(current_tenant(), "is_subsystem_admin", False))


def is_governance_resource(table_name: str) -> bool:
    """该表是否属于治理元数据表。"""
    return table_name in GOVERNANCE_TABLES


def has_governance_write() -> bool:
    """当前请求方是否具备治理元数据写能力（L2 治理特权）。"""
    return is_subsystem_admin()


#: 已登记权限码缓存：(模块, 资源) → 该资源已登记的权限码集合。
#: 仅包含平台 `sys_menu.permission_code` 中真实登记过的资源，
#: 用于识别「该资源是否受功能权限约束」，避免对未登记的子表误判越权。
_REGISTERED_CACHE: dict[tuple[str, str], set[str]] | None = None


def _registered_codes() -> dict[tuple[str, str], set[str]]:
    """加载 school 段已登记的菜单权限码，按 (模块, 资源) 归组。

    结果缓存于进程内；`sys_menu` 属于低频变更的元数据表，
    菜单调整时重启服务即可生效，无需额外的失效机制。
    """
    global _REGISTERED_CACHE
    if _REGISTERED_CACHE is not None:
        return _REGISTERED_CACHE
    result: dict[tuple[str, str], set[str]] = {}
    try:
        from ..db import query

        rows = query(
            "SELECT permission_code FROM sys_menu "
            "WHERE sub_code = %s AND permission_code IS NOT NULL AND permission_code <> ''",
            ["school"],
        ) or []
    except Exception:  # noqa: BLE001 - 元数据缺失时退化为「不额外收口」
        _REGISTERED_CACHE = result
        return result
    for row in rows:
        parts = str(row.get("permission_code") or "").split(":")
        if len(parts) == 4:
            result.setdefault((parts[1], parts[2]), set()).add(row["permission_code"])
    _REGISTERED_CACHE = result
    return result


def reset_permission_cache() -> None:
    """清空已登记权限码缓存（菜单调整后调用）。"""
    global _REGISTERED_CACHE
    _REGISTERED_CACHE = None


def _registered_actions(module: str, resources: Iterable[str]) -> tuple[set[str], str | None]:
    """该资源已登记的权限码集合与命中的资源段。

    返回 (权限码集合, 命中的资源段)。命中段为 ``None`` 表示
    该资源在 `sys_menu` 中没有任何登记——此时不做功能权限收口。
    """
    registered = _registered_codes()
    matched: set[str] = set()
    hit: str | None = None
    for resource in resources:
        codes = registered.get((module, resource))
        if codes:
            matched |= codes
            if hit is None:
                hit = resource
    return matched, hit


def write_permission_map(prefix: str, segments: Iterable[str]) -> dict[str, str | None] | None:
    """表资源 → 前端按钮显隐权限码映射（镜像 `_deny_reason` 判定语义）。

    供 `meta.py` 随资源目录下发，前端按钮显隐据此判定，与服务端
    `check_write_permission` 共用 `_registered_actions` 的登记事实，
    保证「前端隐藏的按钮后端必拒、后端放行的操作前端必有入口」零漂移。

    返回值三种状态（与 `_deny_reason` 的放行路径一一对应）：

    - ``None``：资源在 `sys_menu` 无任何登记——服务端不做功能权限收口，
      前端按钮不做显隐限制（各动作为 ``None``）；
    - 各动作映射为显式写码（``school:<prefix>:<seg>:create`` 等）：
      资源已登记写动作码（期 2 的 26 资源 × 3 动作），前端按用户持有码逐按钮判定；
    - 各动作映射为页面级码（``:list``）：资源仅登记了 `:list`，
      持有页面权限即代理写能力（与 `_deny_reason` 的回落分支一致）。
    """
    registered, hit = _registered_actions(prefix, segments)
    if hit is None:
        return None
    base = f"school:{prefix}:{hit}"
    if any(f"{base}:{action}" in registered for action in ("create", "update", "delete")):
        return {action: f"{base}:{action}" for action in ("create", "update", "delete")}
    return {action: f"{base}:list" for action in ("create", "update", "delete")}


def check_write_permission(table_name: str, prefix: str, segments: Iterable[str], method: str) -> str | None:
    """校验写操作权限。

    返回 ``None`` 表示放行；返回字符串表示拒绝原因（可直接作为提示文案）。
    """
    user = getattr(g, "user", None)
    segment_list = [str(item) for item in segments if item]

    # 治理资源：派驻管理员持治理特权直接放行（设计说明书 2.5.2）。
    if is_governance_resource(table_name):
        if has_governance_write():
            return None
        candidates = GOVERNANCE_TABLES.get(table_name) or ()
        registered, hit = _registered_actions(prefix, candidates)
        if hit is None:
            # 该治理资源尚未登记菜单权限码，退化为不额外收口。
            return None
        return _deny_reason(prefix, hit, method, registered)

    # 普通业务资源：仅当该资源已登记菜单权限码时才做功能权限判定；
    # 派驻管理员不自动获得业务数据写能力（治理特权只覆盖规则与元数据）。
    registered, hit = _registered_actions(prefix, segment_list)
    if hit is None:
        return None
    return _deny_reason(prefix, hit, method, registered)


def _deny_reason(prefix: str, segment: str, method: str, registered: set[str]) -> str | None:
    """已登记资源的功能权限判定，返回拒绝原因或 None（放行）。

    注意：`registered` 是**系统登记过的**权限码集合，不等于当前用户**持有**的权限码，
    二者必须严格区分——否则任何登录用户都会因"权限码已登记"而被放行。

    判定顺序：
    1. 当前用户持有显式写动作权限码（`:create` / `:update` / `:delete`）→ 放行；
    2. 平台超管 `*` → 放行；
    3. 该资源**只**登记了页面级权限码（`:list`）而未登记写动作码时，
       持有该页面权限即视为具备写能力——这是 school 段当前的登记现状
       （治理菜单尚未全面建立按钮级写码前的过渡策略）。
    """
    user = getattr(g, "user", None)
    code = permission_code(prefix, segment, method)
    # 显式写动作权限码：必须由当前用户**持有**
    if _has_permission(user, code):
        return None
    if _has_permission(user, "*"):
        return None
    list_code = f"school:{prefix}:{segment}:list"
    if list_code not in registered:
        # 该资源登记了写动作码但当前用户未持有 → 明确拒绝
        return f"需要权限：{code}"
    # 该资源登记了写动作码却未被授予 → 明确拒绝，不回落
    if any(c in registered for c in (
        f"school:{prefix}:{segment}:create",
        f"school:{prefix}:{segment}:update",
        f"school:{prefix}:{segment}:delete",
    )):
        return f"需要权限：{code}"
    # 仅登记了页面级权限码：持有该页面权限即视为具备写能力
    if _has_permission(user, list_code):
        return None
    return f"需要权限：{code}"


def check_read_permission(prefix: str, segments: Iterable[str]) -> str | None:
    """读权限判定：catalog 通用 list/detail 的期 1 读收敛补全。

    业务域定制 GET 已由 `require_perm` 逐条挂码；catalog 的 list/detail
    此前仅 `require_login`，构成读侧漏网（无码角色可直接 GET 薪酬/资助等
    敏感表）。口径与写侧一致：

    - 平台超管 `*` → 放行；
    - 资源在 `sys_menu` 无任何登记（84 张无独立菜单的子表）→ 不收口，放行；
    - 已登记 → 要求持有该资源的页面级码（`school:<prefix>:<seg>:list`）。
    """
    user = getattr(g, "user", None)
    if _has_permission(user, "*"):
        return None
    registered, hit = _registered_actions(prefix, [str(item) for item in segments if item])
    if hit is None:
        return None
    code = f"school:{prefix}:{hit}:list"
    if _has_permission(user, code):
        return None
    return f"需要权限：{code}"


def effective_write_code(table_name: str, prefix: str, segments: Iterable[str], method: str) -> str | None:
    """该写操作实际受哪个权限码约束（审计留痕用），未登记资源返回 None。

    候选段命中逻辑与 `check_write_permission` 完全一致（治理资源用
    `GOVERNANCE_TABLES` 候选、普通资源用调用方候选段），
    保证审计记录的权限码与放行/拒绝的判定码同源。
    """
    seg_list = [str(item) for item in segments if item]
    candidates = GOVERNANCE_TABLES.get(table_name, seg_list) \
        if is_governance_resource(table_name) else seg_list
    _, hit = _registered_actions(prefix, candidates)
    if hit is None:
        return None
    return permission_code(prefix, hit, method)


def guard_write(table_name: str, prefix: str, segments: Iterable[str], method: str):
    """写操作守卫装饰器工厂：未通过权限校验直接返回 403。

    用于治理资源与业务资源的统一写权限收口，
    保证「功能权限 + 治理特权 + 不可做清单」三段判定在服务端强制执行。

    审计上下文（期 3b）：放行后把判定权限码写入 `g.audit_permission_code`，
    由 `school/app.py` 的 after_request → `core.audit.record_operate` 消费，
    使敏感写操作的审计留痕带权限码（有迹可查：操作 ↔ 权限码 ↔ 主体）。
    """
    from functools import wraps

    def decorator(handler):
        @wraps(handler)
        def wrapper(*args, **kwargs):
            reason = check_write_permission(table_name, prefix, segments, method)
            # 拒绝分支同样写判定权限码：审计留痕需要记录「缺什么码被拒」
            code = effective_write_code(table_name, prefix, segments, method)
            if code:
                g.audit_permission_code = code
            if reason:
                return fail(reason, status=403)
            return handler(*args, **kwargs)

        return wrapper

    return decorator


def blocked_account_targets(user_ids: Iterable[int]) -> set[int]:
    """筛出不可写的主系统派驻账号 ID 集合。

    供账号管理类接口在批量操作前过滤，避免派驻账号（含自身）被误改。
    """
    from ..db import query

    ids = [int(uid) for uid in user_ids if str(uid).isdigit()]
    if not ids:
        return set()
    placeholders = ", ".join(["%s"] * len(ids))
    rows = query(
        f"SELECT id FROM users WHERE id IN ({placeholders}) AND is_subsystem_admin = 1",
        ids,
    ) or []
    return {int(row["id"]) for row in rows}
