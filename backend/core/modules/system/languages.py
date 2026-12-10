"""国际化管理：语言注册表 + 词条批量导入模板。

设计要点：
- 中文/英文是内置语言，始终存在且不可删除、不可停用；
- 其他语言由本页维护，启用后自动进入语言切换与菜单/按钮词条录入位置；
- 导入模板按「语言」横向铺列，既可作为模板，也可导出当前词条后修改回传；
- 业务记录用稳定编码匹配（菜单/按钮用 menu_code），避免数据库 ID 漂移。
"""
import csv
import io
import re

from flask import Blueprint, request, send_file

import db
from auth import require_login
from responses import fail, ok
from core import cache, i18n_store
from core.security import require_perm
from .support import get_conn

bp = Blueprint("system_languages", __name__)

SOURCE_HEADER = "中文（源文案）"
FIXED_HEADERS = ("类型", "业务编码", "记录ID", "字段", SOURCE_HEADER)
TYPE_ALIASES = {
    "menu": "menu", "菜单": "menu",
    "menu_button": "menu_button", "button": "menu_button", "按钮": "menu_button",
    "other": "other", "其他": "other",
}
HEADER_ALIASES = {
    "type": ("类型", "type"),
    "refCode": ("业务编码", "refcode", "ref_code"),
    "refId": ("记录ID", "记录id", "refid", "ref_id"),
    "field": ("字段", "field"),
}
CODE_PATTERN = re.compile(r"^[A-Za-z]{2,3}(?:-[A-Za-z0-9]{2,8})?$")


def _invalidate():
    """语言/词条变更后统一失效：菜单树缓存含完整词条映射（menus:），
    语言注册表与词条映射缓存（i18n:）由 i18n_store 的 language_rows/load_map 使用。"""
    cache.invalidate_prefix("menus:")
    cache.invalidate_prefix("i18n:")


def _item(row):
    try:
        count = i18n_store.translation_count(row["lang_code"])
    except Exception:  # noqa: BLE001 - 词表未建立时数量按 0 展示
        count = 0
    return {
        "id": row["id"],
        "code": row["lang_code"],
        "name": row["lang_name"],
        "short": row["short_label"],
        "sortNo": row["sort_no"],
        "builtIn": bool(row["built_in"]),
        "enabled": bool(row["enabled_flag"]),
        "translationCount": count,
    }


@bp.get("/languages")
@require_login
def list_languages():
    """语言注册表：管理页取全部，前端语言切换只取 enabled=1 的项。"""
    rows = db.query(
        "SELECT id, lang_code, lang_name, short_label, sort_no, built_in, enabled_flag "
        "FROM sys_language ORDER BY sort_no, id"
    ) or []
    return ok({
        "items": [_item(row) for row in rows],
        "builtInCodes": list(i18n_store.BUILTIN_LANGS),
    })


def _validate(body, existing=None):
    code = str((body.get("code") or (existing or {}).get("lang_code") or "")).strip()
    name = str(body.get("name") or (existing or {}).get("lang_name") or "").strip()
    short = str(body.get("short") or (existing or {}).get("short_label") or "").strip()
    if not CODE_PATTERN.match(code):
        return None, "语言编码格式应为 zh-CN / en-US / ja-JP"
    if not name:
        return None, "语言名称不能为空"
    if not short:
        short = code.split("-")[0][:2].upper()
    if len(short) > 8:
        return None, "短标识最多 8 个字符"
    try:
        sort_no = int(body.get("sortNo", (existing or {}).get("sort_no", 0)) or 0)
    except (TypeError, ValueError):
        return None, "排序号必须是数字"
    enabled = bool(body.get("enabled", (existing or {}).get("enabled_flag", 1)))
    if existing and existing["built_in"]:
        enabled = True  # 内置语言始终可用，避免用户误操作导致无法切回中文
    return {
        "lang_code": code,
        "lang_name": name[:64],
        "short_label": short[:8],
        "sort_no": sort_no,
        "built_in": 1 if (existing or {}).get("built_in") else 0,
        "enabled_flag": 1 if enabled else 0,
    }, None


@bp.post("/languages")
@require_login
@require_perm("system:i18n:create")
def create_language():
    body = request.get_json(silent=True) or {}
    payload, error = _validate(body)
    if error:
        return fail(error)
    if payload["lang_code"] in i18n_store.BUILTIN_LANGS:
        return fail("中文与英文为系统内置语言，不能重复新增")
    if db.query("SELECT id FROM sys_language WHERE lang_code = %s", (payload["lang_code"],), one=True):
        return fail("语言编码已存在")
    conn = get_conn()
    try:
        columns = ", ".join(payload)
        marks = ", ".join(["%s"] * len(payload))
        # DDL 会隐式提交，先建表再写注册表，避免建表失败留下半套语言配置。
        i18n_store.ensure_language_tables(conn, payload["lang_code"])
        conn.execute(f"INSERT INTO sys_language ({columns}) VALUES ({marks})", tuple(payload.values()))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    _invalidate()
    return ok({"code": payload["lang_code"]})


@bp.put("/languages/<int:language_id>")
@require_login
@require_perm("system:i18n:update")
def update_language(language_id):
    existing = db.query("SELECT * FROM sys_language WHERE id = %s", (language_id,), one=True)
    if not existing:
        return fail("语言不存在", 404)
    body = request.get_json(silent=True) or {}
    payload, error = _validate(body, existing)
    if error:
        return fail(error)
    if payload["lang_code"] != existing["lang_code"]:
        return fail("语言编码创建后不可修改")
    conn = get_conn()
    try:
        assignments = ", ".join(f"{key} = %s" for key in payload)
        conn.execute(
            f"UPDATE sys_language SET {assignments} WHERE id = %s",
            tuple(payload.values()) + (language_id,),
        )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    _invalidate()
    return ok({"code": payload["lang_code"]})


@bp.delete("/languages/<int:language_id>")
@require_login
@require_perm("system:i18n:delete")
def delete_language(language_id):
    existing = db.query("SELECT * FROM sys_language WHERE id = %s", (language_id,), one=True)
    if not existing:
        return fail("语言不存在", 404)
    if existing["built_in"]:
        return fail("中文与英文为系统内置语言，不可删除")
    conn = get_conn()
    try:
        i18n_store.delete_lang(conn, existing["lang_code"])
        conn.execute("DELETE FROM sys_language WHERE id = %s", (language_id,))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    _invalidate()
    return ok({"code": existing["lang_code"]})


def _language_header(item):
    return f"{item['name']} ({item['code']})"


def _existing_map(module, ids, field, sub_module=None):
    return i18n_store.load_map(module, ids, field, sub_module) or {}


def _template_rows():
    """预置现有菜单/按钮/其他词条，下载后可直接补译文再上传。"""
    rows = []
    menus = db.query(
        "SELECT id, menu_code, title FROM sys_menu WHERE menu_type <> 'BUTTON' "
        "ORDER BY sort_no, id"
    ) or []
    menu_map = _existing_map("menu", [row["id"] for row in menus], "title")
    for row in menus:
        rows.append(("menu", row["menu_code"], "", "title", row["title"],
                     menu_map.get(row["id"], {})))

    buttons = db.query(
        "SELECT id, menu_code, title FROM sys_menu WHERE menu_type = 'BUTTON' "
        "ORDER BY parent_id, sort_no, id"
    ) or []
    button_map = _existing_map("menu_button", [row["id"] for row in buttons], "desc")
    for row in buttons:
        rows.append(("menu_button", row["menu_code"], "", "desc", row["title"],
                     button_map.get(row["id"], {})))

    for row in i18n_store.other_template_rows():
        translations = _existing_map(
            "other", [row["refId"]], row["field"], row["module"]
        ).get(row["refId"], {})
        rows.append(("other", row["module"], row["refId"], row["field"], "", translations))
    return rows


@bp.get("/languages/template")
@require_login
@require_perm("system:i18n:import")
def language_template():
    """下载导入模板：语言列随语言注册表动态变化，自带当前已有译文。

    使用 UTF-8 BOM 的 CSV，Excel 直接双击打开不乱码，后端无需额外 Excel 依赖。
    """
    languages = i18n_store.language_rows(True)
    target_langs = [item for item in languages if item["code"] != i18n_store.SOURCE_LANG]
    headers = list(FIXED_HEADERS) + [_language_header(item) for item in target_langs]

    output = io.StringIO()
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(headers)
    for kind, ref_code, ref_id, field, source, translations in _template_rows():
        values = [kind, ref_code, ref_id, field, source]
        values.extend(translations.get(item["code"], "") for item in target_langs)
        writer.writerow(values)

    data = ("\ufeff" + output.getvalue()).encode("utf-8")
    return send_file(
        io.BytesIO(data),
        mimetype="text/csv; charset=utf-8",
        as_attachment=True,
        download_name="国际化词条导入模板.csv",
    )


def _cell_text(value):
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


def _find_header(headers, aliases):
    normalized = {str(item or "").strip().lower(): index for index, item in enumerate(headers)}
    for alias in aliases:
        index = normalized.get(alias.lower())
        if index is not None:
            return index
    return None


def _header_lang(header, by_code, by_name):
    text = str(header or "").strip()
    if not text or text == SOURCE_HEADER or text.startswith("中文"):
        return "source", None
    if text in by_code:
        return "lang", text
    if text in by_name:
        return "lang", by_name[text]
    match = re.search(r"\(([^()]+)\)\s*$", text)
    if match:
        token = match.group(1).strip()
        if token in by_code:
            return "lang", token
    return "unknown", None


def _resolve_ref(kind, ref_code, ref_id):
    if kind == "menu":
        if ref_code:
            row = db.query(
                "SELECT id FROM sys_menu WHERE menu_code = %s AND menu_type <> 'BUTTON'",
                (ref_code,), one=True,
            )
            if row:
                return row["id"], None, None
        if ref_id:
            row = db.query(
                "SELECT id FROM sys_menu WHERE id = %s AND menu_type <> 'BUTTON'",
                (ref_id,), one=True,
            )
            if row:
                return row["id"], None, None
        return None, None, f"菜单业务编码不存在：{ref_code or ref_id or '空'}"
    if kind == "menu_button":
        if ref_code:
            row = db.query(
                "SELECT id FROM sys_menu WHERE menu_code = %s AND menu_type = 'BUTTON'",
                (ref_code,), one=True,
            )
            if row:
                return row["id"], None, None
        if ref_id:
            row = db.query(
                "SELECT id FROM sys_menu WHERE id = %s AND menu_type = 'BUTTON'",
                (ref_id,), one=True,
            )
            if row:
                return row["id"], None, None
        return None, None, f"按钮业务编码不存在：{ref_code or ref_id or '空'}"
    if not ref_id or not str(ref_id).isdigit():
        return None, None, "other 类型必须填写数字记录ID"
    return int(ref_id), (ref_code or "other"), None


@bp.post("/languages/import")
@require_login
@require_perm("system:i18n:import")
def import_languages():
    """按模板批量写入译文；任一行校验失败则整批不写入。"""
    upload = request.files.get("file")
    if not upload or not upload.filename.lower().endswith(".csv"):
        return fail("请上传 .csv 格式的国际化词条文件")
    try:
        raw = upload.stream.read().decode("utf-8-sig")
        sheet_rows = list(csv.reader(io.StringIO(raw)))
    except Exception:
        return fail("文件解析失败，请使用系统下载的 UTF-8 CSV 模板")
    if not sheet_rows:
        return fail("文件内容为空")

    headers = [_cell_text(item) for item in sheet_rows[0]]
    indexes = {key: _find_header(headers, aliases) for key, aliases in HEADER_ALIASES.items()}
    missing = [label for key, label in (("type", "类型"), ("field", "字段")) if indexes[key] is None]
    if indexes["refCode"] is None and indexes["refId"] is None:
        missing.append("业务编码或记录ID")
    if missing:
        return fail(f"模板表头缺少：{'、'.join(missing)}")

    languages = [item for item in i18n_store.language_rows(True)
                 if item["code"] != i18n_store.SOURCE_LANG]
    by_code = {item["code"]: item["code"] for item in languages}
    by_name = {item["name"]: item["code"] for item in languages}
    source_index = next(
        (index for index, header in enumerate(headers)
         if header == SOURCE_HEADER or header.startswith("中文")),
        max((index for index in indexes.values() if index is not None), default=-1) + 1,
    )
    lang_columns = []
    for index, header in enumerate(headers[source_index + 1:], start=source_index + 1):
        kind, code = _header_lang(header, by_code, by_name)
        if kind == "source":
            continue
        if kind == "unknown":
            return fail(f"未识别的语言列：{header or f'第 {index + 1} 列'}")
        lang_columns.append((index, code))
    if not lang_columns:
        return fail("模板中没有可导入的语言列，请先启用一种非中文语言")

    errors, prepared = [], []
    for row_number, values in enumerate(sheet_rows[1:], start=2):
        cells = list(values or [])
        if not any(_cell_text(item) for item in cells):
            continue

        def cell(key):
            index = indexes[key]
            return _cell_text(cells[index]) if index is not None and index < len(cells) else ""

        kind = TYPE_ALIASES.get(cell("type").lower())
        if not kind:
            errors.append({"row": row_number, "reason": "类型必须是 menu / menu_button / other"})
            continue
        field = cell("field")
        if not i18n_store.valid_field(kind, field):
            errors.append({"row": row_number, "reason": f"字段标识不合法：{field or '空'}"})
            continue

        ref_code = cell("refCode")
        raw_ref_id = cell("refId")
        ref_id = int(raw_ref_id) if raw_ref_id.isdigit() else 0
        if raw_ref_id and not ref_id:
            errors.append({"row": row_number, "reason": "记录ID必须是数字"})
            continue
        resolved_id, sub_module, error = _resolve_ref(kind, ref_code, ref_id)
        if error:
            errors.append({"row": row_number, "reason": error})
            continue

        translations = {}
        for index, lang in lang_columns:
            text = _cell_text(cells[index]) if index < len(cells) else ""
            if not text:
                continue
            if len(text) > 255:
                errors.append({"row": row_number, "reason": f"{lang} 译文超过 255 个字符"})
                break
            translations[lang] = text
        if not translations:
            continue
        prepared.append({
            "module": kind,
            "refId": resolved_id,
            "field": field,
            "values": translations,
            "subModule": sub_module,
        })

    if errors:
        return ok({"success": 0, "failed": errors})

    conn = get_conn()
    try:
        for item in prepared:
            i18n_store.save_map(
                conn, item["module"], item["refId"], item["field"],
                item["values"], item["subModule"],
            )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    _invalidate()
    return ok({"success": len(prepared), "failed": []})
