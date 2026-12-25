"""组件标识注册表：按子系统维护菜单「组件标识」下拉的候选项。

sub_code 约定与 sys_menu 一致：main=主系统，其余为 sys_subsystem.sub_code。
严格隔离：options 只返回指定系统的启用项；菜单保存时按该菜单 sub_code 校验。

component_path 是「标识 -> 前端 views 下相对路径」的登记关系，按 path_type 分类：
DIR 为目录（如 system/），MENU 为页面文件（如 system/UserManagePage.vue）。
菜单管理页按菜单类型过滤候选：目录只能选目录标识，菜单只能选页面标识。
平台动态路由构建期用 import.meta.glob 发现文件，运行期按 component_path 解析，
因此新增页面只需在本页登记一次，不再手改 dynamic.ts。
"""
from pathlib import Path

from flask import Blueprint, request

import db
from auth import require_login
from responses import fail, ok
from core.security import require_perm
from .option_files import KEY_RE
from .support import (
    bump_permission_version, get_conn, like, normalize_sub_code, page_args, system_options,
)

bp = Blueprint("system_components", __name__)

# 归属系统 → 前端应用目录；view-paths 接口据此扫描实际 views 结构。
APP_DIRS = {
    "main": "platform",
    # 视频运营管理页面位于主系统 /main/video-mgmt，video 子系统自身无 views 目录。
    "video": "platform",
    "property": "property",
    "school": "school",
}
REPO_ROOT = Path(__file__).resolve().parents[4]
PATH_TYPES = ("DIR", "MENU")


def _normalize_sub(value) -> str:
    """空值归一到 main 后再做系统隔离。"""
    return normalize_sub_code(value)


def _item(row):
    return {
        "id": row["id"],
        "subCode": normalize_sub_code(row["sub_code"]),
        "componentKey": row["component_key"],
        "componentPath": row.get("component_path") or "",
        "pathType": row.get("path_type") or "MENU",
        "optionKey": row.get("option_key") or "",
        "label": row["label"] or row["component_key"],
        "sortNo": row["sort_no"],
        "enabled": bool(row["status"]),
    }


def _subsystems():
    """可选系统列表：主系统 + 已登记子系统。"""
    return system_options()


@bp.get("")
@require_login
@require_perm("system:component:list")
def list_components():
    page, size = page_args()
    sub_code = _normalize_sub(request.args.get("subCode"))
    has_sub = "all" not in (request.args.get("subCode") or "").lower()
    kw = like(request.args.get("keyword"))
    path_kw = like(request.args.get("componentPath"))
    path_type = (request.args.get("pathType") or "").strip().upper()

    where, args = ["1=1"], []
    if has_sub:
        where.append("sub_code = %s")
        args.append(sub_code)
    if path_type in PATH_TYPES:
        where.append("path_type = %s")
        args.append(path_type)
    if path_kw:
        where.append("component_path LIKE %s")
        args.append(path_kw)
    if kw:
        where.append("(component_key LIKE %s OR label LIKE %s OR component_path LIKE %s OR option_key LIKE %s)")
        args.extend([kw, kw, kw, kw])
    clause = " AND ".join(where)

    total = db.query(
        f"SELECT COUNT(*) AS n FROM sys_menu_component WHERE {clause}", args, one=True
    )
    rows = db.query(
        f"SELECT * FROM sys_menu_component WHERE {clause} "
        "ORDER BY sub_code, sort_no, id LIMIT %s OFFSET %s",
        args + [size, (page - 1) * size],
    ) or []
    return ok({
        "items": [_item(row) for row in rows],
        "total": int((total or {}).get("n") or 0),
        "page": page,
        "pageSize": size,
        "subsystems": _subsystems(),
    })


@bp.get("/options")
@require_login
def component_options():
    """按 subCode 返回启用的组件标识，供菜单表单联动；不要求管理权限（菜单编辑者需可见候选）。

    pathType 可选：传 DIR 只返回目录标识，传 MENU 只返回页面标识，不传则返回全部。
    菜单管理页按菜单类型传入，避免目录菜单误选页面组件。
    """
    sub_code = _normalize_sub(request.args.get("subCode"))
    path_type = (request.args.get("pathType") or "").strip().upper()
    params = [sub_code]
    sql = ("SELECT component_key, label, component_path, path_type FROM sys_menu_component "
           "WHERE sub_code = %s AND status = 1")
    if path_type in PATH_TYPES:
        sql += " AND path_type = %s"
        params.append(path_type)
    sql += " ORDER BY sort_no, id"
    rows = db.query(sql, tuple(params)) or []
    return ok({
        "items": [
            {
                "value": row["component_key"],
                "label": row["label"] or row["component_key"],
                "path": row.get("component_path") or "",
                "pathType": row.get("path_type") or "MENU",
            }
            for row in rows
        ],
        "subCode": sub_code,
        "pathType": path_type,
    })


@bp.get("/view-paths")
@require_login
@require_perm("system:component:list")
def component_view_paths():
    """扫描所属系统前端 views 下的真实目录与 .vue 文件，供组件标识管理页按目录树选择。

    pathType=DIR 返回目录（相对路径以 / 结尾），pathType=MENU 返回 .vue 文件。
    仅登记用途；动态路由仍用 import.meta.glob 在构建期发现文件，本接口不参与运行期 import。
    """
    sub_code = _normalize_sub(request.args.get("subCode"))
    path_type = (request.args.get("pathType") or "").strip().upper()
    if path_type not in PATH_TYPES:
        return fail("路径类型须为 DIR 或 MENU")
    app = APP_DIRS.get(sub_code)
    if not app:
        return fail("未知归属系统")
    views = REPO_ROOT / "apps" / app / "src" / "views"
    if not views.is_dir():
        return fail("未找到该系统的 views 目录", 404)

    dirs = set()
    files = []
    for path in views.rglob("*.vue"):
        rel = path.relative_to(views).as_posix()
        # 错误页与占位页不参与业务菜单登记，与构建期 import.meta.glob 的排除口径一致。
        if rel.startswith("error/") or rel.endswith("SystemPlaceholder.vue"):
            continue
        files.append(rel)
        for parent in path.relative_to(views).parents:
            if str(parent) != ".":
                dirs.add(f"{parent.as_posix()}/")

    if path_type == "DIR":
        items = [{"value": value, "label": value} for value in sorted(dirs)]
    else:
        items = [{"value": value, "label": value} for value in sorted(files)]
    return ok({"items": items, "subCode": sub_code, "pathType": path_type})


def _payload(data, existing=None):
    old = existing or {}
    sub_code = _normalize_sub(
        data.get("subCode", old.get("sub_code", ""))
    )
    key = str(data.get("componentKey") or old.get("component_key") or "").strip()
    label = str(data.get("label") or old.get("label") or "").strip()
    if not key:
        return None, "组件标识不能为空"
    if len(key) > 64 or not all(c.isalnum() or c in "_-" for c in key):
        return None, "组件标识只能包含字母、数字、下划线和短横线（≤64 字符）"
    if not label:
        label = key
    path_type = str(data.get("pathType") or old.get("path_type") or "MENU").strip().upper()
    if path_type not in PATH_TYPES:
        return None, "路径类型须为目录或页面"
    option_key = (
        str(data.get("optionKey") or "").strip()
        if "optionKey" in data
        else str(old.get("option_key") or "").strip()
    )
    if path_type == "DIR" and option_key:
        return None, "目录类型不能设置页面配置标识"
    if option_key and not KEY_RE.fullmatch(option_key):
        return None, ("页面配置标识：1~64 字符，字母或数字开头，"
                      "仅可含字母、数字与 . _ - :")
    path = str(data.get("componentPath") or old.get("component_path") or "").strip()
    path = path.replace("\\", "/").lstrip("/")
    if path.startswith("src/views/"):
        path = path[len("src/views/"):]
    if len(path) > 255 or (path and ".." in path
                           or not all((c.isalnum() or c in "_-/.") for c in path)):
        return None, "组件路径只能包含字母、数字、下划线、短横线、斜杠和点号（≤255 字符）"
    if path_type == "MENU":
        if not path.endswith(".vue"):
            return None, "页面类型的组件路径须为 views 下的 .vue 文件，例如 system/UserManagePage.vue"
    elif path.endswith(".vue"):
        return None, "目录类型的组件路径不能是 .vue 文件，例如 system/"
    elif path and not path.endswith("/"):
        path += "/"
    try:
        sort_no = int(data.get("sortNo", old.get("sort_no", 0)) or 0)
    except (TypeError, ValueError):
        return None, "排序必须是数字"
    return {
        "sub_code": sub_code,
        "component_key": key,
        "component_path": path,
        "path_type": path_type,
        "option_key": option_key or None,
        "label": label[:100],
        "sort_no": sort_no,
        "status": 1 if data.get("enabled", old.get("status", 1)) else 0,
    }, None


@bp.post("")
@require_login
@require_perm("system:component:create")
def create_component():
    body = request.get_json(silent=True) or {}
    payload, error = _payload(body)
    if error:
        return fail(error)
    if db.query(
        "SELECT id FROM sys_menu_component WHERE sub_code = %s AND component_key = %s",
        (payload["sub_code"], payload["component_key"]), one=True,
    ):
        return fail("该系统中已存在相同组件标识")
    conn = get_conn()
    try:
        cols = ", ".join(payload)
        marks = ", ".join(["%s"] * len(payload))
        conn.execute(
            f"INSERT INTO sys_menu_component ({cols}) VALUES ({marks})",
            tuple(payload.values()),
        )
        new_id = conn.lastrowid
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    bump_permission_version()
    return ok({"id": new_id})


@bp.put("/<int:component_id>")
@require_login
@require_perm("system:component:update")
def update_component(component_id):
    existing = db.query(
        "SELECT * FROM sys_menu_component WHERE id = %s", (component_id,), one=True
    )
    if not existing:
        return fail("组件标识不存在", 404)
    body = request.get_json(silent=True) or {}
    payload, error = _payload(body, existing)
    if error:
        return fail(error)
    if db.query(
        "SELECT id FROM sys_menu_component WHERE sub_code = %s AND component_key = %s AND id <> %s",
        (payload["sub_code"], payload["component_key"], component_id), one=True,
    ):
        return fail("该系统中已存在相同组件标识")
    old_key = str(existing.get("option_key") or "").strip()
    new_key = str(payload.get("option_key") or "").strip()
    # 配置标识变更时同步正文归属：目标 key 已有配置则拒绝，避免覆盖既有配置
    if old_key != new_key and old_key and new_key:
        if db.query("SELECT id FROM sys_option_file WHERE option_key = %s", (new_key,), one=True):
            return fail("目标页面配置标识已存在配置文件，请先处理冲突", 400)
    conn = get_conn()
    try:
        sets = ", ".join(f"{key} = %s" for key in payload)
        conn.execute(
            f"UPDATE sys_menu_component SET {sets} WHERE id = %s",
            tuple(payload.values()) + (component_id,),
        )
        if old_key != new_key and old_key and new_key:
            conn.execute(
                "UPDATE sys_option_file SET option_key = %s WHERE option_key = %s",
                (new_key, old_key),
            )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    bump_permission_version()
    return ok({"id": component_id})


@bp.delete("/<int:component_id>")
@require_login
@require_perm("system:component:delete")
def delete_component(component_id):
    if not db.query(
        "SELECT id FROM sys_menu_component WHERE id = %s", (component_id,), one=True
    ):
        return fail("组件标识不存在", 404)
    conn = get_conn()
    try:
        conn.execute("DELETE FROM sys_menu_component WHERE id = %s", (component_id,))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    bump_permission_version()
    return ok({"id": component_id})
