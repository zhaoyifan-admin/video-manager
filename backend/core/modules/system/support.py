"""P1 共享工具：分页、密码策略、权限缓存失效、主角色同步。

约束：
1. 所有 SQL 参数化，字段白名单由调用方显式提供，禁止拼接请求里的列名；
2. 多表写入使用 db.get_conn() 显式事务，避免中途失败留下半套关联数据；
3. 权限相关数据变更后递增 sys_config.permission_version，使各进程缓存失效。
"""
import re
from datetime import datetime, timedelta

from flask import request

import db
from auth import hash_password, verify_password
from ... import cache
from ...subsystem_code import MAIN_CODE as MAIN_SUBSYSTEM_CODE, normalize as normalize_sub_code


class TxConnection:
    """PyMySQL 原生连接的事务包装器：提供 execute/fetchone/fetchall/lastrowid。

    只用于 P1 多表写入，不改变 db.get_conn() 本身，避免影响视频子系统既有
    「with conn.cursor() as cur」写法。
    """

    def __init__(self, conn):
        self._conn = conn
        self._cursor = None
        self.lastrowid = None

    def execute(self, sql, args=None):
        if self._cursor is not None:
            self._cursor.close()
        self._cursor = self._conn.cursor()
        self._cursor.execute(sql, args or ())
        self.lastrowid = self._cursor.lastrowid
        return self

    def fetchone(self):
        return self._cursor.fetchone() if self._cursor is not None else None

    def fetchall(self):
        return self._cursor.fetchall() if self._cursor is not None else []

    def commit(self):
        self._conn.commit()

    def rollback(self):
        self._conn.rollback()

    def close(self):
        if self._cursor is not None:
            self._cursor.close()
        self._conn.close()


def get_conn():
    """取得 P1 事务连接（原生 PyMySQL 连接 + cursor 语义包装）。"""
    return TxConnection(db.get_conn())


# 主系统标识统一为 main（见 core.subsystem_code 单一真源）。
# 空值表示调用方未指定，读取时归一到 main；不存在其他别名。


OPTIONS_TTL = 300


def _permission_version_snapshot():
    """读取 permission_version；缺表/库不可用时返回 0（缓存退化为短 TTL 兜底）。"""
    try:
        row = db.query(
            "SELECT config_value FROM sys_config WHERE config_key = 'permission_version' LIMIT 1",
            one=True,
        )
        return str((row or {}).get("config_value") or "0")
    except Exception:  # noqa: BLE001 - 降级场景与 captcha_config 同口径
        return "0"


def system_options():
    """归属系统下拉数据源：主系统 + 真实子系统。

    读多写少的全局配置：缓存 key 纳入 permission_version，子系统增删改/
    启停（subsystems.py）递增版本号后自动失效重查。
    """
    version = _permission_version_snapshot()
    return cache.remember(f"system:options:{version}", OPTIONS_TTL, _query_system_options)


def _query_system_options():
    rows = db.query(
        "SELECT sub_code, sub_name FROM sys_subsystem ORDER BY sort_no, id"
    ) or []
    return [{"code": MAIN_SUBSYSTEM_CODE, "name": "主系统"}] + [
        {"code": row["sub_code"], "name": row["sub_name"]} for row in rows
    ]


# 主角色优先级：与 auth.py 的 ROLE_LEVELS 保持一致，写多角色时同步 users.role 快照。
# reviewer 审核员已并入 manager，不再作为独立角色参与优先级。
ROLE_PRIORITY = {"admin": 3, "manager": 2, "user": 1}
VALID_ROLES = tuple(ROLE_PRIORITY)


def primary_role(codes):
    """从多角色集合中取主角色快照：admin > manager > user。"""
    codes = [code for code in (codes or []) if code in ROLE_PRIORITY]
    if not codes:
        return "user"
    return sorted(codes, key=lambda code: (-ROLE_PRIORITY[code], code))[0]


def page_args():
    """读取分页参数；pageSize 上限 200，避免一次拉取整表。"""
    try:
        page = max(1, int(request.args.get("page", 1)))
    except (TypeError, ValueError):
        page = 1
    try:
        size = min(200, max(1, int(request.args.get("pageSize", 10))))
    except (TypeError, ValueError):
        size = 10
    return page, size


def like(value):
    """构造 LIKE 参数；空串返回 None，由调用方决定是否加条件。"""
    value = (value or "").strip()
    return f"%{value}%" if value else None


def pwd_policy():
    """从 sys_config.security 读取密码策略，改配置即时生效。"""
    rows = db.query(
        "SELECT config_key, config_value FROM sys_config WHERE config_group = 'security'"
    ) or []
    cfg = {row["config_key"]: row["config_value"] for row in rows}

    def number(key, default):
        try:
            return int(cfg.get(key, default))
        except (TypeError, ValueError):
            return default

    return {
        "minLength": number("pwd_min_length", 8),
        "requireComplex": cfg.get("pwd_require_complex", "1") == "1",
        "historyLimit": number("pwd_history_limit", 3),
        "lockThreshold": number("pwd_lock_threshold", 5),
        "lockMinutes": number("pwd_lock_minutes", 15),
        "expireDays": number("pwd_expire_days", 90),
    }


def validate_password(password, user_id=None, conn=None):
    """校验密码策略：长度、复杂度、历史不可复用。通过返回 None，否则返回错误文案。"""
    policy = pwd_policy()
    text = str(password or "")
    if len(text) < policy["minLength"]:
        return f"密码至少 {policy['minLength']} 位"
    if policy["requireComplex"] and not (
        re.search(r"[A-Za-z]", text) and re.search(r"\d", text)
    ):
        return "密码需同时包含字母和数字"
    limit = policy["historyLimit"]
    if user_id and limit > 0:
        sql = (
            "SELECT password_hash FROM sys_password_history WHERE user_id = %s "
            "ORDER BY changed_at DESC, id DESC LIMIT %s"
        )
        rows = (conn.execute(sql, (user_id, limit)).fetchall() if conn is not None
                else db.query(sql, (user_id, limit)))
        for row in rows or []:
            if verify_password(row["password_hash"], text):
                return "密码不能与最近使用的密码相同"
    return None


def write_password_history(conn, user_id, raw_password):
    """写入密码历史并清理超出策略条数的旧记录；调用方负责事务。"""
    policy = pwd_policy()
    conn.execute(
        "INSERT INTO sys_password_history (user_id, password_hash) VALUES (%s, %s)",
        (user_id, hash_password(raw_password)),
    )
    conn.execute(
        "DELETE FROM sys_password_history WHERE user_id = %s AND id NOT IN ("
        "  SELECT id FROM (SELECT id FROM sys_password_history WHERE user_id = %s "
        "  ORDER BY changed_at DESC, id DESC LIMIT %s) t)",
        (user_id, user_id, max(0, policy["historyLimit"])),
    )


def bump_permission_version(conn=None):
    """权限数据变更后递增版本号并清空本进程缓存。"""
    sql = (
        "UPDATE sys_config SET config_value = CAST(config_value AS UNSIGNED) + 1 "
        "WHERE config_key = 'permission_version'"
    )
    if conn is not None:
        conn.execute(sql)
    else:
        db.execute(sql)
    cache.invalidate_prefix("permissions:")
    cache.invalidate_prefix("menus:")


def ensure_role_codes(conn, codes, customer_id=None, sub_code=None):
    """校验角色编码都存在且启用；返回 sys_role 行列表。

    角色必须真实客户归属（customer_id>0，平台自用角色归平台运营方 id=1）：
    本客户自建角色可直接用；跨客户复用须在 sys_customer_role 登记启用；
    子系统归属角色（school/property 等）由所属子系统的订阅与权限管理约束。
    传入 customer_id 时杜绝跨客户复用其他客户的自建角色。
    sub_code 指定时只选该归属角色（主系统编辑账号传 main，隔离子系统自建角色）。
    """
    codes = list(dict.fromkeys(codes or []))
    if not codes:
        return []
    marks = ",".join(["%s"] * len(codes))
    sql = (
        f"SELECT id, role_code, built_in, customer_id, "
        f"COALESCE(NULLIF(sub_code, ''), 'main') AS role_sub_code "
        f"FROM sys_role WHERE status = 1 AND role_code IN ({marks})"
    )
    args = list(codes)
    if customer_id is not None:
        # 本客户自建角色，或登记启用给本客户的角色；排除无关客户角色。
        sql += (" AND (customer_id = %s OR EXISTS (SELECT 1 FROM sys_customer_role cr0 "
                "WHERE cr0.customer_id = %s AND cr0.role_id = sys_role.id "
                "AND cr0.enabled_flag = 1))")
        args.extend([customer_id, customer_id])
    if sub_code:
        # COALESCE 兼容迁移前无 sub_code 列的旧库（存量角色语义等同 main）。
        sql += " AND COALESCE(NULLIF(sub_code, ''), 'main') = %s"
        args.append(sub_code)
    rows = conn.execute(sql, args).fetchall()

    # 客户维：仅 main 模板需 sys_customer_role 登记启用；子系统模板
    # （school-admin/property-admin 等）由所属子系统的订阅与权限管理约束，
    # 不走客户授权台的角色启用登记。
    if customer_id is not None and customer_id > 0:
        try:
            enabled_ids = {
                int(r["role_id"]) for r in conn.execute(
                    "SELECT role_id FROM sys_customer_role "
                    "WHERE customer_id = %s AND enabled_flag = 1",
                    (customer_id,),
                ).fetchall()
            }
            rows = [r for r in rows
                    if int(r["customer_id"] or 0) == int(customer_id)
                    or normalize_sub_code(r["role_sub_code"]) != MAIN_SUBSYSTEM_CODE
                    or int(r["id"]) in enabled_ids]
        except Exception:  # noqa: BLE001 - 旧库无 sys_customer_role 时不额外过滤
            pass

    # 同编码同时存在客户自建角色与平台模板时，优先绑定客户自建角色。
    selected = {}
    for row in rows:
        code = row["role_code"]
        exact = customer_id is not None and int(row["customer_id"] or 0) == int(customer_id)
        if exact or code not in selected:
            selected[code] = row
    missing = [code for code in codes if code not in selected]
    if missing:
        raise ValueError(f"角色不存在或已停用：{', '.join(missing)}")
    return [selected[code] for code in codes]


def ensure_dept(conn, dept_id):
    """校验部门存在且启用；dept_id=0 允许（未分配）。"""
    if not dept_id:
        return None
    row = conn.execute(
        "SELECT id, dept_name FROM sys_dept WHERE id = %s AND enabled_flag = 1", (dept_id,)
    ).fetchone()
    if not row:
        raise ValueError("部门不存在或已停用")
    return row


def sync_user_roles(conn, user_id, codes, customer_id=None, sub_code="main"):
    """重建用户-角色关联并同步 users.role 主角色快照。

    仅重建指定 sub_code 归属的角色（默认 main），子系统分配的角色由各自系统维护，
    避免主系统编辑账号时误清物业/校务的角色授权。ensure_role_codes 同时按 sub_code
    过滤，防止子系统同编码角色被误绑到主系统账号。
    """
    roles = ensure_role_codes(conn, codes, customer_id, sub_code=sub_code)
    conn.execute(
        "DELETE FROM sys_user_role WHERE user_id = %s AND role_id IN "
        "(SELECT id FROM sys_role WHERE sub_code = %s)",
        (user_id, sub_code),
    )
    for role in roles:
        conn.execute(
            "INSERT INTO sys_user_role (user_id, role_id) VALUES (%s, %s)",
            (user_id, role["id"]),
        )
    conn.execute(
        "UPDATE users SET role = %s WHERE id = %s",
        (primary_role([row["role_code"] for row in roles]), user_id),
    )
    return roles


def sync_user_posts(conn, user_id, post_ids):
    """重建用户-岗位关联。"""
    ids = list(dict.fromkeys(int(pid) for pid in (post_ids or []) if str(pid).isdigit()))
    conn.execute("DELETE FROM sys_user_post WHERE user_id = %s", (user_id,))
    if not ids:
        return
    marks = ",".join(["%s"] * len(ids))
    exists = conn.execute(
        f"SELECT id FROM sys_post WHERE enabled_flag = 1 AND id IN ({marks})", ids
    ).fetchall()
    valid = [row["id"] for row in exists]
    if len(valid) != len(ids):
        raise ValueError("岗位不存在或已停用")
    for pid in valid:
        conn.execute(
            "INSERT INTO sys_user_post (user_id, post_id) VALUES (%s, %s)", (user_id, pid)
        )


def is_locked(profile):
    """账号是否处于锁定期。"""
    if not profile or not profile.get("locked_until"):
        return False
    try:
        return datetime.strptime(str(profile["locked_until"]), "%Y-%m-%d %H:%M:%S") > datetime.now()
    except (TypeError, ValueError):
        return False


def lock_window():
    """锁定截止时间（字符串，MySQL DATETIME 兼容格式）。"""
    return (datetime.now() + timedelta(minutes=pwd_policy()["lockMinutes"])).strftime("%Y-%m-%d %H:%M:%S")
