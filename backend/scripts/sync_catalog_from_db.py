# -*- coding: utf-8 -*-
"""以数据库为唯一真源，反向同步盲盒图鉴 JSON 与人工修订补丁层。

用法：
    .venv/bin/python backend/scripts/sync_catalog_from_db.py [--from-html <html目录>]

同步策略：
1. 读取 catalog_series / catalog_style，按 import_blind_box_catalog.py 的字段契约重建数据集；
2. 保留主 JSON 顶层的 brandLabel / categories 元数据，其余以库内数据覆盖；
3. 对比原始 HTML 抽取基线，仅将「库内相对基线的实际修订」写入补丁层，
   保证重跑 --dump 后 apply_patch 结果与库内数据完全一致（幂等）。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from import_blind_box_catalog import (
    DATA_FILE,
    PATCH_FILE,
    apply_patch,
    extract_from_html,
    load_db_config,
    strip_clearbox_art,
)
from core.catalog_ip import normalize_ip_categories


def _float(value) -> float:
    return float(value) if value is not None else 0.0


def load_database(cfg: dict) -> dict:
    import pymysql

    conn = pymysql.connect(
        host=cfg["host"], port=int(cfg["port"]), user=cfg["user"],
        password=cfg["password"], database=cfg["database"], charset="utf8mb4",
        connect_timeout=8,
    )
    try:
        with conn.cursor() as cur:
            cur.execute(
                """SELECT brand, series_no, series_key, title, ip_category, is_on_sale,
                          has_official_art, is_ip_placeholder, cover_art, cover_origin,
                          sources_json, release_date, style_count, secret_count,
                          reference_price, box_price
                   FROM catalog_series ORDER BY brand, series_no"""
            )
            series_rows = cur.fetchall()
            cur.execute(
                """SELECT sr.brand, sr.series_no, st.style_no, st.style_name, st.style_en,
                          st.weight, st.is_secret, st.art_url, st.reference_price
                   FROM catalog_style st
                   JOIN catalog_series sr ON sr.id = st.series_id
                   ORDER BY sr.brand, sr.series_no, st.style_no"""
            )
            style_rows = cur.fetchall()
    finally:
        conn.close()

    styles_by_series: dict[tuple[str, int], list[dict]] = {}
    for brand, no, _style_no, name, en, weight, secret, art_url, ref_price in style_rows:
        item = {
            "styleName": name or "",
            "styleEn": en or "",
            "weight": weight or "",
            "isSecret": bool(secret),
            "artUrl": art_url or "",
        }
        if _float(ref_price):
            item["referencePrice"] = _float(ref_price)
        styles_by_series.setdefault((brand, no), []).append(item)

    dataset: dict = {}
    for (brand, no, key, title, ip, on_sale, official, placeholder, cover,
         origin, sources, date, style_count, secret_count, ref_price, box_price) in series_rows:
        styles = styles_by_series.get((brand, no), [])
        entry = {
            "seriesNo": no,
            "seriesKey": key or "",
            "title": title or "",
            "ipCategory": ip or "",
            "isOnSale": bool(on_sale),
            "coverArt": cover or "",
            "coverOrigin": origin or "",
            "hasOfficialArt": bool(official),
            "isIpPlaceholder": bool(placeholder),
            "sources": json.loads(sources) if sources else [],
            "date": date or "",
            "styles": styles,
        }
        if _float(ref_price):
            entry["referencePrice"] = _float(ref_price)
        if _float(box_price):
            entry["boxPrice"] = _float(box_price)
        if style_count != len(styles):
            entry["styleCount"] = style_count
        if secret_count != sum(1 for s in styles if s["isSecret"]):
            entry["secretCount"] = secret_count
        dataset.setdefault(brand, {}).setdefault("series", []).append(entry)
    return dataset


def sync_patch(patch: dict, raw_baseline: dict, db_dataset: dict) -> list[tuple[str, int]]:
    """以库内真源重建补丁层：仅收录相对原始 HTML 基线存在差异的系列。"""
    changed = []
    for brand, payload in db_dataset.items():
        base_index = {s["seriesNo"]: s for s in raw_baseline.get(brand, {}).get("series", [])}
        patch_list = patch.setdefault(brand, {}).setdefault("series", [])
        patch_index = {s["seriesNo"]: s for s in patch_list}
        for series in payload["series"]:
            no = series["seriesNo"]
            if base_index.get(no) == series:
                patch_index.pop(no, None)
                continue
            changed.append((brand, no))
            patch_index[no] = dict(series)
        patch_list[:] = [patch_index[no] for no in sorted(patch_index)]
    return changed


def main() -> None:
    parser = argparse.ArgumentParser(description="以数据库同步盲盒图鉴 JSON 与补丁层")
    parser.add_argument("--from-html", default=None, help="原始两份 HTML 所在目录（用于计算基线）")
    args = parser.parse_args()

    cfg = load_db_config()
    db_dataset = load_database(cfg)

    current = json.loads(DATA_FILE.read_text(encoding="utf-8")) if DATA_FILE.is_file() else {}
    for brand, payload in db_dataset.items():
        existing = current.setdefault(brand, {})
        for meta in ("brandLabel", "categories"):
            if meta in existing:
                payload[meta] = existing[meta]
        existing["series"] = payload["series"]

    html_dir = Path(args.from_html) if args.from_html else (
        Path.home() / "WorkBuddy" / "2026-12-29-10-58-34"
    )
    raw_baseline = normalize_ip_categories(strip_clearbox_art(extract_from_html(html_dir)))
    patch = json.loads(PATCH_FILE.read_text(encoding="utf-8")) if PATCH_FILE.is_file() else {}
    changed = sync_patch(patch, raw_baseline, db_dataset)

    DATA_FILE.write_text(json.dumps(current, ensure_ascii=False), encoding="utf-8")
    PATCH_FILE.write_text(json.dumps(patch, ensure_ascii=False, indent=2), encoding="utf-8")

    rebuilt = strip_clearbox_art(apply_patch(raw_baseline))
    for brand, payload in current.items():
        for meta in ("brandLabel", "categories"):
            if meta in payload:
                rebuilt.setdefault(brand, {})[meta] = payload[meta]
    assert rebuilt == current, "重跑 --dump 结果与库内同步数据不一致"
    counts = {b: len(p["series"]) for b, p in current.items()}
    patch_counts = {b: len(p["series"]) for b, p in patch.items()}
    print(f"[DONE] 已按数据库同步 {DATA_FILE.name} 与 {PATCH_FILE.name}：{counts}")
    print(f"[PATCH] 补丁收录：{patch_counts}；本次变更 {len(changed)} 条")


if __name__ == "__main__":
    main()
