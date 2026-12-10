"""子系统管理：系统切换器（Launchpad）的唯一数据源。

管理列表需要 system:subsystem:* 权限；启用列表只要求登录，
因为每个进入控制台的用户都需要看到可切换的系统。
"""
from flask import Blueprint, request

import db
from auth import current_user, require_login
from responses import fail, ok
from core import captcha_config, customer_context, i18n_store
from core.security import require_perm
from .support import bump_permission_version, get_conn, page_args

bp = Blueprint("system_subsystems", __name__)

GROUPS = ("接入系统", "规划中")
DEFAULT_ICON = "settings"
DEFAULT_ACCENT = "#7c5cff"
DEFAULT_ACCENT2 = "#38bdf8"

COLUMNS = (
    "sub_code", "sub_name", "short_name", "description", "sub_path",
    "icon_key", "accent", "accent2", "group_name", "badge",
    "sort_no", "enabled_flag", "captcha_type",
)


def _i18n_maps(rows):
    """名称/简称的译文映射（sys_i18n_<lang>_other，module=subsystem）。

    与菜单 title 译文同一机制：中文源存业务表，译文按语言分表，
    ref_id = sys_subsystem.id，field = name / shortName。
    """
    ids = [row["id"] for row in rows]
    if not ids:
        return {}
    name_map = i18n_store.load_map("other", ids, "name", sub_module="subsystem")
    short_map = i18n_store.load_map("other", ids, "shortName", sub_module="subsystem")
    return {
        row["id"]: {
            "name": name_map.get(row["id"], {}),
            "shortName": short_map.get(row["id"], {}),
        }
        for row in rows
    }


def _subsystem(row, user=None, i18n=None):
    return {
        "id": row["id"],
        "code": row["sub_code"],
        "name": row["sub_name"],
        "shortName": row.get("short_name") or "",
        "i18n": i18n or {},
        "description": row.get("description") or "",
        "path": row.get("sub_path") or "",
        "icon": row.get("icon_key") or DEFAULT_ICON,
        "accent": row.get("accent") or DEFAULT_ACCENT,
        "accent2": row.get("accent2") or DEFAULT_ACCENT2,
        "enabled": bool(row["enabled_flag"]),
        "group": row.get("group_name") or GROUPS[0],
        "badge": row.get("badge") or "",
        "sortNo": row.get("sort_no") or 0,
        "captchaType": captcha_config.normalize_type(row.get("captcha_type")),
        # 当前登录客户是否已订阅该子系统：平台方恒 true，客户按订阅表判定。
        # 与客户订阅接口的 subscribed 同义，便于前端统一 SubsystemItem 类型。
        "subscribed": customer_context.has_subscription(user, row["sub_code"]),
    }


def _payload(data, existing=None):
    """合并表单与旧值，返回入库字段；校验失败返回 (None, 错误信息)。"""
    old = existing or {}
    code = str(data.get("code") or old.get("sub_code") or "").strip()
    name = str(data.get("name") or old.get("sub_name") or "").strip()
    if not code or not name:
        return None, "子系统编码与名称不能为空"
    path = str(data.get("path") or old.get("sub_path") or "").strip()
    enabled = 1 if data.get("enabled", old.get("enabled_flag", 1)) else 0
    if enabled and not path:
        return None, "启用的子系统必须填写跳转地址"
    group = str(data.get("group") or old.get("group_name") or GROUPS[0]).strip()
    if group not in GROUPS:
        return None, f"分组只能是：{' / '.join(GROUPS)}"
    try:
        sort_no = int(data.get("sortNo", old.get("sort_no", 0)) or 0)
    except (TypeError, ValueError):
        return None, "排序必须是数字"
    captcha_type_raw = str(
        data.get("captchaType", old.get("captcha_type") or captcha_config.DEFAULT_TYPE) or ""
    ).strip()
    if captcha_type_raw not in captcha_config.VALID_TYPES:
        return None, "验证码题型只能是文字点选或滑块拼图"
    return {
        "sub_code": code,
        "sub_name": name,
        "short_name": str(data.get("shortName") or old.get("short_name") or "").strip(),
        "description": str(data.get("description") or old.get("description") or "").strip(),
        "sub_path": path,
        "icon_key": str(data.get("icon") or old.get("icon_key") or DEFAULT_ICON).strip(),
        "accent": str(data.get("accent") or old.get("accent") or DEFAULT_ACCENT).strip(),
        "accent2": str(data.get("accent2") or old.get("accent2") or DEFAULT_ACCENT2).strip(),
        "group_name": group,
        "badge": str(data.get("badge") or old.get("badge") or "").strip(),
        "sort_no": sort_no,
        "enabled_flag": enabled,
        "captcha_type": captcha_type_raw,
    }, None


@bp.get("/active")
@require_login
def active_subsystems():
    """切换系统卡片：客户按订阅 + 该系统的菜单权限过滤；平台运营方看全部。

    平台客户（id=1）豁免订阅过滤，由 customer_context.active_subsystem_codes
    对其放行全部启用子系统（主系统卡片由前端内置，不在此列表）。
    """
    user = current_user()
    codes = customer_context.active_subsystem_codes(user)
    if not codes:
        return ok({"items": []})
    marks = ",".join(["%s"] * len(codes))
    rows = db.query(
        f"SELECT * FROM sys_subsystem WHERE sub_code IN ({marks}) "
        "ORDER BY sort_no, id", tuple(codes),
    )
    i18n_maps = _i18n_maps(rows)
    return ok({"items": [_subsystem(row, user, i18n_maps.get(row["id"])) for row in rows]})


@bp.get("")
@require_login
@require_perm("system:subsystem:list")
def list_subsystems():
    page, size = page_args()
    keyword = (request.args.get("keyword") or "").strip()
    where = "WHERE (s.sub_code LIKE %s OR s.sub_name LIKE %s)" if keyword else ""
    args = [f"%{keyword}%", f"%{keyword}%"] if keyword else []
    total = db.query(
        f"SELECT COUNT(*) c FROM sys_subsystem s {where}", args, one=True
    )["c"]
    rows = db.query(
        f"SELECT s.* FROM sys_subsystem s {where} ORDER BY s.sort_no, s.id LIMIT %s OFFSET %s",
        args + [size, (page - 1) * size],
    )
    user = current_user()
    i18n_maps = _i18n_maps(rows)
    return ok({"items": [_subsystem(row, user, i18n_maps.get(row["id"])) for row in rows],
               "total": total, "page": page, "pageSize": size})


@bp.post("")
@require_login
@require_perm("system:subsystem:create")
def create_subsystem():
    body = request.get_json(silent=True) or {}
    values, error = _payload(body)
    if error:
        return fail(error)
    if db.query("SELECT id FROM sys_subsystem WHERE sub_code = %s", (values["sub_code"],), one=True):
        return fail("子系统编码已存在")
    conn = get_conn()
    try:
        conn.execute(
            "INSERT INTO sys_subsystem (" + ", ".join(COLUMNS) + ") VALUES ("
            + ", ".join(["%s"] * len(COLUMNS)) + ")",
            tuple(values[column] for column in COLUMNS),
        )
        subsystem_id = conn.lastrowid
        _save_i18n(conn, subsystem_id, body.get("i18n"))
        bump_permission_version(conn)
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    return ok({"id": subsystem_id})


@bp.put("/<int:subsystem_id>")
@require_login
@require_perm("system:subsystem:update")
def update_subsystem(subsystem_id):
    existing = db.query("SELECT * FROM sys_subsystem WHERE id = %s", (subsystem_id,), one=True)
    if not existing:
        return fail("子系统不存在", 404)
    body = request.get_json(silent=True) or {}
    values, error = _payload(body, existing)
    if error:
        return fail(error)
    if db.query(
        "SELECT id FROM sys_subsystem WHERE sub_code = %s AND id <> %s",
        (values["sub_code"], subsystem_id), one=True,
    ):
        return fail("子系统编码已存在")
    conn = get_conn()
    try:
        conn.execute(
            "UPDATE sys_subsystem SET " + ", ".join(f"{column} = %s" for column in COLUMNS)
            + " WHERE id = %s",
            tuple(values[column] for column in COLUMNS) + (subsystem_id,),
        )
        if "i18n" in body:
            _save_i18n(conn, subsystem_id, body.get("i18n"))
        bump_permission_version(conn)
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    return ok({"id": subsystem_id})


def _save_i18n(conn, subsystem_id, i18n):
    """写入名称/简称译文；空文本表示删除该条译文（与菜单 title 词条同口径）。"""
    i18n = i18n or {}
    if "name" in i18n:
        i18n_store.save_map(conn, "other", subsystem_id, "name", i18n.get("name"),
                            sub_module="subsystem")
    if "shortName" in i18n:
        i18n_store.save_map(conn, "other", subsystem_id, "shortName", i18n.get("shortName"),
                            sub_module="subsystem")


@bp.delete("/<int:subsystem_id>")
@require_login
@require_perm("system:subsystem:delete")
def delete_subsystem(subsystem_id):
    if not db.query("SELECT id FROM sys_subsystem WHERE id = %s", (subsystem_id,), one=True):
        return fail("子系统不存在", 404)
    conn = get_conn()
    try:
        conn.execute("DELETE FROM sys_subsystem WHERE id = %s", (subsystem_id,))
        i18n_store.delete_refs(conn, "other", [subsystem_id], sub_module="subsystem")
        bump_permission_version(conn)
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    return ok({"id": subsystem_id})
