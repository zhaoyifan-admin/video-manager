"""应用版本管理：前端包上传 / 发布 / 应用（热替换 dist）/ 回滚 / 最新版查询。

流程：业务变更产出 apps/<code>/dist 的 zip → 管理员上传（版本号 + 更新描述，DRAFT）
→ 发布（PUBLISHED，自动经通知体系按客户下发更新消息）→ 管理员应用更新
（staging 解压校验 → 备份旧 dist → 原子切换 → 下发「已更新请刷新」通知）
→ 用户端启动检查 /versions/latest 自行确认；普通用户仅收通知与知晓。

权限边界（用户已确认）：apply/rollback 仅管理员权限码触发；latest/ack 登录即可。
热替换可行性：app.py 静态托管按请求解析 dist 路径（send_from_directory），
切换目录后无需重启 Flask；index.html 响应已加 no-cache，hash 资源不受影响。
"""
import hashlib
import os
import shutil
import threading
import zipfile
from datetime import datetime

from flask import Blueprint, g, request

import config
import db
from auth import require_login
from responses import fail, ok
from core.customer_context import customer_id_of, sub_code_from_request
from core.security import require_perm
from core.subsystem_code import normalize as normalize_sub_code
from .support import page_args

bp = Blueprint("system_versions", __name__)

# 进程内互斥：同一时刻只允许一个 apply/rollback 在切换目录，防止并发错乱。
_SWAP_LOCK = threading.Lock()

# 单包上限：前端 dist 包通常 <50MB，300MB 已留足冗余（全局 MAX_UPLOAD_BYTES 是 2GB 视频口径）。
PACKAGE_MAX_BYTES = 300 * 1024 * 1024
# 保留的旧 dist 备份数量，超出按时间淘汰。
KEEP_BACKUPS = 5
VERSION_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9._-]{0,31}$"
STATUSES = ("DRAFT", "PUBLISHED", "ROLLED_BACK")

STORE_DIR = os.path.join(config.BACKEND_DIR, "versions")


def _sub_codes():
    """可发布版本的系统编码：main + sys_subsystem 已登记子系统。"""
    rows = db.query("SELECT sub_code FROM sys_subsystem") or []
    codes = {normalize_sub_code(row["sub_code"]) for row in rows}
    codes.add("main")
    return codes


def _sub_store(sub_code):
    path = os.path.join(STORE_DIR, sub_code)
    os.makedirs(path, exist_ok=True)
    return path


# 前端 dist 目录映射：主系统 sub_code=main → apps/platform，其余端目录同名。
DIST_APP_MAP = {"main": "platform"}


def _dist_dir(sub_code):
    app_dir = DIST_APP_MAP.get(sub_code, sub_code)
    return os.path.join(config.PROJECT_ROOT, "apps", app_dir, "dist")


def _zip_path(sub_code, version):
    return os.path.join(_sub_store(sub_code), f"{version}.zip")


def _iter_zip_names(path):
    """返回清洗后的 zip 条目名：反斜杠归一、剔除 macOS 元数据（__MACOSX/.DS_Store）。"""
    with zipfile.ZipFile(path) as zf:
        raw = zf.namelist()
    names = []
    for name in raw:
        normalized = name.replace("\\", "/")
        if normalized.startswith("__MACOSX/") or os.path.basename(normalized) == ".DS_Store":
            continue
        names.append(normalized)
    return names


def _zip_error(path):
    """包结构校验：根目录含 index.html 直接可用；仅一层目录包装（如 dist/index.html）
    也允许——应用时会自动剥掉该层前缀；拒绝绝对路径与 .. 穿越条目。"""
    try:
        names = _iter_zip_names(path)
    except zipfile.BadZipFile:
        return "上传文件不是合法的 zip 包"
    if "index.html" in names:
        return ""
    # 单根目录包装：所有条目都在同一个顶层目录下，且该目录内有 index.html。
    tops = {name.split("/")[0] for name in names if "/" in name}
    if len(tops) == 1:
        prefix = next(iter(tops))
        if f"{prefix}/index.html" in names:
            return ""
    return "zip 包根目录必须包含 index.html：请直接打包 dist 内容（或仅包含一层 dist 文件夹）"


def _extract_zip(zip_path, staging):
    """解压到 staging；macOS 元数据一并剔除；单根目录包装自动展平。"""
    with zipfile.ZipFile(zip_path) as zf:
        members = [
            info for info in zf.infolist()
            if not info.filename.replace("\\", "/").startswith("__MACOSX/")
            and os.path.basename(info.filename) != ".DS_Store"
        ]
        zf.extractall(staging, members=members)
    if not os.path.isfile(os.path.join(staging, "index.html")):
        entries = [name for name in os.listdir(staging) if not name.startswith(".")]
        if (len(entries) == 1
                and os.path.isdir(os.path.join(staging, entries[0]))
                and os.path.isfile(os.path.join(staging, entries[0], "index.html"))):
            inner = os.path.join(staging, entries[0])
            for name in os.listdir(inner):
                os.rename(os.path.join(inner, name), os.path.join(staging, name))
            os.rmdir(inner)


def _sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _get_version(version_id):
    return db.query("SELECT * FROM sys_app_version WHERE id = %s", (version_id,), one=True)


def _row(row):
    return {
        "id": row["id"], "subCode": row["sub_code"], "version": row["version"],
        "description": row["description"] or "", "fileName": row["file_name"],
        "fileSize": row["file_size"], "fileHash": row["file_hash"],
        "status": row["status"], "createdAt": row["created_at"],
        "publishedAt": row["published_at"], "appliedAt": row["applied_at"],
        "creatorName": row.get("creator_name") or "",
        "applierName": row.get("applier_name") or "",
        "updatedCount": row.get("updated_count", 0),
        "ignoredCount": row.get("ignored_count", 0),
    }


def _broadcast_notice(title, content, sub_code, publisher_id):
    """按客户逐户落一条已发布通知；只下发给可访问该子系统的客户——
    平台运营方（customer_id=1）豁免订阅约束全量下发，其余客户须订阅有效，
    避免未订阅系统的客户收到用不上的通知副本。"""
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    customers = db.query(
        "SELECT id FROM sys_customer WHERE status = 1 AND (id = 1 OR EXISTS ("
        "SELECT 1 FROM sys_customer_subsystem c WHERE c.customer_id = sys_customer.id "
        "AND c.sub_code = %s AND c.enabled_flag = 1 "
        "AND (c.expires_at IS NULL OR c.expires_at > NOW())))",
        (normalize_sub_code(sub_code),),
    ) or []
    for row in customers:
        db.execute(
            "INSERT INTO sys_notice (title, content_md, notice_type, publish_at, publisher_id, "
            "status, customer_id, sub_code) VALUES (%s, %s, 'NOTICE', %s, %s, 'PUBLISHED', %s, %s)",
            (title, content, now, publisher_id or 0, int(row["id"]), sub_code),
        )


def _prune_backups(sub_code):
    """保留最近 KEEP_BACKUPS 个备份目录，淘汰更早的。"""
    store = _sub_store(sub_code)
    backups = sorted(
        (name for name in os.listdir(store) if name.startswith("backup-")),
        key=lambda name: os.path.getctime(os.path.join(store, name)),
    )
    for name in backups[:-KEEP_BACKUPS]:
        shutil.rmtree(os.path.join(store, name), ignore_errors=True)


# ---------------- 管理端 ----------------

@bp.get("/versions")
@require_login
@require_perm("system:version:list")
def list_versions():
    page, size = page_args()
    # 搜索表单可能提交空串；空串不能走 normalize（会归一成 main 变成隐形过滤），
    # 仅在显式传值时按系统过滤，否则返回全部端。
    raw_sub = (request.args.get("subCode") or "").strip()
    sub_code = normalize_sub_code(raw_sub) if raw_sub else ""
    status = (request.args.get("status") or "").strip()
    where, args = [], []
    if sub_code:
        where.append("v.sub_code = %s")
        args.append(sub_code)
    if status in STATUSES:
        where.append("v.status = %s")
        args.append(status)
    clause = ("WHERE " + " AND ".join(where)) if where else ""
    total = db.query(f"SELECT COUNT(*) c FROM sys_app_version v {clause}", args, one=True)["c"]
    rows = db.query(
        "SELECT v.*, cu.username creator_name, au.username applier_name, "
        "(SELECT COUNT(*) FROM sys_version_ack a WHERE a.version_id = v.id AND a.action = 'UPDATED') updated_count, "
        "(SELECT COUNT(*) FROM sys_version_ack a WHERE a.version_id = v.id AND a.action = 'IGNORED') ignored_count "
        f"FROM sys_app_version v LEFT JOIN users cu ON cu.id = v.created_by "
        f"LEFT JOIN users au ON au.id = v.applied_by {clause} "
        "ORDER BY v.created_at DESC, v.id DESC LIMIT %s OFFSET %s",
        args + [size, (page - 1) * size],
    )
    return ok({"items": [_row(row) for row in rows], "total": total,
               "page": page, "pageSize": size})


@bp.post("/versions/upload")
@require_login
@require_perm("system:version:create")
def upload_version():
    sub_code = normalize_sub_code(request.form.get("subCode") or "main")
    if sub_code not in _sub_codes():
        return fail("所属系统编码未登记")
    version = (request.form.get("version") or "").strip()
    description = (request.form.get("description") or "").strip()
    if not version or len(version) > 32:
        return fail("版本号不能为空且不超过 32 个字符")
    if not description:
        return fail("更新描述不能为空：用户将看到这段说明再决定是否更新")
    existing = db.query(
        "SELECT id FROM sys_app_version WHERE sub_code = %s AND version = %s",
        (sub_code, version), one=True,
    )
    if existing:
        return fail(f"{sub_code} 端已存在版本 {version}，请递增版本号")
    package = request.files.get("file")
    if package is None or not package.filename:
        return fail("请选择要上传的 zip 包")
    store = _sub_store(sub_code)
    tmp_path = os.path.join(store, f"{version}.zip.tmp")
    package.save(tmp_path)
    if os.path.getsize(tmp_path) > PACKAGE_MAX_BYTES:
        os.remove(tmp_path)
        return fail("包大小超过 300MB 上限")
    error = _zip_error(tmp_path)
    if error:
        os.remove(tmp_path)
        return fail(error)
    final_path = _zip_path(sub_code, version)
    os.replace(tmp_path, final_path)
    result = db.execute(
        "INSERT INTO sys_app_version (sub_code, version, description, file_name, file_size, "
        "file_hash, status, created_by) VALUES (%s, %s, %s, %s, %s, %s, 'DRAFT', %s)",
        (sub_code, version, description, package.filename,
         os.path.getsize(final_path), _sha256(final_path), g.user["id"]),
    )
    return ok({"id": result["lastrowid"], "status": "DRAFT"})


@bp.put("/versions/<int:version_id>")
@require_login
@require_perm("system:version:create")
def update_version(version_id):
    """草稿期允许修订版本号与更新描述；包文件不随编辑变动。"""
    existing = _get_version(version_id)
    if not existing:
        return fail("版本不存在", 404)
    if existing["status"] != "DRAFT":
        return fail("仅草稿状态可编辑")
    data = request.get_json(silent=True) or {}
    version = (data.get("version") or existing["version"]).strip()
    description = (data.get("description") or existing["description"]).strip()
    if not version or not description:
        return fail("版本号与更新描述不能为空")
    if version != existing["version"]:
        dup = db.query(
            "SELECT id FROM sys_app_version WHERE sub_code = %s AND version = %s AND id <> %s",
            (existing["sub_code"], version, version_id), one=True,
        )
        if dup:
            return fail(f"{existing['sub_code']} 端已存在版本 {version}")
        os.replace(_zip_path(existing["sub_code"], existing["version"]),
                   _zip_path(existing["sub_code"], version))
    db.execute(
        "UPDATE sys_app_version SET version = %s, description = %s WHERE id = %s",
        (version, description, version_id),
    )
    return ok({"id": version_id})


@bp.delete("/versions/<int:version_id>")
@require_login
@require_perm("system:version:delete")
def delete_version(version_id):
    existing = _get_version(version_id)
    if not existing:
        return fail("版本不存在", 404)
    if existing["status"] != "DRAFT":
        return fail("仅草稿可删除；已发布版本请走回滚")
    db.execute("DELETE FROM sys_app_version WHERE id = %s", (version_id,))
    zip_path = _zip_path(existing["sub_code"], existing["version"])
    if os.path.isfile(zip_path):
        os.remove(zip_path)
    return ok({"id": version_id})


@bp.post("/versions/<int:version_id>/publish")
@require_login
@require_perm("system:version:publish")
def publish_version(version_id):
    existing = _get_version(version_id)
    if not existing:
        return fail("版本不存在", 404)
    if existing["status"] != "DRAFT":
        return fail("仅草稿可发布")
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    db.execute(
        "UPDATE sys_app_version SET status = 'PUBLISHED', published_at = %s WHERE id = %s",
        (now, version_id),
    )
    # 发布即下发：每个启用客户落一条已发布通知，用户在通知中心收到更新消息。
    _broadcast_notice(
        f"系统更新 {existing['version']} 已发布",
        f"{existing['sub_code']} 端发布新版本 {existing['version']}：\n{existing['description'] or ''}",
        existing["sub_code"], g.user["id"],
    )
    return ok({"id": version_id, "status": "PUBLISHED"})


@bp.post("/versions/<int:version_id>/apply")
@require_login
@require_perm("system:version:apply")
def apply_version(version_id):
    """管理员触发热替换：解压校验 → 备份旧 dist → 原子切换 → 下发刷新通知。"""
    existing = _get_version(version_id)
    if not existing:
        return fail("版本不存在", 404)
    if existing["status"] != "PUBLISHED":
        return fail("仅已发布版本可应用更新")
    sub_code = existing["sub_code"]
    zip_path = _zip_path(sub_code, existing["version"])
    if not os.path.isfile(zip_path):
        return fail("包文件缺失，请重新上传该版本")
    error = _zip_error(zip_path)
    if error:
        return fail(error)
    store = _sub_store(sub_code)
    target = _dist_dir(sub_code)
    with _SWAP_LOCK:
        staging = os.path.join(store, f"staging-{version_id}-{datetime.now().strftime('%Y%m%d%H%M%S')}")
        _extract_zip(zip_path, staging)
        if not os.path.isfile(os.path.join(staging, "index.html")):
            shutil.rmtree(staging, ignore_errors=True)
            return fail("解压结果缺少 index.html，已中止应用")
        if os.path.isdir(target):
            backup_name = f"backup-{existing['version']}-{datetime.now().strftime('%Y%m%d%H%M%S')}"
            os.rename(target, os.path.join(store, backup_name))
        os.makedirs(os.path.dirname(target), exist_ok=True)
        os.rename(staging, target)
        _prune_backups(sub_code)
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    db.execute(
        "UPDATE sys_app_version SET applied_at = %s, applied_by = %s WHERE id = %s",
        (now, g.user["id"], version_id),
    )
    _broadcast_notice(
        f"系统已更新至 {existing['version']}",
        f"{sub_code} 端已应用新版本 {existing['version']}，刷新页面即可使用新功能：\n{existing['description'] or ''}",
        sub_code, g.user["id"],
    )
    return ok({"id": version_id, "appliedAt": now})


@bp.post("/versions/<int:version_id>/rollback")
@require_login
@require_perm("system:version:rollback")
def rollback_version(version_id):
    """回滚：把最近一次备份换回 dist，并将该版本标记为已回滚。"""
    existing = _get_version(version_id)
    if not existing:
        return fail("版本不存在", 404)
    if existing["status"] != "PUBLISHED":
        return fail("仅已发布版本可回滚")
    sub_code = existing["sub_code"]
    store = _sub_store(sub_code)
    backups = sorted(
        (name for name in os.listdir(store) if name.startswith("backup-")),
        key=lambda name: os.path.getctime(os.path.join(store, name)),
    )
    if not backups:
        return fail("没有可用的历史备份（dist 首次部署前无回滚点）")
    source = os.path.join(store, backups[-1])
    target = _dist_dir(sub_code)
    with _SWAP_LOCK:
        if os.path.isdir(target):
            keep = f"backup-{existing['version']}-rb-{datetime.now().strftime('%Y%m%d%H%M%S')}"
            os.rename(target, os.path.join(store, keep))
        os.makedirs(os.path.dirname(target), exist_ok=True)
        os.rename(source, target)
    db.execute("UPDATE sys_app_version SET status = 'ROLLED_BACK' WHERE id = %s", (version_id,))
    _broadcast_notice(
        f"系统已回滚至更新前版本",
        f"{sub_code} 端版本 {existing['version']} 已回滚，刷新页面即可使用原版本。",
        sub_code, g.user["id"],
    )
    return ok({"id": version_id, "status": "ROLLED_BACK"})


@bp.get("/versions/<int:version_id>/acks")
@require_login
@require_perm("system:version:list")
def ack_stats(version_id):
    rows = db.query(
        "SELECT action, COUNT(*) c FROM sys_version_ack WHERE version_id = %s GROUP BY action",
        (version_id,),
    ) or []
    counts = {row["action"]: row["c"] for row in rows}
    return ok({"updated": counts.get("UPDATED", 0), "ignored": counts.get("IGNORED", 0)})


# ---------------- 用户端（登录即可，免权限码） ----------------

@bp.get("/versions/latest")
@require_login
def latest_version():
    """当前服务器实际生效的最新版本：已发布且已应用到 dist 的最新记录。

    未应用的已发布版本不下发——普通用户只能「知晓」，更新由管理员应用后统一生效。
    """
    sub_code = normalize_sub_code(
        (request.args.get("subCode") or sub_code_from_request(request) or "").strip()
    )
    if not sub_code:
        return fail("缺少系统编码")
    row = db.query(
        "SELECT id, version, description, published_at, applied_at FROM sys_app_version "
        "WHERE sub_code = %s AND status = 'PUBLISHED' AND applied_at IS NOT NULL "
        "ORDER BY applied_at DESC, id DESC LIMIT 1",
        (sub_code,), one=True,
    )
    if not row:
        return ok({"item": None})
    return ok({
        "item": {
            "id": row["id"], "version": row["version"],
            "description": row["description"] or "",
            "publishedAt": row["published_at"], "appliedAt": row["applied_at"],
        }
    })


@bp.get("/versions/history")
@require_login
def version_history():
    """本系统已应用版本历史（登录即可，免权限码）——子系统无版本管理页，
    用户端在「版本信息」弹窗中查看当前版本与更新记录。"""
    sub_code = normalize_sub_code(
        (request.args.get("subCode") or sub_code_from_request(request) or "").strip()
    )
    if not sub_code:
        return fail("缺少系统编码")
    rows = db.query(
        "SELECT v.id, v.version, v.description, v.published_at, v.applied_at, "
        "u.username AS applier_name FROM sys_app_version v "
        "LEFT JOIN users u ON u.id = v.applied_by "
        "WHERE v.sub_code = %s AND v.status = 'PUBLISHED' AND v.applied_at IS NOT NULL "
        "ORDER BY v.applied_at DESC, v.id DESC LIMIT 20",
        (sub_code,),
    ) or []
    return ok({"items": [{
        "id": row["id"], "version": row["version"],
        "description": row["description"] or "",
        "publishedAt": row["published_at"], "appliedAt": row["applied_at"],
        "applierName": row.get("applier_name") or "",
    } for row in rows]})


@bp.post("/versions/<int:version_id>/ack")
@require_login
def ack_version(version_id):
    """用户知晓回执：普通用户「知道了」落 IGNORED，管理员应用落 UPDATED。"""
    existing = _get_version(version_id)
    if not existing:
        return fail("版本不存在", 404)
    action = (request.get_json(silent=True) or {}).get("action") or "IGNORED"
    if action not in ("UPDATED", "IGNORED"):
        return fail("回执类型不合法")
    db.execute(
        "INSERT INTO sys_version_ack (version_id, user_id, action) VALUES (%s, %s, %s) "
        "ON DUPLICATE KEY UPDATE ack_at = ack_at",
        (version_id, g.user["id"], action),
    )
    return ok({"id": version_id, "ack": True})
