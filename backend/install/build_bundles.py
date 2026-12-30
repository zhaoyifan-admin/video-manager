# -*- coding: utf-8 -*-
"""按 catalog.py 清单生成按系统归类的合并装机脚本。

用法：
    python3 backend/install/build_bundles.py

生成物位于 backend/install/bundles/：
    common.sql / main.sql / video.sql / property.sql / school.sql
    rollback_common.sql / rollback_main.sql / ... / rollback_school.sql

生成前校验清单与 backend/ 实际脚本一一对应，避免遗漏或重复执行。
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import catalog  # noqa: E402

GROUPS = ("common",) + catalog.SYSTEM_KEYS


def validate_sources() -> None:
    """校验清单覆盖 backend/ 下全部 schema 脚本，且无重复项。"""
    actual = {p.relative_to(catalog.BACKEND_DIR).as_posix()
              for p in catalog.SQL_DIR.glob("*/*.sql") if p.name.startswith("schema_")}
    actual.add("sql/common/base_schema.sql")
    listed = set(catalog.ALL_SOURCES)
    if len(listed) != len(catalog.ALL_SOURCES):
        raise SystemExit("清单存在重复源文件，请检查 catalog.py")
    missing = actual - listed
    extra = listed - actual
    if missing:
        raise SystemExit(f"清单遗漏脚本：{sorted(missing)}")
    if extra:
        raise SystemExit(f"清单引用了不存在的脚本：{sorted(extra)}")

    for group in GROUPS:
        for src in catalog.group_sources(group):
            path = catalog.BACKEND_DIR / src
            if not path.is_file():
                raise SystemExit(f"源文件不存在：{path}")
        for rb in catalog.group_rollbacks(group):
            path = catalog.BACKEND_DIR / rb
            if not path.is_file():
                raise SystemExit(f"回滚源文件不存在：{path}")


def render_bundle(group: str, rollback: bool = False) -> str:
    sources = catalog.group_rollbacks(group) if rollback else catalog.group_sources(group)
    title = "回滚" if rollback else "装机"
    if group == "common":
        label = "公共预设"
        note = "涉及每个系统的预设脚本，任何系统装机/回滚均须执行。"
    else:
        label = catalog.SYSTEMS[group]["label"]
        note = catalog.SYSTEMS[group]["description"]

    parts = [
        f"-- {'=' * 72}",
        f"-- {title}脚本 · {label}（{group}）",
        f"-- 由 backend/install/build_bundles.py 依据 catalog.py 生成，请勿手工编辑。",
        f"-- 说明：{note}",
        f"-- 执行顺序：{'按本文件自上而下（已按前滚逆序排列）' if rollback else '先 common.sql，再所选系统的分组文件'}",
        f"-- 目标库：{catalog.DB_NAME}（全部源脚本幂等，可重复执行）",
        f"-- {'=' * 72}",
        "",
    ]
    if not rollback:
        parts.append(f"USE {catalog.DB_NAME};")
        parts.append("")

    if not sources:
        parts.append("-- 当前系统无独立增量 SQL：其基础表与菜单由公共预设 common.sql 建立。")
        parts.append("-- 后续新增本系统专属迁移时，请登记到 catalog.py 并重新生成本文件。")
        parts.append("")
        return "\n".join(parts)

    for index, src in enumerate(sources, 1):
        raw = (catalog.BACKEND_DIR / src).read_text(encoding="utf-8")
        body = raw.replace("{{DB_NAME}}", catalog.DB_NAME).strip()
        parts.append(f"-- {'-' * 72}")
        parts.append(f"-- [{index}/{len(sources)}] SOURCE: {src}")
        parts.append(f"-- {'-' * 72}")
        parts.append(body)
        parts.append("")

    return "\n".join(parts)


def main() -> None:
    validate_sources()
    catalog.BUNDLE_DIR.mkdir(parents=True, exist_ok=True)
    for group in GROUPS:
        for rollback in (False, True):
            name = f"rollback_{group}.sql" if rollback else f"{group}.sql"
            target = catalog.BUNDLE_DIR / name
            target.write_text(render_bundle(group, rollback), encoding="utf-8")
            print(f"[OK] {target.relative_to(catalog.ROOT_DIR)}")
    print(f"\n共生成 {len(GROUPS) * 2} 个分组脚本；源脚本按系统归档于 backend/sql/<分组>/。")


if __name__ == "__main__":
    main()
