# -*- coding: utf-8 -*-
"""盲盒图鉴数据源提取与入库（幂等）。

数据源清单 backend/data/blind_box_catalog.json 由两份原始图鉴 HTML 抽取规范化而来：
    python3 -m scripts.import_blind_box_catalog --dump --from-html <html目录>
    python3 -m scripts.import_blind_box_catalog            # 读取 JSON 并入库（幂等）

入库采用 (brand, series_no) / (series_id, style_no) 唯一键 upsert；重复执行不产生重复行。
连接参数优先读取 backend/config.py 的 DB_CONFIG，可用 --mysql-password 覆盖。
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND))
from core.catalog_ip import normalize_ip_categories  # noqa: E402
DATA_FILE = BACKEND / "data" / "blind_box_catalog.json"
PATCH_FILE = BACKEND / "data" / "blind_box_catalog_patch.json"
SECRET_RE = re.compile(r"隐藏|隱藏|惊喜|驚喜|Secret|异色|異色|特别款|特別款")
CLEARBOX_RE = re.compile(r"clearbox|clear\s*box", re.I)


def apply_patch(dataset: dict) -> dict:
    """合并人工修订补丁；按 (brand, seriesNo) 覆盖已有字段或追加漏录系列（幂等）。

    补丁文件独立于 HTML 抽取结果，重跑 --dump 不会丢失官方名称修订与人工补录。
    """
    if not PATCH_FILE.is_file():
        return dataset
    patch = json.loads(PATCH_FILE.read_text(encoding="utf-8"))
    for brand, payload in patch.items():
        series_list = dataset.setdefault(brand, {}).setdefault("series", [])
        index = {s["seriesNo"]: s for s in series_list}
        for item in payload.get("series", []):
            no = item["seriesNo"]
            if no in index:
                index[no].update({k: v for k, v in item.items() if k not in ("seriesNo", "styles")})
                if "styles" in item:
                    index[no]["styles"] = item["styles"]
            else:
                series_list.append(dict(item))
                index[no] = series_list[-1]
    return normalize_ip_categories(dataset)


def strip_clearbox_art(dataset: dict) -> dict:
    """剔除 ClearBox 来源图片与来源标记，避免错配图进入图鉴；原地清理并返回数据集。"""
    for brand, payload in dataset.items():
        for series in payload.get("series", []):
            hit = (CLEARBOX_RE.search(series.get("coverArt") or "")
                   or CLEARBOX_RE.search(series.get("coverOrigin") or "")
                   or CLEARBOX_RE.search(json.dumps(series.get("sources", []), ensure_ascii=False)))
            if hit:
                series["coverArt"] = ""
                series["coverOrigin"] = ""
                series["hasOfficialArt"] = False
                series["sources"] = [s for s in series.get("sources", []) if not CLEARBOX_RE.search(s)]
            for style in series.get("styles", []):
                if CLEARBOX_RE.search(style.get("artUrl") or ""):
                    style["artUrl"] = ""
    return dataset


def extract_from_html(html_dir: Path) -> dict:
    """从两份静态图鉴 HTML 内联 const DATA 提取规范化数据集。"""
    def load(name: str) -> dict:
        text = (html_dir / name).read_text(encoding="utf-8")
        script = re.search(r"<script[^>]*>(.*?)</script>", text, re.S)
        if not script:
            raise ValueError(f"{name} 未找到内联数据脚本")
        match = re.match(r"\s*const DATA\s*=\s*(\{.*?\});\s*\n", script.group(1), re.S)
        if not match:
            raise ValueError(f"{name} 未找到 const DATA 定义")
        return json.loads(match.group(1))

    popmart = load("popmart-blind-box-catalog.html")
    tntspace = load("tntspace-blind-box-catalog.html")
    return {
        "popmart": {
            "brandLabel": "泡泡玛特 POP MART",
            "categories": popmart.get("categories", []),
            "series": [
                {
                    "seriesNo": card["seriesNo"],
                    "seriesKey": f"popmart-{card['seriesNo']}",
                    "title": card["seriesTitle"],
                    "ipCategory": card["ipCategory"],
                    "isOnSale": bool(card.get("isOnSale")),
                    "coverArt": card.get("coverArt") or "",
                    "coverOrigin": card.get("coverOrigin") or "",
                    "hasOfficialArt": bool(card.get("hasOfficialArt")),
                    "isIpPlaceholder": False,
                    "sources": [],
                    "date": "",
                    "styles": [
                        {
                            "styleName": style.get("styleName") or "",
                            "styleEn": style.get("styleEn") or "",
                            "weight": style.get("weight") or "",
                            "isSecret": bool(style.get("isSecret")),
                            "artUrl": style.get("artUrl") or "",
                        }
                        for style in card.get("styleList", [])
                    ],
                }
                for card in popmart.get("cards", [])
            ],
        },
        "tntspace": {
            "brandLabel": "TNTSPACE",
            "categories": tntspace.get("categories", []),
            "series": [
                {
                    "seriesNo": card["no"],
                    "seriesKey": card.get("key") or f"tntspace-{card['no']}",
                    "title": card["name"],
                    "ipCategory": card["ip"],
                    "isOnSale": False,
                    "coverArt": card.get("coverArt") or "",
                    "coverOrigin": card.get("coverOrigin") or "",
                    "hasOfficialArt": bool(card.get("hasOfficialArt")),
                    "isIpPlaceholder": bool(card.get("isIpPlaceholder")),
                    "sources": card.get("sources") or [],
                    "date": card.get("date") or "",
                    "styles": [
                        {
                            "styleName": name,
                            "styleEn": "",
                            "weight": "",
                            "isSecret": bool(SECRET_RE.search(name or "")),
                            "artUrl": (card.get("styleArt") or [])[idx] or ""
                            if idx < len(card.get("styleArt") or []) else "",
                        }
                        for idx, name in enumerate(card.get("styles", []))
                    ],
                }
                for card in tntspace.get("cards", [])
            ],
        },
    }


def load_db_config() -> dict:
    cfg = {"host": "127.0.0.1", "port": 3306, "user": "root", "password": "", "database": "video_manager"}
    config_file = BACKEND / "config.py"
    if config_file.is_file():
        spec = importlib.util.spec_from_file_location("_vm_catalog_db_cfg", config_file)
        module = importlib.util.module_from_spec(spec)
        try:
            spec.loader.exec_module(module)
            cfg.update({k: v for k, v in module.DB_CONFIG.items() if k in cfg})
        except Exception as exc:
            print(f"[WARN] 读取 backend/config.py 失败（{exc}），使用默认连接参数", flush=True)
    return cfg


def import_dataset(dataset: dict, cfg: dict) -> None:
    import pymysql

    conn = pymysql.connect(
        host=cfg["host"], port=int(cfg["port"]), user=cfg["user"],
        password=cfg["password"], database=cfg["database"], charset="utf8mb4",
        autocommit=False, connect_timeout=8,
    )
    series_total = style_total = 0
    try:
        with conn.cursor() as cur:
            for brand, payload in dataset.items():
                for series in payload["series"]:
                    styles = series["styles"]
                    secret_count = series.get("secretCount", sum(1 for s in styles if s["isSecret"]))
                    style_count = series.get("styleCount", len(styles))
                    cur.execute(
                        """INSERT INTO catalog_series
                           (brand, series_no, series_key, title, ip_category, is_on_sale,
                            has_official_art, is_ip_placeholder, cover_art, cover_origin,
                            sources_json, release_date, style_count, secret_count)
                           VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                           ON DUPLICATE KEY UPDATE
                            series_key=VALUES(series_key), title=VALUES(title),
                            ip_category=VALUES(ip_category), is_on_sale=VALUES(is_on_sale),
                            has_official_art=VALUES(has_official_art),
                            is_ip_placeholder=VALUES(is_ip_placeholder),
                            cover_art=VALUES(cover_art), cover_origin=VALUES(cover_origin),
                            sources_json=VALUES(sources_json), release_date=VALUES(release_date),
                            style_count=VALUES(style_count), secret_count=VALUES(secret_count)""",
                        (brand, series["seriesNo"], series["seriesKey"], series["title"],
                         series["ipCategory"], int(series["isOnSale"]),
                         int(series["hasOfficialArt"]), int(series["isIpPlaceholder"]),
                         series["coverArt"], series["coverOrigin"],
                         json.dumps(series["sources"], ensure_ascii=False), series["date"],
                         style_count, secret_count),
                    )
                    series_id = cur.lastrowid
                    if not series_id:
                        cur.execute(
                            "SELECT id FROM catalog_series WHERE brand=%s AND series_no=%s",
                            (brand, series["seriesNo"]),
                        )
                        series_id = cur.fetchone()[0]
                    # 款式以 (series_id, style_no) 唯一；重跑时先清旧明细再按源数据重建，
                    # 保证来源修订后不会残留已删除的款式。
                    cur.execute("DELETE FROM catalog_style WHERE series_id = %s", (series_id,))
                    for idx, style in enumerate(styles, 1):
                        cur.execute(
                            """INSERT INTO catalog_style
                               (brand, series_id, style_no, style_name, style_en,
                                weight, is_secret, art_url)
                               VALUES (%s,%s,%s,%s,%s,%s,%s,%s)""",
                            (brand, series_id, idx, style["styleName"], style["styleEn"],
                             style["weight"], int(style["isSecret"]), style["artUrl"]),
                        )
                        style_total += 1
                    series_total += 1
                print(f"  [OK] {brand}: {len(payload['series'])} 套系列", flush=True)
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    print(f"[DONE] 盲盒图鉴导入完成：{series_total} 套系列 / {style_total} 款", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="盲盒图鉴数据源提取与入库")
    parser.add_argument("--dump", action="store_true", help="从原始 HTML 提取并写入规范化 JSON")
    parser.add_argument("--from-html", default=None, help="原始两份 HTML 所在目录（配合 --dump）")
    parser.add_argument("--import", dest="mysql_import", action="store_true",
                        help="提取后立即入库（配合 --dump；默认 --dump 仅生成 JSON）")
    parser.add_argument("--mysql-password", default=None)
    args = parser.parse_args()

    if args.dump:
        html_dir = Path(args.from_html) if args.from_html else (
            Path.home() / "WorkBuddy" / "2026-12-29-10-58-34"
        )
        dataset = strip_clearbox_art(apply_patch(extract_from_html(html_dir)))
        DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
        DATA_FILE.write_text(json.dumps(dataset, ensure_ascii=False), encoding="utf-8")
        for brand, payload in dataset.items():
            styles = sum(len(s["styles"]) for s in payload["series"])
            print(f"[OK] {brand}: {len(payload['series'])} 系列 / {styles} 款 -> {DATA_FILE.name}")
        if not args.mysql_import:
            return

    dataset = strip_clearbox_art(apply_patch(json.loads(DATA_FILE.read_text(encoding="utf-8"))))
    cfg = load_db_config()
    if args.mysql_password:
        cfg["password"] = args.mysql_password
    elif os.environ.get("MYSQL_PWD"):
        cfg["password"] = os.environ["MYSQL_PWD"]
    if not cfg["password"] or cfg["password"] == "你的MySQL密码":
        import getpass
        try:
            cfg["password"] = getpass.getpass(f"  请输入 MySQL {cfg['user']} 密码: ")
        except (EOFError, KeyboardInterrupt):
            sys.exit(1)
    import_dataset(dataset, cfg)


if __name__ == "__main__":
    main()
