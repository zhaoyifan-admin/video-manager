"""按系统读取登录验证码题型。

主系统标识统一为 main（见 core.subsystem_code），不是 sys_subsystem 记录：
题型存 sys_config.captcha_type，由「子系统管理」页顶部的专用配置卡片维护；
子系统题型仍存 sys_subsystem.captcha_type，由该页表格逐行维护。
空参数表示主系统，由统一归一层落到 main；不存在其他别名。

缓存 key 同时纳入 permission_version 与 config_version：前者在子系统增删改时递增，
后者在参数配置变更时递增，保证两种配置源改动后都能立即生效。
数据库不可用或旧库缺表/缺列时降级到 config.CAPTCHA_TYPE，不再重启才生效。
"""
from __future__ import annotations

from core.subsystem_code import normalize as _normalize_sub

VALID_TYPES = ("clickWord", "blockPuzzle")
DEFAULT_TYPE = "clickWord"
DEFAULT_SUBSYSTEM = "main"  # 主系统正式标识，不是 sys_subsystem 记录
MAIN_CONFIG_KEY = "captcha_type"
CONFIG_VERSION_KEY = "config_version"
CACHE_PREFIX = "captcha:type:"
CACHE_TTL = 300


def normalize_type(value: str | None) -> str:
    """规范化题型；未识别的值统一回落到默认题型。"""
    normalized = str(value or "").strip()
    return normalized if normalized in VALID_TYPES else DEFAULT_TYPE


def _fallback_type() -> str:
    try:
        import config
        value = str(getattr(config, "CAPTCHA_TYPE", DEFAULT_TYPE) or DEFAULT_TYPE)
    except Exception:  # noqa: BLE001
        value = DEFAULT_TYPE
    return normalize_type(value)


def _permission_version() -> str:
    try:
        import db
        row = db.query(
            "SELECT config_value FROM sys_config WHERE config_key = %s LIMIT 1",
            ("permission_version",), one=True,
        )
        return str(row["config_value"]) if row else "0"
    except Exception:  # noqa: BLE001 - 缺表/数据库未启动时降级
        return "0"


def _config_version() -> str:
    try:
        import db
        row = db.query(
            "SELECT config_value FROM sys_config WHERE config_key = %s LIMIT 1",
            (CONFIG_VERSION_KEY,), one=True,
        )
        return str(row["config_value"]) if row else "0"
    except Exception:  # noqa: BLE001
        return "0"


def _cache_key(code: str) -> str:
    return f"{CACHE_PREFIX}{_permission_version()}:{_config_version()}:{code}"


def _main_type() -> str:
    """主系统题型：从 sys_config 读取，与子系统登记表彻底解耦。"""
    from core import cache

    def loader() -> str:
        try:
            import db
            row = db.query(
                "SELECT config_value FROM sys_config WHERE config_key = %s LIMIT 1",
                (MAIN_CONFIG_KEY,), one=True,
            )
        except Exception:  # noqa: BLE001
            return _fallback_type()
        return normalize_type(row["config_value"]) if row else _fallback_type()

    return normalize_type(cache.remember(_cache_key(DEFAULT_SUBSYSTEM), CACHE_TTL, loader))


def get_captcha_type(subsystem_code: str | None = None) -> str:
    """读取题型；空参数或 main 读主系统配置，其余按 sys_subsystem 读取。"""
    from core import cache

    code = _normalize_sub(subsystem_code)
    if code == DEFAULT_SUBSYSTEM:
        return _main_type()

    def loader() -> str:
        try:
            import db
            row = db.query(
                "SELECT captcha_type FROM sys_subsystem WHERE sub_code = %s LIMIT 1",
                (code,), one=True,
            )
        except Exception:  # noqa: BLE001
            return _fallback_type()
        return normalize_type(row["captcha_type"]) if row else _fallback_type()

    return normalize_type(cache.remember(_cache_key(code), CACHE_TTL, loader))


def set_main_captcha_type(value: str | None) -> str:
    """写入主系统题型，递增 config_version 并清掉本进程缓存。"""
    import db
    from core import cache

    captcha_type = normalize_type(value)
    db.execute(
        "UPDATE sys_config SET config_value = %s WHERE config_key = %s",
        (captcha_type, MAIN_CONFIG_KEY),
    )
    db.execute(
        "UPDATE sys_config SET config_value = CAST(config_value AS UNSIGNED) + 1 "
        "WHERE config_key = %s", (CONFIG_VERSION_KEY,),
    )
    cache.invalidate_prefix(CACHE_PREFIX)
    cache.invalidate_prefix("configs:")
    return captcha_type
