"""审计写入与数据范围生成（P3）。

设计约束：
1. 审计失败不能影响主流程：record_* 内部吞掉异常，只记录到应用日志；
2. 敏感字段（密码 / 令牌 / 密钥）递归脱敏后才落库；
3. 数据范围只生成参数化 SQL 片段与参数列表，禁止插值请求输入；
4. 视频公开可见规则仍由 auth.visible_sql 独立保留，本模块不触碰视频子系统；
5. 审计总开关（core.audit_config）关闭时三类日志一律不写，默认关闭。
"""
import json
import time
from flask import g, has_app_context, request

import db

# 命中即脱敏（大小写不敏感，支持 camelCase 与 snake_case）。
SENSITIVE_KEYS = {
    "password", "passwordhash", "oldpassword", "newpassword", "pwd", "oldpwd", "newpwd",
    "token", "accesstoken", "refreshtoken", "secret", "clientsecret", "apikey",
    "password_hash", "confirm_password", "confirmpassword",
}
MASK = "***"

# 多角色取最宽范围：ALL > DEPT_TREE > DEPT/CUSTOM > SELF。
SCOPE_RANK = {"SELF": 1, "DEPT": 2, "CUSTOM": 2, "DEPT_TREE": 3, "ALL": 4}


def _audit_enabled() -> bool:
    """审计总开关：读取异常一律按「关闭」处理，绝不影响主流程。"""
    try:
        from .audit_config import is_enabled
        return is_enabled()
    except Exception:  # noqa: BLE001 - 审计开关容错
        return False


def mask_payload(value):
    """递归脱敏：dict 的敏感 key 置为 ***，list 逐项处理，其他原样返回。"""
    if isinstance(value, dict):
        return {
            key: (MASK if str(key).lower().replace("_", "") in
                  {k.replace("_", "") for k in SENSITIVE_KEYS}
                  else mask_payload(item))
            for key, item in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [mask_payload(item) for item in value]
    return value


def _dump(value, limit=4000):
    """安全序列化为 JSON 字符串；超长截断，避免把整个请求体塞进日志。"""
    try:
        text = json.dumps(mask_payload(value), ensure_ascii=False, default=str)
    except Exception:  # noqa: BLE001 - 审计容错
        text = str(value)[:limit]
    return text[:limit]


def _actor():
    if not has_app_context():
        return None
    return g.get("user")


def _login_ip():
    if not has_app_context():
        return ""
    forwarded = request.headers.get("X-Forwarded-For", "")
    if forwarded:
        return forwarded.split(",")[0].strip()[:64]
    return (request.remote_addr or "")[:64]


def _audit_customer_id(user=None, user_id=0):
    """审计客户归属：显式 g.audit_* 优先，其次按用户查归属。

    有迹可查铁律：主体未知（未登录 / 账号不存在）时返回 None，落库为 NULL——
    0 不是合法客户 ID，禁止以 0 充当归属占位。
    """
    if has_app_context() and getattr(g, "audit_customer_id", None) is not None:
        value = int(g.audit_customer_id or 0)
        return value or None
    uid = int((user or {}).get("id") or user_id or 0)
    if uid:
        row = db.query("SELECT customer_id FROM users WHERE id = %s", (uid,), one=True)
        return int((row or {}).get("customer_id") or 0) or None
    return None


def _audit_sub_code():
    """审计子系统编码：显式 g.audit_* 优先，未显式时按请求路径推导。

    与 record_operate 不同，登录 / 异常日志即使未登录也要记录发生入口，
    因此这里不依赖 g.user 是否存在。
    """
    if not has_app_context():
        return ""
    if getattr(g, "audit_sub_code", None) is not None:
        return str(g.audit_sub_code or "")[:64]
    from .customer_context import sub_code_from_request
    return sub_code_from_request(request)


def record_login(user_id=0, account="", success=True, fail_reason="",
                 customer_id=None, sub_code=None):
    """登录审计：成功与失败都记。

    customer_id / sub_code 可由调用方显式传入（登录请求体可能带 subsystem），
    未传时按用户归属与请求入口自动补齐；账号不存在的失败登录归属为 NULL
    （有迹可查铁律：不用 0 冒充客户归属，主体靠 account_snapshot + IP 追溯）。
    审计总开关关闭时直接返回。
    """
    if not _audit_enabled():
        return
    try:
        cid = int(customer_id) if customer_id is not None else _audit_customer_id(user_id=user_id)
        sc = str(sub_code)[:64] if sub_code is not None else _audit_sub_code()
        db.execute(
            "INSERT INTO sys_login_log "
            "(user_id, customer_id, sub_code, account_snapshot, login_ip, result_flag, fail_reason) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s)",
            (int(user_id or 0), cid, sc, str(account or "")[:128], _login_ip(),
             1 if success else 0, str(fail_reason or "")[:128]),
        )
    except Exception:  # noqa: BLE001 - 审计失败不影响登录
        pass


def record_operate(module, action, success=True, target=None):
    """操作审计：由平台 after_request 统一调用，快照自动脱敏。审计关闭时不写。"""
    if not _audit_enabled():
        return
    try:
        user = _actor() or {}
        if has_app_context():
            # 业务接口可显式写 g.audit_*；未写时按登录用户与请求路径补齐上下文。
            from .customer_context import resolve_context
            resolve_context(g.get("user"), request)
        if target is None and has_app_context():
            target = request.get_json(silent=True)
        started = g.get("_audit_start") if has_app_context() else None
        cost_ms = int((time.monotonic() - started) * 1000) if started else 0
        snapshot = {
            "id": user.get("id", 0),
            "username": user.get("username", ""),
            "role": user.get("role", ""),
        }
        path = request.path if has_app_context() else ""
        method = request.method if has_app_context() else ""
        # 审计上下文由业务接口写入 g.audit_*；主体未知时归属为 NULL（有迹可查铁律：禁止 0 占位）。
        raw_customer = g.get("audit_customer_id") if has_app_context() else None
        context = {
            "customer_id": int(raw_customer) if raw_customer else None,
            "sub_code": str(g.get("audit_sub_code") or "")[:64] if has_app_context() else "",
            "permission_code": (
                str(g.get("audit_permission_code") or "")[:100] if has_app_context() else ""
            ),
        }
        db.execute(
            "INSERT INTO sys_operate_log "
            "(operator_id, customer_id, sub_code, permission_code, operator_snapshot, "
            "module_code, action_code, target_snapshot, request_path, success_flag, cost_ms) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
            (int(user.get("id") or 0), context["customer_id"], context["sub_code"],
             context["permission_code"], _dump(snapshot, 255), str(module)[:64],
             str(action)[:64], _dump(target), f"{method} {path}"[:300],
             1 if success else 0, min(cost_ms, 60000)),
        )
    except Exception:  # noqa: BLE001 - 审计失败不影响业务响应
        pass


def record_exception(exc):
    """异常审计：只存类型与摘要，不落完整堆栈。

    客户归属优先取业务接口显式写入的 g.audit_customer_id（如跨客户授权请求），
    否则按当前登录用户查询；子系统编码始终按请求入口推导，未登录也记录。
    审计总开关关闭时直接返回。
    """
    if not _audit_enabled():
        return
    try:
        user = _actor() or {}
        path = request.path if has_app_context() else ""
        method = request.method if has_app_context() else ""
        customer_id = _audit_customer_id(user=user)
        sub_code = _audit_sub_code()
        db.execute(
            "INSERT INTO sys_exception_log "
            "(user_id, customer_id, sub_code, request_path, exception_type, message_digest) "
            "VALUES (%s, %s, %s, %s, %s, %s)",
            (int(user.get("id") or 0), customer_id, sub_code, f"{method} {path}"[:300],
             type(exc).__name__[:128], str(exc)[:500]),
        )
    except Exception:  # noqa: BLE001 - 审计失败不影响错误响应
        pass


def _customer_id_of(user):
    """用户客户归属；缺列时回退平台方，保证存量库可用。"""
    if not user:
        return 0
    try:
        row = db.query(
            "SELECT customer_id FROM users WHERE id = %s", (user["id"],), one=True
        )
        return int((row or {}).get("customer_id") or 0)
    except Exception:  # noqa: BLE001
        return 1


def _user_role_ids(user):
    """当前用户持有的角色 ID；缺表时回退空列表。"""
    try:
        rows = db.query(
            "SELECT ur.role_id FROM sys_user_role ur "
            "JOIN sys_role r ON r.id = ur.role_id "
            "WHERE ur.user_id = %s AND r.status = 1",
            (user["id"],),
        ) or []
    except Exception:  # noqa: BLE001 - 缺表兼容
        rows = []
    return [int(row["role_id"]) for row in rows]


def effective_scope(user):
    """当前用户最宽的数据范围编码。

    共用角色模型下 data_scope 存于 sys_customer_role（客户维度），不再读 sys_role；
    旧库无该表时回退 sys_role.data_scope，再回退 users.role 快照。
    """
    if not user:
        return "SELF"
    cid = _customer_id_of(user)
    role_ids = _user_role_ids(user)
    scopes = []
    if role_ids:
        try:
            marks = ",".join(["%s"] * len(role_ids))
            rows = db.query(
                f"SELECT data_scope FROM sys_customer_role "
                f"WHERE customer_id = %s AND enabled_flag = 1 AND role_id IN ({marks})",
                [cid] + role_ids,
            ) or []
            scopes = [row["data_scope"] for row in rows if row.get("data_scope") in SCOPE_RANK]
        except Exception:  # noqa: BLE001 - 旧库无 sys_customer_role 回退
            pass
    if not scopes and role_ids:
        try:
            marks = ",".join(["%s"] * len(role_ids))
            rows = db.query(
                f"SELECT data_scope FROM sys_role WHERE status = 1 AND id IN ({marks})",
                role_ids,
            ) or []
            scopes = [row["data_scope"] for row in rows if row.get("data_scope") in SCOPE_RANK]
        except Exception:  # noqa: BLE001
            pass
    if not scopes:
        legacy = user.get("role") or "user"
        return "ALL" if legacy == "admin" else ("DEPT_TREE" if legacy == "manager" else "SELF")
    return max(scopes, key=lambda code: SCOPE_RANK[code])


def _dept_of(user_id):
    row = db.query(
        "SELECT dept_id FROM sys_user_profile WHERE user_id = %s", (user_id,), one=True
    )
    return int(row["dept_id"]) if row and row["dept_id"] else 0


def visible_dept_ids(user):
    """返回 (是否可见全部部门, 可见部门 ID 列表)。

    与 scope_clause 共用 effective_scope，但面向“部门/表单候选”这类
    没有 owner 字段的资源。SELF 只暴露本人所属部门；未分配部门时一律空集。
    """
    if not user:
        return False, []
    scope = effective_scope(user)
    if scope == "ALL":
        return True, []
    dept_id = _dept_of(user["id"])
    if scope == "SELF":
        return False, [dept_id] if dept_id else []
    if not dept_id:
        return False, []
    if scope == "DEPT":
        return False, [dept_id]
    if scope == "DEPT_TREE":
        row = db.query(
            "SELECT ancestor_path FROM sys_dept WHERE id = %s", (dept_id,), one=True
        )
        base = (row or {}).get("ancestor_path") or "/"
        pattern = f"{base}{dept_id}/%"
        rows = db.query("SELECT id FROM sys_dept WHERE ancestor_path LIKE %s", (pattern,)) or []
        return False, [dept_id] + [int(item["id"]) for item in rows]

    # CUSTOM：仅本客户下 sys_role_dept 授权的部门。
    cid = _customer_id_of(user)
    role_ids = _user_role_ids(user)
    if not role_ids:
        return False, []
    marks = ",".join(["%s"] * len(role_ids))
    try:
        rows = db.query(
            f"SELECT DISTINCT dept_id FROM sys_role_dept "
            f"WHERE customer_id = %s AND role_id IN ({marks})",
            [cid] + role_ids,
        ) or []
    except Exception:  # noqa: BLE001 - 旧库无 customer_id 列回退
        rows = db.query(
            f"SELECT DISTINCT dept_id FROM sys_role_dept WHERE role_id IN ({marks})", role_ids
        ) or []
    return False, [int(item["dept_id"]) for item in rows if item["dept_id"]]


def scope_clause(user, owner_field="user_id", table_alias=""):
    """返回 (SQL 片段, 参数列表)，供列表接口参数化拼接。

    owner_field 必须由调用方显式传入白名单字段，禁止来自请求参数。
    """
    if not user:
        return "FALSE", []
    scope = effective_scope(user)
    alias = f"{table_alias}." if table_alias else ""
    owner = f"{alias}{owner_field}"

    if scope == "ALL":
        return "TRUE", []
    if scope == "SELF":
        return f"{owner} = %s", [user["id"]]

    dept_id = _dept_of(user["id"])
    if not dept_id:
        # 未分配部门：DEPT / DEPT_TREE / CUSTOM 都退化为仅本人，避免越权放大。
        return f"{owner} = %s", [user["id"]]

    if scope == "DEPT":
        return (
            f"{owner} IN (SELECT user_id FROM sys_user_profile WHERE dept_id = %s)",
            [dept_id],
        )

    if scope == "DEPT_TREE":
        row = db.query(
            "SELECT ancestor_path FROM sys_dept WHERE id = %s", (dept_id,), one=True
        )
        base = (row or {}).get("ancestor_path") or "/"
        pattern = f"{base}{dept_id}/%"
        return (
            f"{owner} IN (SELECT p.user_id FROM sys_user_profile p "
            f"JOIN sys_dept d ON d.id = p.dept_id "
            f"WHERE d.id = %s OR d.ancestor_path LIKE %s)",
            [dept_id, pattern],
        )

    # CUSTOM：本客户下 sys_role_dept 限定的部门集合；未配置部门时退化为仅本人。
    cid = _customer_id_of(user)
    role_ids = _user_role_ids(user)
    if not role_ids:
        return f"{owner} = %s", [user["id"]]
    marks = ",".join(["%s"] * len(role_ids))
    dept_subquery = (
        f"(SELECT dept_id FROM sys_role_dept WHERE customer_id = %s AND role_id IN ({marks}))"
    )
    return (
        f"{owner} IN (SELECT user_id FROM sys_user_profile WHERE dept_id IN {dept_subquery})",
        [cid] + role_ids,
    )
