"""审计总开关：是否写入三类审计日志（操作 / 登录 / 异常）。

设计约束：
1. 存 sys_config.audit_enabled，默认 0（关闭）——新装与旧库缺行都不记录日志；
2. 缓存 key 纳入 config_version，切换开关递增版本号，立即生效无需重启；
3. 数据库不可用 / 缺表 / 缺行一律降级为「关闭」，与默认语义一致；
4. 本模块只读 sys_config，不写审计、不触发 Flask 钩子，避免递归。
"""
from __future__ import annotations

CONFIG_KEY = "audit_enabled"
CONFIG_VERSION_KEY = "config_version"
CACHE_PREFIX = "audit:enabled:"
CACHE_TTL = 300
DEFAULT_ENABLED = False  # 默认关闭：新安装 / 降级路径都不记录日志

TRUE_VALUES = {"1", "true", "yes", "on"}


def normalize_enabled(value) -> bool:
    """规范化开关值；只有 1/true/yes/on 视为开启，其余一律关闭。"""
    return str(value or "").strip().lower() in TRUE_VALUES


def _config_version() -> str:
    try:
        import db
        row = db.query(
            "SELECT config_value FROM sys_config WHERE config_key = %s LIMIT 1",
            (CONFIG_VERSION_KEY,), one=True,
        )
        return str(row["config_value"]) if row else "0"
    except Exception:  # noqa: BLE001 - 缺表/数据库未启动时降级
        return "0"


def is_enabled() -> bool:
    """读取开关；任何异常都返回 False（关闭），保证审计绝不影响主流程。"""
    from core import cache

    def loader() -> bool:
        try:
            import db
            row = db.query(
                "SELECT config_value FROM sys_config WHERE config_key = %s LIMIT 1",
                (CONFIG_KEY,), one=True,
            )
        except Exception:  # noqa: BLE001
            return DEFAULT_ENABLED
        return normalize_enabled(row["config_value"]) if row else DEFAULT_ENABLED

    return bool(cache.remember(f"{CACHE_PREFIX}{_config_version()}", CACHE_TTL, loader))


def set_enabled(value) -> bool:
    """写入开关并递增 config_version、清缓存；返回规范化后的布尔值。"""
    import db
    from core import cache

    enabled = normalize_enabled(value)
    stored = "1" if enabled else "0"
    db.execute(
        "UPDATE sys_config SET config_value = %s WHERE config_key = %s",
        (stored, CONFIG_KEY),
    )
    db.execute(
        "UPDATE sys_config SET config_value = CAST(config_value AS UNSIGNED) + 1 "
        "WHERE config_key = %s", (CONFIG_VERSION_KEY,),
    )
    cache.invalidate_prefix(CACHE_PREFIX)
    return enabled
