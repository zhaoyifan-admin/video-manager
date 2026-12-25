"""P2 tvue crud 页面 option 配置文件存储（optionFileBtn / optionFileUrl 后端）。

组件契约（tvue >= 3.9.11-beta.6，es/src/utils/option-file.mjs）：
- 拉取：GET ``optionFileUrl``，响应必须是配置 JSON 对象本体——组件
  ``fetchOptionJson`` 直接 ``response.json()`` 并要求 plain object，
  **不能**包 ``{code,data}`` 信封；无配置时返回 ``{}``（空对象合并为无操作）；
- 上传：POST ``optionFileUploadUrl``，body 为配置 JSON 原文（application/json），
  组件只检查 HTTP 状态，响应可为本项目标准信封。

标识与去重：一个工程内有多个 crud 页面，每个页面用唯一 key 区分
（约定命名 ``<子系统>-<页面语义名>``，如 ``school-student-list``）。
去重两层：``option_key`` 唯一索引保证一页一配置（新上传覆盖旧配置）；
``content_hash``（规范化 JSON 的 SHA-256）相同则跳过写入，避免重复落库。
"""
import hashlib
import json
import re

from flask import Blueprint, jsonify, request

import db
from auth import current_user, require_login
from responses import fail, ok
from core.customer_context import sub_code_from_request
from core.modules.system.support import normalize_sub_code, page_args
from core.security import require_perm

bp = Blueprint("system_option_files", __name__)

#: 标识格式：字母/数字开头，可含字母数字与 . _ - : ，总长 1~64。
KEY_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:-]{0,63}$")

#: 单份配置正文上限（字节）。crud option JSON 通常数 KB，512KB 远超合理范围。
MAX_CONTENT_BYTES = 512 * 1024


def _validate_key(raw):
    """校验页面标识；返回 (key, 错误消息)。"""
    key = str(raw or "").strip()
    if not KEY_RE.fullmatch(key):
        return None, ("无效的配置标识：1~64 字符，字母或数字开头，"
                      "仅可含字母、数字与 . _ - :")
    return key, None


def _resolve_key(req):
    """解析组件契约端点的配置标识。

    优先级：显式 ``?key=`` > 组件登记 ``sys_menu_component.option_key`` >
    约定推导 ``<subCode>-<componentKey>``。解析在单次请求内完成，无额外往返。
    """
    explicit = str(req.args.get("key") or "").strip()
    if explicit:
        return _validate_key(explicit)
    component = str(req.args.get("component") or "").strip()
    if not component:
        return None, "缺少配置标识 key 或组件标识 component"
    sub = normalize_sub_code(req.args.get("subCode") or sub_code_from_request(req))
    row = db.query(
        "SELECT option_key FROM sys_menu_component "
        "WHERE sub_code = %s AND component_key = %s AND path_type = 'MENU'",
        (sub, component), one=True,
    )
    if row and row.get("option_key"):
        return _validate_key(row["option_key"])
    return _validate_key(f"{sub}-{component}")


def _canonical_hash(payload):
    """规范化序列化后取 SHA-256：键序与空白差异不影响去重判定。"""
    canonical = json.dumps(payload, ensure_ascii=False, sort_keys=True,
                           separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def load_option(key):
    """按标识读取配置；无配置或内容损坏时返回空对象（合并为无操作）。"""
    row = db.query(
        "SELECT content FROM sys_option_file WHERE option_key = %s",
        (key,), one=True,
    )
    if not row:
        return {}
    try:
        parsed = json.loads(row["content"])
    except (TypeError, ValueError):
        return {}
    return parsed if isinstance(parsed, dict) else {}


def store_option(key, payload, user_id=0, sub_code="main"):
    """按标识存储配置；内容未变化时跳过写入（去重）。

    返回 (deduped, content_hash)。
    """
    content_hash = _canonical_hash(payload)
    row = db.query(
        "SELECT id, content_hash FROM sys_option_file WHERE option_key = %s",
        (key,), one=True,
    )
    if row and row["content_hash"] == content_hash:
        return True, content_hash
    content = json.dumps(payload, ensure_ascii=False)
    if row:
        db.execute(
            "UPDATE sys_option_file SET content = %s, content_hash = %s, "
            "sub_code = %s, updated_by = %s WHERE id = %s",
            (content, content_hash, sub_code, user_id, row["id"]),
        )
    else:
        db.execute(
            "INSERT INTO sys_option_file "
            "(option_key, sub_code, content_hash, content, updated_by) "
            "VALUES (%s, %s, %s, %s, %s)",
            (key, sub_code, content_hash, content, user_id),
        )
    return False, content_hash


@bp.get("")
@require_login
def fetch_option_file():
    """拉取页面配置：响应为配置 JSON 对象本体（组件契约，无信封）。"""
    key, err = _resolve_key(request)
    if err:
        return fail(err, 400)
    resp = jsonify(load_option(key))
    resp.headers["Cache-Control"] = "no-store"
    return resp


@bp.post("")
@require_login
def upload_option_file():
    """上传页面配置：body 为配置 JSON 原文；按标识覆盖，内容相同去重跳过。"""
    key, err = _resolve_key(request)
    if err:
        return fail(err, 400)
    # 只读一次流且必须缓存：cache=False 会消费流，后续解析将读到空数据
    raw = request.get_data(cache=True) or b""
    if len(raw) > MAX_CONTENT_BYTES:
        return fail("配置文件过大（上限 512KB）", 413)
    try:
        payload = json.loads(raw)
    except (TypeError, ValueError):
        payload = None
    if not isinstance(payload, dict):
        return fail("配置文件内容必须是一个 JSON 对象（{ ... }）", 400)
    user = current_user() or {}
    deduped, content_hash = store_option(
        key, payload,
        user_id=int(user.get("id") or 0),
        sub_code=normalize_sub_code(request.args.get("subCode") or sub_code_from_request(request)),
    )
    return ok({"key": key, "deduped": deduped, "contentHash": content_hash})


# =====================================================================
# 配置文件管理端（主系统「配置文件管理」页面）；组件契约端点不受权限码约束
# （子系统 crud 页面的 optionFileBtn 使用者是普通登录用户）。
# =====================================================================

LIST_COLUMNS = (
    "f.id, f.option_key AS optionKey, f.sub_code AS subCode, "
    "f.content_hash AS contentHash, CHAR_LENGTH(f.content) AS sizeBytes, "
    "f.updated_by, u.username AS updatedByName, f.updated_at AS updatedAt, "
    "c.component_key AS componentKey, c.label AS componentLabel"
)


def _list_filters():
    """构造列表过滤条件；返回 (where 片段列表, 参数列表)。"""
    where, args = [], []
    keyword = str(request.args.get("keyword") or "").strip()
    if keyword:
        where.append("f.option_key LIKE %s")
        args.append(f"%{keyword}%")
    sub = str(request.args.get("subCode") or "").strip()
    if sub:
        where.append("f.sub_code = %s")
        args.append(sub)
    return where, args


@bp.get("/list")
@require_login
@require_perm("system:option:list")
def list_option_files():
    """配置文件分页列表（管理端）。"""
    page, size = page_args()
    where, args = _list_filters()
    cond = (" WHERE " + " AND ".join(where)) if where else ""
    total = db.query(
        f"SELECT COUNT(*) AS c FROM sys_option_file f{cond}", args, one=True,
    )["c"]
    rows = db.query(
        f"SELECT {LIST_COLUMNS} FROM sys_option_file f "
        "LEFT JOIN users u ON u.id = f.updated_by "
        "LEFT JOIN sys_menu_component c ON c.option_key = f.option_key AND c.path_type = 'MENU' "
        f"{cond} ORDER BY f.updated_at DESC LIMIT %s OFFSET %s",
        args + [size, (page - 1) * size],
    )
    return ok({"items": rows or [], "total": total,
               "page": page, "pageSize": size})


@bp.get("/detail")
@require_login
@require_perm("system:option:list")
def option_file_detail():
    """单份配置详情：元数据 + 解析后的 JSON 内容（管理端查看）。"""
    key, err = _validate_key(request.args.get("key"))
    if err:
        return fail(err, 400)
    row = db.query(
        "SELECT f.id, f.option_key AS optionKey, f.sub_code AS subCode, "
        "f.content_hash AS contentHash, CHAR_LENGTH(f.content) AS sizeBytes, "
        "f.updated_by, u.username AS updatedByName, f.updated_at AS updatedAt, "
        "c.component_key AS componentKey, c.label AS componentLabel, "
        "f.content "
        "FROM sys_option_file f LEFT JOIN users u ON u.id = f.updated_by "
        "LEFT JOIN sys_menu_component c ON c.option_key = f.option_key AND c.path_type = 'MENU' "
        "WHERE f.option_key = %s",
        (key,), one=True,
    )
    if not row:
        return fail("配置不存在", 404)
    try:
        content = json.loads(row.pop("content") or "{}")
    except (TypeError, ValueError):
        content = {}
    return ok({**row, "content": content if isinstance(content, dict) else {}})


@bp.put("")
@require_login
@require_perm("system:option:edit")
def update_option_file():
    """管理端编辑配置：body 为配置 JSON 原文；内容相同去重跳过，归属系统保持不变。"""
    key, err = _validate_key(request.args.get("key"))
    if err:
        return fail(err, 400)
    # 只读一次流且必须缓存：cache=False 会消费流，后续解析将读到空数据
    raw = request.get_data(cache=True) or b""
    if len(raw) > MAX_CONTENT_BYTES:
        return fail("配置文件过大（上限 512KB）", 413)
    try:
        payload = json.loads(raw)
    except (TypeError, ValueError):
        payload = None
    if not isinstance(payload, dict):
        return fail("配置文件内容必须是一个 JSON 对象（{ ... }）", 400)
    existing = db.query(
        "SELECT id, sub_code FROM sys_option_file WHERE option_key = %s", (key,), one=True,
    )
    if not existing:
        return fail("配置不存在", 404)
    user = current_user() or {}
    # 编辑不改变归属系统：沿用库内 sub_code，避免管理端误改跨系统配置的归属
    deduped, content_hash = store_option(
        key, payload,
        user_id=int(user.get("id") or 0),
        sub_code=str(existing.get("sub_code") or "main"),
    )
    return ok({"key": key, "deduped": deduped, "contentHash": content_hash})


@bp.delete("")
@require_login
@require_perm("system:option:delete")
def delete_option_file():
    """删除指定标识的配置文件（crud 页面下次拉取将得到空对象）。"""
    key, err = _validate_key(request.args.get("key"))
    if err:
        return fail(err, 400)
    if not db.query("SELECT id FROM sys_option_file WHERE option_key = %s",
                    (key,), one=True):
        return fail("配置不存在", 404)
    db.execute("DELETE FROM sys_option_file WHERE option_key = %s", (key,))
    return ok({"key": key})
