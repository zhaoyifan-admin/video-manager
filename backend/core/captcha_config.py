"""按子系统读取登录验证码题型（sys_subsystem.captcha_type）。

每个子系统（含主系统 console）在子系统管理页的新增/编辑表单里二选一配置
clickWord（文字点选）/ blockPuzzle（滑块拼图），保存后立即生效。
读取按 permission_version 做缓存 key，子系统增删改会递增该版本并失效缓存；
数据库不可用或旧库缺列时降级到 config.CAPTCHA_TYPE。
"""
from __future__ import annotations

VALID_TYPES = ("clickWord", "blockPuzzle")
DEFAULT_TYPE = "clickWord"
DEFAULT_SUBSYSTEM = "console"
CACHE_PREFIX = "captcha:type:"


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


def get_captcha_type(subsystem_code: str | None = None) -> str:
    """读取指定子系统的验证码题型；未指定时按主系统 console。"""
    from core import cache

    code = str(subsystem_code or "").strip() or DEFAULT_SUBSYSTEM
    key = f"{CACHE_PREFIX}{_permission_version()}:{code}"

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

    return normalize_type(cache.remember(key, 300, loader))
