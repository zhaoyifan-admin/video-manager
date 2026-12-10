"""用户管理：分页列表、新增/编辑/删除、密码重置、Excel 导入导出。

数据口径：
- users 是账号主表，只改 username / password_hash / role（主角色快照）；
- 组织与策略状态在 sys_user_profile；角色与岗位在多对多关联表；
- 读写角色/岗位时必须同步 users.role，保证视频子系统既有单层判断不失效。
"""
import io

from flask import Blueprint, g, request, send_file

import json

import db
from auth import hash_password, require_login
from responses import fail, ok
from core.security import can_access_user, can_assign_dept, data_scope, require_perm
from core.customer_context import PLATFORM_CUSTOMER_ID, customer_id_of, is_platform_admin
from .support import get_conn
from .support import  (
    VALID_ROLES, like, page_args, pwd_policy, sync_user_posts, sync_user_roles,
    validate_password, write_password_history, bump_permission_version,
)

bp = Blueprint("system_users", __name__)

# 主系统可见范围：主系统自有账号（sub_code=main，含勾选子系统角色的普通用户）
# + 主系统派发的子系统管理账号（is_subsystem_admin=1）。
# 子系统内部自建的账号（sub_code=子系统 且 is_subsystem_admin=0）由该子系统的
# 超级管理员维护，主系统列表/导出不再返回。
MAIN_SUB_SCOPE = (
    "(COALESCE(NULLIF(u.sub_code, ''), 'main') = 'main' OR u.is_subsystem_admin = 1)"
)

LIST_SQL = (
    "SELECT u.id, u.customer_id, u.sub_code, u.is_subsystem_admin, u.username, u.role, u.created_at, "
    "p.display_name, p.phone, p.email, p.dept_id, p.enabled_flag, "
    "p.pwd_updated_at, p.force_pwd_flag, p.locked_until, p.failed_attempts, "
    "d.dept_name, "
    "(SELECT GROUP_CONCAT(r.role_code ORDER BY r.sort_no) FROM sys_user_role ur "
    " JOIN sys_role r ON r.id = ur.role_id WHERE ur.user_id = u.id) AS role_codes, "
    "(SELECT GROUP_CONCAT(post.post_name ORDER BY post.sort_no) FROM sys_user_post up "
    " JOIN sys_post post ON post.id = up.post_id WHERE up.user_id = u.id) AS post_names "
    "FROM users u "
    "LEFT JOIN sys_user_profile p ON p.user_id = u.id "
    "LEFT JOIN sys_dept d ON d.id = p.dept_id "
)


def _row(item):
    role_codes = [code for code in (item.get("role_codes") or "").split(",") if code]
    return {
        "id": item["id"],
        "customerId": int(item.get("customer_id") or 0),
        "subCode": item.get("sub_code") or "main",
        "isSubsystemAdmin": bool(item.get("is_subsystem_admin")),
        "username": item["username"],
        "displayName": item.get("display_name") or "",
        "phone": item.get("phone") or "",
        "email": item.get("email") or "",
        "deptId": item.get("dept_id") or 0,
        "deptName": item.get("dept_name") or "",
        "primaryRole": item["role"],
        "roleCodes": role_codes,
        "postNames": item.get("post_names") or "",
        "enabled": bool(item.get("enabled_flag", 1)),
        "createdAt": item.get("created_at"),
        "pwdUpdatedAt": item.get("pwd_updated_at"),
        "forcePwd": bool(item.get("force_pwd_flag")),
        "locked": bool(item.get("locked_until")),
    }


def _own_customer_id():
    """当前账号归属；历史数据缺失时按平台客户处理。"""
    return customer_id_of(g.user) or 1


def _role_sources(codes, customer_id):
    """按客户确定每个角色编码的唯一来源：本客户自建优先，其次登记启用的角色。

    已取消平台模板(customer_id=0)归属；同一编码可由 sys_customer_role 登记
    引入到多个客户，这里按「本客户自建 > 登记引入」取唯一来源。
    ⚖️ 子系统隐私红线：仅解析 created_scope='main'（主系统建立）的角色；
    子系统自建私有角色不参与来源解析，相关编码经 ensure_role_codes 拒绝绑定。
    """
    codes = list(dict.fromkeys(codes or []))
    if not codes:
        return {}
    marks = ",".join(["%s"] * len(codes))
    rows = db.query(
        f"SELECT role_code, sub_code, customer_id FROM sys_role "
        f"WHERE role_code IN ({marks}) AND status = 1 "
        f"AND COALESCE(NULLIF(created_scope, ''), 'main') = 'main' "
        f"AND (customer_id = %s OR EXISTS (SELECT 1 FROM sys_customer_role cr "
        f"WHERE cr.customer_id = %s AND cr.role_id = sys_role.id AND cr.enabled_flag = 1)) "
        f"ORDER BY (customer_id <> %s) DESC, id",
        codes + [customer_id, customer_id, customer_id],
    ) or []
    sources = {}
    for row in rows:
        code = row["role_code"]
        if code not in sources:
            sources[code] = row.get("sub_code") or "main"
    return sources


def _sync_account_roles(conn, user_id, codes, customer_id, old_sub_code=None):
    """按角色归属分组同步：main 角色与子系统角色互不干扰。

    主系统用户表单可能同时勾选 main 角色与子系统管理角色，分别落到各自 sub_code；
    sync_user_roles 只重建指定归属的角色，因此旧归属需显式清理。
    """
    codes = list(dict.fromkeys(codes or []))
    subs = _role_sources(codes, customer_id)
    # ⚖️ 子系统隐私红线 + 归属口径封闭：不在可见来源集内的编码（子系统自建
    # 私有角色等）与 main 归属角色（仅平台运营方可用）都禁止经主系统账号分配；
    # 显式拒绝而非默认归 main 组，防止经 ensure_role_codes 的登记通道绕过绑回。
    denied = [
        code for code in codes
        if code not in subs
        or (subs[code] == "main" and customer_id != PLATFORM_CUSTOMER_ID)
    ]
    if denied:
        raise ValueError(f"包含无权分配的角色：{', '.join(denied)}")
    groups = {}
    for code in codes:
        groups.setdefault(subs.get(code, "main"), []).append(code)
    if "main" not in groups:
        groups["main"] = []
    old_subs = {old_sub_code or "main", "main"}
    old_subs.update(groups)
    for sub in old_subs:
        if sub not in groups:
            conn.execute(
                "DELETE FROM sys_user_role WHERE user_id = %s AND role_id IN "
                "(SELECT id FROM sys_role WHERE sub_code = %s)",
                (user_id, sub),
            )
    for sub, group_codes in groups.items():
        sync_user_roles(conn, user_id, group_codes, customer_id, sub_code=sub)


def _customer_filter(where, args):
    """列表/导出共用：非平台超管只能看本客户账号。"""
    raw = request.args.get("customerId")
    if not is_platform_admin(g.user):
        if raw not in (None, "") and str(raw) != str(_own_customer_id()):
            return "无权查看其他客户的账号"
        where.append("u.customer_id = %s")
        args.append(_own_customer_id())
        return None
    if raw not in (None, ""):
        if not str(raw).isdigit():
            return "customerId 必须是正整数"
        where.append("u.customer_id = %s")
        args.append(int(raw))
    return None


def _resolve_customer_id(raw, current=None):
    """归一化账号归属：仅平台超管可跨客户指定；返回 (customer_id, 错误)。"""
    if raw in (None, ""):
        return (current if current is not None else _own_customer_id()), None
    if not str(raw).isdigit() or int(raw) <= 0:
        return None, "customerId 必须是正整数"
    customer_id = int(raw)
    if not is_platform_admin(g.user) and customer_id != _own_customer_id():
        return None, "无权跨客户分配账号"
    row = db.query("SELECT status FROM sys_customer WHERE id = %s", (customer_id,), one=True)
    if not row:
        return None, "客户不存在"
    if not row["status"]:
        return None, "客户已停用"
    return customer_id, None


PREFERENCES_MAX_BYTES = 16384


@bp.get("/me/preferences")
@require_login
def get_my_preferences():
    """用户级偏好（工作台组件布局等）：本人数据，无需权限码；未自定义返回空对象。"""
    row = db.query(
        "SELECT preferences FROM sys_user_profile WHERE user_id = %s",
        (g.user["id"],), one=True,
    )
    raw = (row or {}).get("preferences")
    if not raw:
        return ok({"preferences": {}})
    try:
        parsed = json.loads(raw)
    except ValueError:
        # 历史脏数据按未自定义处理，读端不因坏 JSON 阻塞
        return ok({"preferences": {}})
    return ok({"preferences": parsed if isinstance(parsed, dict) else {}})


@bp.put("/me/preferences")
@require_login
def save_my_preferences():
    """整体覆盖保存用户级偏好 JSON；上限 16KB，防止偏好数据无限膨胀。"""
    data = request.get_json(silent=True) or {}
    preferences = data.get("preferences")
    if not isinstance(preferences, dict):
        return fail("preferences 必须是对象")
    raw = json.dumps(preferences, ensure_ascii=False, separators=(",", ":"))
    if len(raw.encode("utf-8")) > PREFERENCES_MAX_BYTES:
        return fail("偏好数据过大（上限 16KB）")
    exists = db.query(
        "SELECT id FROM sys_user_profile WHERE user_id = %s", (g.user["id"],), one=True,
    )
    if exists:
        db.execute(
            "UPDATE sys_user_profile SET preferences = %s, updated_at = NOW() WHERE user_id = %s",
            (raw, g.user["id"]),
        )
    else:
        # 无档案行的极端场景：补建最小档案行（display_name 空，由资料页另行维护）
        db.execute(
            "INSERT INTO sys_user_profile (user_id, display_name, enabled_flag, preferences) "
            "VALUES (%s, '', 1, %s)",
            (g.user["id"], raw),
        )
    return ok({"preferences": preferences})


@bp.get("")
@require_login
@require_perm("system:user:list")
@data_scope(owner_field="u.id")
def list_users():
    page, size = page_args()
    where, args = ["1 = 1", g.scope_sql, MAIN_SUB_SCOPE], list(g.scope_params)
    error = _customer_filter(where, args)
    if error:
        return fail(error, 403)
    keyword = like(request.args.get("keyword"))
    if keyword:
        where.append("(u.username LIKE %s OR p.display_name LIKE %s)")
        args.extend([keyword, keyword])
    dept_id = request.args.get("deptId")
    if dept_id and dept_id.isdigit():
        where.append("p.dept_id = %s")
        args.append(int(dept_id))
    role = (request.args.get("role") or "").strip()
    if role in VALID_ROLES:
        where.append("EXISTS (SELECT 1 FROM sys_user_role ur JOIN sys_role r ON r.id = ur.role_id "
                     "WHERE ur.user_id = u.id AND r.role_code = %s)")
        args.append(role)
    enabled = request.args.get("enabled")
    if enabled in ("0", "1"):
        where.append("COALESCE(p.enabled_flag, 1) = %s")
        args.append(int(enabled))
    clause = " AND ".join(where)
    total = db.query(f"SELECT COUNT(*) AS c FROM users u LEFT JOIN sys_user_profile p "
                     f"ON p.user_id = u.id WHERE {clause}", args, one=True)["c"]
    rows = db.query(
        f"{LIST_SQL} WHERE {clause} ORDER BY u.id LIMIT %s OFFSET %s",
        args + [size, (page - 1) * size],
    )
    return ok({"items": [_row(row) for row in rows], "total": total, "page": page, "pageSize": size,
               "pwdPolicy": pwd_policy()})


@bp.post("")
@require_login
@require_perm("system:user:create")
def create_user():
    data = request.get_json(silent=True) or {}
    username = str(data.get("username") or "").strip()
    password = str(data.get("password") or "")
    roles = data.get("roleCodes") or ["user"]
    if not username:
        return fail("用户名不能为空")
    customer_id, error = _resolve_customer_id(data.get("customerId"))
    if error:
        return fail(error, 403 if "无权" in error else 400)
    if not can_assign_dept(g.user, data.get("deptId") or 0):
        return fail("部门不在当前数据范围内", 403)
    if db.query("SELECT id FROM users WHERE username = %s", (username,), one=True):
        return fail("该用户名已被注册")
    error = validate_password(password)
    if error:
        return fail(error)
    conn = get_conn()
    try:
        # 主系统创建的账号归属面固定 main；勾选子系统角色仅授予该系统菜单权限。
        # 「子系统管理账号」由表单显式开关指定，不随角色自动打标。
        conn.execute(
            "INSERT INTO users (username, password_hash, customer_id, sub_code, is_subsystem_admin) "
            "VALUES (%s, %s, %s, 'main', %s)",
            (username, hash_password(password), customer_id,
             1 if data.get("isSubsystemAdmin") else 0),
        )
        user_id = conn.lastrowid
        conn.execute(
            "INSERT INTO sys_user_profile (user_id, display_name, phone, email, dept_id, enabled_flag, "
            "force_pwd_flag, pwd_updated_at) VALUES (%s, %s, %s, %s, %s, %s, %s, NOW())",
            (user_id, str(data.get("displayName") or ""), str(data.get("phone") or ""),
             str(data.get("email") or ""), int(data.get("deptId") or 0),
             1 if data.get("enabled", True) else 0, 1 if data.get("forcePwd") else 0),
        )
        _sync_account_roles(conn, user_id, roles, customer_id)
        sync_user_posts(conn, user_id, data.get("postIds") or [])
        write_password_history(conn, user_id, password)
        conn.commit()
    except ValueError as exc:
        conn.rollback()
        return fail(str(exc))
    except Exception as exc:
        conn.rollback()
        if "Duplicate entry" in str(exc):
            return fail("该用户名已被注册")
        raise
    finally:
        conn.close()
    bump_permission_version()
    return ok({"id": user_id, "username": username, "customerId": customer_id})


@bp.put("/<int:user_id>")
@require_login
@require_perm("system:user:update")
def update_user(user_id):
    data = request.get_json(silent=True) or {}
    row = db.query("SELECT id, username, role, customer_id, sub_code, is_subsystem_admin "
                   "FROM users WHERE id = %s", (user_id,), one=True)
    if not row:
        return fail("用户不存在", 404)
    if not can_access_user(g.user, user_id):
        return fail("无权操作该用户", 403)
    customer_id, error = _resolve_customer_id(data.get("customerId"), row["customer_id"])
    if error:
        return fail(error, 403 if "无权" in error else 400)
    if "deptId" in data and not can_assign_dept(g.user, data.get("deptId") or 0):
        return fail("部门不在当前数据范围内", 403)
    if row["role"] == "admin" and data.get("enabled") is False and g.user["id"] == user_id:
        return fail("不能停用当前登录的超管账号")
    conn = get_conn()
    try:
        if customer_id != row["customer_id"]:
            conn.execute("UPDATE users SET customer_id = %s WHERE id = %s", (customer_id, user_id))
        conn.execute(
            "INSERT INTO sys_user_profile (user_id, display_name, phone, email, dept_id, enabled_flag, "
            "force_pwd_flag) VALUES (%s, %s, %s, %s, %s, %s, %s) "
            "ON DUPLICATE KEY UPDATE display_name = VALUES(display_name), phone = VALUES(phone), "
            "email = VALUES(email), dept_id = VALUES(dept_id), enabled_flag = VALUES(enabled_flag), "
            "force_pwd_flag = VALUES(force_pwd_flag)",
            (user_id, str(data.get("displayName") or ""), str(data.get("phone") or ""),
             str(data.get("email") or ""), int(data.get("deptId") or 0),
             1 if data.get("enabled", True) else 0, 1 if data.get("forcePwd") else 0),
        )
        if "roleCodes" in data:
            if user_id == g.user["id"] and "admin" not in (data.get("roleCodes") or []):
                return fail("不能移除自己的超级管理员角色")
            _sync_account_roles(conn, user_id, data["roleCodes"], customer_id,
                                old_sub_code=row.get("sub_code") or "main")
            # 归属面（sub_code）不随角色变化；管理账号标记仅跟显式开关走。
            if "isSubsystemAdmin" in data:
                conn.execute(
                    "UPDATE users SET is_subsystem_admin = %s WHERE id = %s",
                    (1 if data.get("isSubsystemAdmin") else 0, user_id),
                )
        if "postIds" in data:
            sync_user_posts(conn, user_id, data["postIds"])
        conn.commit()
    except ValueError as exc:
        conn.rollback()
        return fail(str(exc))
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    bump_permission_version()
    return ok({"id": user_id, "customerId": customer_id})


@bp.delete("/<int:user_id>")
@require_login
@require_perm("system:user:delete")
def delete_user(user_id):
    if user_id == g.user["id"]:
        return fail("不能删除当前登录账号")
    row = db.query("SELECT role FROM users WHERE id = %s", (user_id,), one=True)
    if not row:
        return fail("用户不存在", 404)
    if not can_access_user(g.user, user_id):
        return fail("无权操作该用户", 403)
    if row["role"] == "admin":
        return fail("超级管理员账号不可删除")
    conn = get_conn()
    try:
        conn.execute("DELETE FROM users WHERE id = %s", (user_id,))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    bump_permission_version()
    return ok({"id": user_id})


@bp.post("/<int:user_id>/reset-password")
@require_login
@require_perm("system:user:reset-pwd")
def reset_password(user_id):
    data = request.get_json(silent=True) or {}
    password = str(data.get("password") or "")
    if not db.query("SELECT id FROM users WHERE id = %s", (user_id,), one=True):
        return fail("用户不存在", 404)
    if not can_access_user(g.user, user_id):
        return fail("无权操作该用户", 403)
    error = validate_password(password, user_id=user_id)
    if error:
        return fail(error)
    conn = get_conn()
    try:
        conn.execute("UPDATE users SET password_hash = %s WHERE id = %s",
                     (hash_password(password), user_id))
        conn.execute(
            "UPDATE sys_user_profile SET pwd_updated_at = NOW(), failed_attempts = 0, "
            "locked_until = NULL, force_pwd_flag = %s WHERE user_id = %s",
            (1 if data.get("forcePwd") else 0, user_id),
        )
        write_password_history(conn, user_id, password)
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    return ok({"id": user_id})


@bp.get("/template")
@require_login
@require_perm("system:user:import")
def import_template():
    """下载用户导入模板；表头使用语义字段，不暴露数据库列名。"""
    from openpyxl import Workbook
    wb = Workbook()
    ws = wb.active
    ws.title = "用户导入"
    ws.append(["用户名", "显示姓名", "手机号", "邮箱", "部门编码", "角色编码(逗号分隔)",
               "岗位编码(逗号分隔)", "初始密码"])
    ws.append(["zhangsan", "张三", "13800000000", "zhangsan@example.com", "default",
               "user", "", "ChangeMe123"])
    stream = io.BytesIO()
    wb.save(stream)
    stream.seek(0)
    return send_file(stream, mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                     as_attachment=True, download_name="用户导入模板.xlsx")


@bp.post("/import")
@require_login
@require_perm("system:user:import")
def import_users():
    """按行校验、单事务写入；失败返回行号+原因且整体回滚。"""
    from openpyxl import load_workbook
    upload = request.files.get("file")
    if not upload:
        return fail("请选择 Excel 文件")
    try:
        wb = load_workbook(upload.stream, read_only=True, data_only=True)
        ws = wb.active
        rows = list(ws.iter_rows(min_row=2, values_only=True))
    except Exception:
        return fail("Excel 文件解析失败，请确认使用 .xlsx 模板")
    errors, prepared = [], []
    seen = set()
    for index, values in enumerate(rows, start=2):
        if not values or not any(values):
            continue
        cells = [str(v).strip() if v is not None else "" for v in values[:8]]
        username, display, phone, email, dept_code, role_text, post_text, password = cells
        if not username:
            errors.append({"row": index, "reason": "用户名不能为空"})
            continue
        if username in seen:
            errors.append({"row": index, "reason": "文件内用户名重复"})
            continue
        seen.add(username)
        role_codes = [code for code in role_text.split(",") if code] or ["user"]
        invalid = [code for code in role_codes if code not in VALID_ROLES]
        if invalid:
            errors.append({"row": index, "reason": f"角色编码无效：{', '.join(invalid)}"})
            continue
        error = validate_password(password)
        if error:
            errors.append({"row": index, "reason": error})
            continue
        prepared.append((username, display, phone, email, dept_code, role_codes,
                         [code for code in post_text.split(",") if code], password))
    if errors:
        return ok({"success": 0, "failed": errors})
    conn = get_conn()
    failed = []
    customer_id = _own_customer_id()
    try:
        for username, display, phone, email, dept_code, role_codes, post_codes, password in prepared:
            if db.query("SELECT id FROM users WHERE username = %s", (username,), one=True):
                failed.append({"row": 0, "reason": f"用户名已存在：{username}"})
                continue
            dept = conn.execute(
                "SELECT id FROM sys_dept WHERE dept_code = %s AND enabled_flag = 1", (dept_code,)
            ).fetchone()
            if not dept_code or not dept:
                failed.append({"row": 0, "reason": f"部门编码不存在：{dept_code or '空'}"})
                continue
            if not can_assign_dept(g.user, dept["id"]):
                failed.append({"row": 0, "reason": f"部门不在当前数据范围内：{dept_code}"})
                continue
            posts = []
            for code in post_codes:
                post = conn.execute(
                    "SELECT id FROM sys_post WHERE post_code = %s AND enabled_flag = 1", (code,)
                ).fetchone()
                if not post:
                    failed.append({"row": 0, "reason": f"岗位编码不存在：{code}"})
                    break
                posts.append(post["id"])
            if failed:
                continue
            conn.execute("INSERT INTO users (username, password_hash, customer_id) VALUES (%s, %s, %s)",
                         (username, hash_password(password), customer_id))
            user_id = conn.lastrowid
            conn.execute(
                "INSERT INTO sys_user_profile (user_id, display_name, phone, email, dept_id, "
                "force_pwd_flag, pwd_updated_at) VALUES (%s, %s, %s, %s, %s, 1, NOW())",
                (user_id, display, phone, email, dept["id"]),
            )
            sync_user_roles(conn, user_id, role_codes, customer_id)
            if posts:
                sync_user_posts(conn, user_id, posts)
            write_password_history(conn, user_id, password)
        if failed:
            conn.rollback()
        else:
            conn.commit()
    except Exception as exc:
        conn.rollback()
        raise
    finally:
        conn.close()
    if failed:
        return ok({"success": 0, "failed": failed})
    bump_permission_version()
    return ok({"success": len(prepared), "failed": []})


@bp.get("/export")
@require_login
@require_perm("system:user:export")
@data_scope(owner_field="u.id")
def export_users():
    """按当前筛选条件导出，不偷跑全表，并叠加数据范围。"""
    from openpyxl import Workbook
    where, args = ["1 = 1", g.scope_sql, MAIN_SUB_SCOPE], list(g.scope_params)
    error = _customer_filter(where, args)
    if error:
        return fail(error, 403)
    keyword = like(request.args.get("keyword"))
    if keyword:
        where.append("(u.username LIKE %s OR p.display_name LIKE %s)")
        args.extend([keyword, keyword])
    dept_id = request.args.get("deptId")
    if dept_id and dept_id.isdigit():
        where.append("p.dept_id = %s")
        args.append(int(dept_id))
    clause = " AND ".join(where)
    rows = db.query(
        f"{LIST_SQL} WHERE {clause} ORDER BY u.id LIMIT 5000", args
    )
    wb = Workbook()
    ws = wb.active
    ws.title = "用户列表"
    ws.append(["用户名", "显示姓名", "手机号", "邮箱", "部门", "角色编码", "岗位", "状态", "创建时间"])
    for row in rows:
        item = _row(row)
        ws.append([item["username"], item["displayName"], item["phone"], item["email"],
                   item["deptName"], ",".join(item["roleCodes"]), item["postNames"],
                   "启用" if item["enabled"] else "停用", str(item["createdAt"] or "")])
    stream = io.BytesIO()
    wb.save(stream)
    stream.seek(0)
    return send_file(stream, mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                     as_attachment=True, download_name="用户列表.xlsx")
