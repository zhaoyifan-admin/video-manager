"""多语言词条读写（按语言 + 对象分表，语言注册表驱动）。

表结构（每种语言独立一组表，表名清晰可辨）：
- sys_language                       语言注册表（中文/英文内置，其他语言可管理）
- sys_i18n_<lang>_menu               菜单名称译文
- sys_i18n_<lang>_menu_button        菜单按钮描述译文
- sys_i18n_<lang>_other              其他动态内容译文（module 区分业务模块）

<lang> 由语言编码规范化而来：en-US → en_us、ja-JP → ja_jp。
例：sys_i18n_en_us_menu、sys_i18n_ja_jp_menu_button。

约定：
- 中文是源语言，仍存业务表（sys_menu.title / 按钮 title），本模块只存译文；
- 新表内无 lang 列，ref_id + field（other 再加 module）唯一定位一条词条；
- 可用语言从 sys_language 读取；内置语言始终保留，表缺失时按需自动建表；
- 写操作必须传事务连接（TxConnection），由调用方统一 commit；
- 启动时 ensure_schema() 会把旧混合表（sys_*_i18n）按 lang 拆到新表并清理旧表。
"""
import hashlib
import re

import db

from . import cache

SOURCE_LANG = "zh-CN"
BUILTIN_LANGS = (SOURCE_LANG, "en-US")
# 兼容旧调用方：实际可用语言以 supported_langs() 的动态结果为准。
SUPPORTED_LANGS = BUILTIN_LANGS
VALID_FIELDS = ("title", "desc")
VALID_MODULES = ("menu", "menu_button", "other")
_FIELD_PATTERN = re.compile(r"^[A-Za-z][A-Za-z0-9_.-]{0,31}$")
_SLUG_PATTERN = re.compile(r"[^a-z0-9]+")

# 旧混合表：仅用于启动迁移，迁移完成后删除。
LEGACY_TABLES = {
    "menu": "sys_menu_i18n",
    "menu_button": "sys_menu_button_i18n",
    "other": "sys_other_i18n",
}

# 每种语言、每个对象一张表；表名后缀保持语义清晰。
_TABLE_SUFFIX = {
    "menu": "menu",
    "menu_button": "menu_button",
    "other": "other",
}

_DDL = {
    "menu": """
CREATE TABLE IF NOT EXISTS {table} (
  id      INT UNSIGNED AUTO_INCREMENT PRIMARY KEY COMMENT '词条 ID',
  ref_id  INT UNSIGNED NOT NULL COMMENT '菜单 ID（sys_menu.id）',
  field   VARCHAR(32) NOT NULL COMMENT '字段：title',
  value   VARCHAR(255) NOT NULL DEFAULT '' COMMENT '译文',
  UNIQUE KEY uk_i18n_ref_field (ref_id, field),
  KEY idx_i18n_ref (ref_id)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COMMENT='菜单名称译文表（按语言独立）'
""",
    "menu_button": """
CREATE TABLE IF NOT EXISTS {table} (
  id      INT UNSIGNED AUTO_INCREMENT PRIMARY KEY COMMENT '词条 ID',
  ref_id  INT UNSIGNED NOT NULL COMMENT '按钮 ID（sys_menu 中 BUTTON 行）',
  field   VARCHAR(32) NOT NULL COMMENT '字段：desc',
  value   VARCHAR(255) NOT NULL DEFAULT '' COMMENT '译文',
  UNIQUE KEY uk_i18n_ref_field (ref_id, field),
  KEY idx_i18n_ref (ref_id)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COMMENT='菜单按钮描述译文表（按语言独立）'
""",
    "other": """
CREATE TABLE IF NOT EXISTS {table} (
  id      INT UNSIGNED AUTO_INCREMENT PRIMARY KEY COMMENT '词条 ID',
  module  VARCHAR(32) NOT NULL COMMENT '业务模块：dict / notice 等',
  ref_id  INT UNSIGNED NOT NULL COMMENT '业务记录 ID',
  field   VARCHAR(32) NOT NULL COMMENT '字段标识',
  value   VARCHAR(255) NOT NULL DEFAULT '' COMMENT '译文',
  UNIQUE KEY uk_i18n_module_ref_field (module, ref_id, field),
  KEY idx_i18n_module_ref (module, ref_id)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COMMENT='其他动态内容译文表（按语言独立）'
""",
}


def lang_slug(lang):
    """语言编码 → 安全表名片段；异常编码用短哈希兜底，避免覆盖内置表。"""
    code = str(lang or "").strip()
    slug = _SLUG_PATTERN.sub("_", code.lower()).strip("_")
    if not slug:
        slug = "lang_" + hashlib.md5(code.encode("utf-8")).hexdigest()[:6]
    return slug[:32]


def table_name(module, lang):
    """返回某种语言、某个对象的词条表名。"""
    suffix = _TABLE_SUFFIX.get(module)
    if not suffix:
        raise ValueError(f"未知词条对象：{module}")
    return f"sys_i18n_{lang_slug(lang)}_{suffix}"


def table_names(lang):
    """返回某种语言的三张词条表名，便于管理页展示或运维核对。"""
    return {module: table_name(module, lang) for module in VALID_MODULES}


def _missing_table(exc):
    message = str(exc).lower()
    return ("1146" in message or "doesn't exist" in message
            or "does not exist" in message or "unknown table" in message)


def _safe_query(sql, args=None):
    """语言注册表尚未建立时静默回退内置语言，不阻断菜单等主流程。"""
    try:
        return db.query(sql, args)
    except Exception as exc:  # noqa: BLE001 - 明确用于旧库兼容
        if _missing_table(exc) or "unknown column" in str(exc).lower():
            return None
        raise


LANG_TTL = 300


def language_rows(enabled_only=True):
    """读取语言注册表；返回统一结构的列表。

    读多写少：按 enabled_only 维度缓存，语言增删改/启停（languages.py）与
    词条写入（save_map）统一清 i18n: 前缀失效。
    """
    key = f"i18n:langs:{'enabled' if enabled_only else 'all'}"

    def loader():
        sql = (
            "SELECT lang_code, lang_name, short_label, sort_no, built_in, enabled_flag "
            "FROM sys_language "
        )
        if enabled_only:
            sql += "WHERE enabled_flag = 1 "
        sql += "ORDER BY sort_no, id"
        rows = _safe_query(sql) or []
        return [{
            "code": row["lang_code"],
            "name": row["lang_name"],
            "short": row["short_label"],
            "sortNo": row["sort_no"],
            "builtIn": bool(row["built_in"]),
            "enabled": bool(row["enabled_flag"]),
        } for row in rows]

    return cache.remember(key, LANG_TTL, loader)


def all_lang_codes():
    """全部已登记语言（含停用），内置语言始终兜底。"""
    codes = [item["code"] for item in language_rows(False)]
    for code in BUILTIN_LANGS:
        if code not in codes:
            codes.append(code)
    return tuple(dict.fromkeys(codes))


def supported_langs():
    """当前可用于译文录入的语言编码；内置语言始终保留。"""
    codes = [item["code"] for item in language_rows(True)]
    for code in BUILTIN_LANGS:
        if code not in codes:
            codes.append(code)
    return tuple(dict.fromkeys(codes))


def valid_field(module, field):
    """字段白名单：菜单/按钮固定字段，other 允许安全的自定义字段标识。"""
    key = str(field or "").strip()
    if module == "menu":
        return key == "title"
    if module == "menu_button":
        return key == "desc"
    return bool(_FIELD_PATTERN.match(key))


def normalize_values(raw):
    """把请求里的词条对象规整为 {lang: text}；过滤未注册语言与空值。"""
    if not isinstance(raw, dict):
        return {}
    allowed = set(supported_langs())
    result = {}
    for lang, value in raw.items():
        key = str(lang or "").strip()
        if key not in allowed:
            continue
        result[key] = str(value or "").strip()
    return result


def _ddl(module, lang):
    return _DDL[module].format(table=table_name(module, lang))


def ensure_language_tables(conn, lang):
    """为新增语言建立三张独立词条表；调用方负责事务。"""
    code = str(lang or "").strip()
    if not code:
        return
    for module in VALID_MODULES:
        conn.execute(_ddl(module, code))


def drop_language_tables(conn, lang):
    """删除某种语言的全部词条表；调用方负责事务。"""
    code = str(lang or "").strip()
    if not code:
        return
    for module in VALID_MODULES:
        conn.execute(f"DROP TABLE IF EXISTS {table_name(module, code)}")


def delete_lang(conn, lang):
    """删除一种语言：整张表移除，不再逐行清理。"""
    code = str(lang or "").strip()
    if not code or code in BUILTIN_LANGS:
        return
    drop_language_tables(conn, code)


def _raw_table_exists(cursor, table):
    cursor.execute(
        "SELECT COUNT(*) AS n FROM information_schema.tables "
        "WHERE table_schema = DATABASE() AND table_name = %s",
        (table,),
    )
    row = cursor.fetchone()
    return bool(row and int(row["n"] or 0))


def _migrate_legacy(conn, module, old_table):
    """把一张旧混合表按 lang 拆到对应语言表，成功后删除旧表。"""
    with conn.cursor() as cur:
        if not _raw_table_exists(cur, old_table):
            return
        cur.execute(f"SELECT DISTINCT lang FROM {old_table}")
        langs = [row["lang"] for row in cur.fetchall() if row.get("lang")]
        for lang in langs:
            for target_module in VALID_MODULES:
                cur.execute(_ddl(target_module, lang))
            if module == "other":
                columns = "module, ref_id, field, value"
                select = "module, ref_id, field, value"
            else:
                columns = "ref_id, field, value"
                select = "ref_id, field, value"
            cur.execute(
                f"INSERT INTO {table_name(module, lang)} ({columns}) "
                f"SELECT {select} FROM {old_table} WHERE lang = %s "
                "ON DUPLICATE KEY UPDATE value = VALUES(value)",
                (lang,),
            )
        cur.execute(f"DROP TABLE IF EXISTS {old_table}")


def ensure_schema():
    """启动自检：迁移旧混合表，并为注册表内所有语言建表。"""
    conn = db.get_conn()
    try:
        for module, old_table in LEGACY_TABLES.items():
            try:
                _migrate_legacy(conn, module, old_table)
            except Exception as exc:  # noqa: BLE001 - 迁移失败保留旧表，不阻断启动
                if not _missing_table(exc):
                    raise
        with conn.cursor() as cur:
            for code in all_lang_codes():
                for module in VALID_MODULES:
                    cur.execute(_ddl(module, code))
        conn.commit()
    finally:
        conn.close()


def translation_count(lang):
    """统计某种语言的词条总数；表不存在按 0 处理。"""
    code = str(lang or "").strip()
    if not code:
        return 0
    total = 0
    for module in VALID_MODULES:
        table = table_name(module, code)
        try:
            row = db.query(f"SELECT COUNT(*) AS n FROM {table}", one=True)
        except Exception as exc:  # noqa: BLE001 - 新语言尚未建表时按 0 展示
            if _missing_table(exc):
                continue
            raise
        total += int((row or {}).get("n") or 0)
    return total


def other_template_rows():
    """收集其他动态词条的去重键，供导入模板列出已有译文。"""
    rows = {}
    for code in all_lang_codes():
        if code == SOURCE_LANG:
            continue
        table = table_name("other", code)
        try:
            found = db.query(
                f"SELECT DISTINCT module, ref_id, field FROM {table} "
                "ORDER BY module, ref_id, field"
            ) or []
        except Exception as exc:  # noqa: BLE001 - 语言表未建立时跳过
            if _missing_table(exc):
                continue
            raise
        for item in found:
            key = (item["module"], item["ref_id"], item["field"])
            rows[key] = {"module": item["module"], "refId": item["ref_id"], "field": item["field"]}
    return [rows[key] for key in sorted(rows)]


def _lang_map(module, code, field, sub_module=None):
    """整表读取某语言在 (module, field[, sub_module]) 维度的全部词条；表缺失返回空。"""
    table = table_name(module, code)
    if module == "other":
        sql = f"SELECT ref_id, value FROM {table} WHERE module = %s AND field = %s"
        args = [sub_module or module, field]
    else:
        sql = f"SELECT ref_id, value FROM {table} WHERE field = %s"
        args = [field]
    try:
        rows = db.query(sql, args) or []
    except Exception as exc:  # noqa: BLE001 - 语言表未建立时跳过
        if _missing_table(exc):
            return {}
        raise
    return {row["ref_id"]: row["value"] for row in rows}


def load_map(module, ref_ids, field, sub_module=None):
    """批量读取词条：返回 {ref_id: {lang: text}}。

    词条读多写少：按 (module, lang, field[, sub_module]) 整表缓存（i18n: 前缀），
    由 save_map/delete_refs 写入与 languages.py 语言增删改统一失效；
    本函数只负责从缓存映射中按 ref_ids 过滤组装。
    """
    if module not in VALID_MODULES or not valid_field(module, field):
        return {}
    ids = sorted({int(x) for x in (ref_ids or []) if str(x).isdigit() and int(x) > 0})
    if not ids:
        return {}
    result = {}
    for code in all_lang_codes():
        if code == SOURCE_LANG:
            continue
        full = cache.remember(
            f"i18n:map:{module}:{code}:{field}:{sub_module or ''}", LANG_TTL,
            lambda m=module, c=code, f=field, s=sub_module: _lang_map(m, c, f, s),
        )
        for ref_id in ids:
            if ref_id in full:
                result.setdefault(ref_id, {})[code] = full[ref_id]
    return result


def load_one(module, ref_id, field, sub_module=None):
    return load_map(module, [ref_id], field, sub_module).get(int(ref_id or 0), {})


def _execute_on_language_table(conn, module, lang, sql, args):
    """在指定语言表执行 SQL；表不存在时自动补建后重试一次。"""
    table = table_name(module, lang)
    try:
        conn.execute(sql.format(table=table), args)
        return
    except Exception as exc:  # noqa: BLE001 - 缺表属于可恢复场景
        if not _missing_table(exc):
            raise
    ensure_language_tables(conn, lang)
    conn.execute(sql.format(table=table), args)


def save_map(conn, module, ref_id, field, raw_values, sub_module=None):
    """写入词条；空文本表示删除该条译文。调用方负责事务。"""
    if module not in VALID_MODULES or not valid_field(module, field) or not ref_id:
        return
    for lang, text in normalize_values(raw_values).items():
        if lang == SOURCE_LANG:
            continue  # 中文源文案以业务表为准，不写译文表
        if text:
            if module == "other":
                sql = ("INSERT INTO {table} (module, ref_id, field, value) VALUES (%s, %s, %s, %s) "
                       "ON DUPLICATE KEY UPDATE value = VALUES(value)")
                args = (sub_module or module, int(ref_id), field, text)
            else:
                sql = ("INSERT INTO {table} (ref_id, field, value) VALUES (%s, %s, %s) "
                       "ON DUPLICATE KEY UPDATE value = VALUES(value)")
                args = (int(ref_id), field, text)
        elif module == "other":
            sql = "DELETE FROM {table} WHERE module = %s AND ref_id = %s AND field = %s"
            args = (sub_module or module, int(ref_id), field)
        else:
            sql = "DELETE FROM {table} WHERE ref_id = %s AND field = %s"
            args = (int(ref_id), field)
        _execute_on_language_table(conn, module, lang, sql, args)
    # 词条写入统一失效 i18n: 前缀缓存（load_map/language_rows）；调用方提交事务后
    # 下一次读取即回源重建。菜单树缓存（menus:）由调用方 bump permission_version 覆盖。
    cache.invalidate_prefix("i18n:")


def delete_refs(conn, module, ref_ids, sub_module=None):
    """删除业务记录对应的全部词条；调用方负责事务。"""
    if module not in VALID_MODULES:
        return
    ids = sorted({int(x) for x in (ref_ids or []) if str(x).isdigit() and int(x) > 0})
    if not ids:
        return
    marks = ", ".join(["%s"] * len(ids))
    for code in all_lang_codes():
        table = table_name(module, code)
        if not _table_exists_on_conn(conn, table):
            continue
        if module == "other":
            conn.execute(
                f"DELETE FROM {table} WHERE module = %s AND ref_id IN ({marks})",
                [sub_module or module, *ids],
            )
        else:
            conn.execute(f"DELETE FROM {table} WHERE ref_id IN ({marks})", ids)
    cache.invalidate_prefix("i18n:")


def _table_exists_on_conn(conn, table):
    row = conn.execute(
        "SELECT COUNT(*) AS n FROM information_schema.tables "
        "WHERE table_schema = DATABASE() AND table_name = %s",
        (table,),
    ).fetchone()
    return bool(row and int(row["n"] or 0))
