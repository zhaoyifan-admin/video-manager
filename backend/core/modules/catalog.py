"""盲盒图鉴数据源接口：泡泡玛特 / TNTSPACE 系列与款式查询与维护。

数据来自 catalog_series / catalog_style，由
``python3 -m scripts.import_blind_box_catalog`` 幂等导入，也可通过本模块增删改。
查询权限沿用菜单权限码 catalog:<brand>:list；写操作收口 catalog:<brand>:manage。
"""
import json
import re

from flask import Blueprint, g, jsonify, request

import db
from core.catalog_ip import normalize_ip_category, ordered_ip_categories
from auth import require_login
from core.security import has_permission
from responses import fail, ok

bp = Blueprint("catalog", __name__, url_prefix="/api/catalog")

BRANDS = ("popmart", "tntspace")
BRAND_LABELS = {"popmart": "泡泡玛特 POP MART", "tntspace": "TNTSPACE"}
SECRET_RE = re.compile(r"隐藏|隱藏|惊喜|驚喜|Secret|异色|異色|特别款|特別款")


def _brand() -> str:
    brand = str(request.args.get("brand") or "").strip().lower()
    return brand if brand in BRANDS else "popmart"


def _bool_arg(name: str) -> bool:
    raw = str(request.args.get(name) or "").strip().lower()
    return raw in ("1", "true", "yes", "on")


def _guard(action: str, brand: str | None = None):
    """按品牌校验权限码；brand 为空时要求两个品牌均有该权限。"""
    brands = (brand,) if brand else BRANDS
    for item in brands:
        if not has_permission(g.user, f"catalog:{item}:{action}"):
            return jsonify({"code": 1, "msg": f"需要权限：catalog:{item}:{action}"}), 403
    return None


def _body() -> dict:
    payload = request.get_json(silent=True)
    return payload if isinstance(payload, dict) else {}


def _int(value, default=0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _bool(value) -> bool:
    if isinstance(value, bool):
        return value
    return str(value or "").strip().lower() in ("1", "true", "yes", "on")


def _sync_counts(series_id: int, brand: str) -> None:
    row = db.query(
        "SELECT COUNT(*) AS c, COALESCE(SUM(is_secret), 0) AS s "
        "FROM catalog_style WHERE series_id = %s",
        (series_id,), one=True,
    ) or {}
    db.execute(
        "UPDATE catalog_series SET style_count = %s, secret_count = %s WHERE id = %s",
        (int(row.get("c") or 0), int(row.get("s") or 0), series_id),
    )


def _user_id() -> int:
    return _int((g.user or {}).get("id"), 0)


def _owned_ids(uid: int, brand: str) -> list[int]:
    """当前用户在指定品牌下已拥有的款式 ID 列表。"""
    if not uid:
        return []
    rows = db.query(
        "SELECT style_id FROM catalog_ownership WHERE user_id = %s AND brand = %s",
        (uid, brand),
    )
    return [int(row["style_id"]) for row in rows or []]


def _owned_progress(uid: int, brand: str) -> dict[int, int]:
    """按系列汇总当前用户已拥有款数。"""
    if not uid:
        return {}
    rows = db.query(
        """SELECT series_id, COUNT(*) AS c FROM catalog_ownership
            WHERE user_id = %s AND brand = %s GROUP BY series_id""",
        (uid, brand),
    )
    return {int(row["series_id"]): int(row["c"]) for row in rows or []}


def _owned_amounts(uid: int, brand: str) -> dict[int, dict]:
    """按系列汇总已拥有款式金额（款式参考价优先，缺省回退系列单盒参考价）。"""
    if not uid:
        return {}
    rows = db.query(
        """SELECT o.series_id,
                  SUM(CASE WHEN st.reference_price > 0 THEN st.reference_price
                           ELSE s.reference_price END) AS amount,
                  SUM(CASE WHEN st.reference_price > 0 THEN 1 ELSE 0 END) AS priced_count,
                  SUM(CASE WHEN st.reference_price > 0 THEN 0 ELSE 1 END) AS estimated_count
             FROM catalog_ownership o
             JOIN catalog_style st ON st.id = o.style_id
             JOIN catalog_series s ON s.id = st.series_id
            WHERE o.user_id = %s AND o.brand = %s
            GROUP BY o.series_id""",
        (uid, brand),
    )
    return {
        int(row["series_id"]): {
            "amount": round(float(row["amount"] or 0), 2),
            "pricedCount": int(row["priced_count"] or 0),
            "estimatedCount": int(row["estimated_count"] or 0),
        }
        for row in rows or []
    }


def _wishlist_ids(uid: int, brand: str) -> list[int]:
    """当前用户在指定品牌下加入心愿单的系列 ID 列表。"""
    if not uid:
        return []
    rows = db.query(
        "SELECT series_id FROM catalog_wishlist WHERE user_id = %s AND brand = %s",
        (uid, brand),
    )
    return [int(row["series_id"]) for row in rows or []]


def _percent(part: int, total: int) -> float:
    return round(part * 100.0 / total, 2) if total else 0.0


def _price(value) -> float:
    """参考价统一收敛为非负、两位小数的元值。"""
    try:
        price = float(value or 0)
    except (TypeError, ValueError):
        return 0.0
    return round(min(999999.99, max(0.0, price)), 2)


def _summary(brand: str, uid: int = 0) -> dict:
    row = db.query(
        """SELECT COUNT(*) AS seriesCount,
                  COALESCE(SUM(style_count), 0) AS styleCount,
                  COALESCE(SUM(secret_count), 0) AS secretCount,
                  COALESCE(SUM(has_official_art), 0) AS officialArtSeries,
                  COALESCE(SUM(is_on_sale), 0) AS onSaleSeries,
                  COUNT(DISTINCT ip_category) AS ipCount
             FROM catalog_series WHERE brand = %s""",
        (brand,), one=True,
    ) or {}
    art_row = db.query(
        "SELECT COUNT(*) AS c FROM catalog_style WHERE brand = %s AND art_url <> ''",
        (brand,), one=True,
    ) or {}
    category_rows = db.query(
        """SELECT ip_category AS name, COUNT(*) AS count
             FROM catalog_series WHERE brand = %s AND ip_category <> ''
            GROUP BY ip_category""",
        (brand,),
    ) or []
    category_counts: dict[str, int] = {}
    for row in category_rows:
        name = normalize_ip_category(row["name"], brand)
        category_counts[name] = category_counts.get(name, 0) + int(row["count"] or 0)
    categories = [{"name": name, "count": category_counts[name]}
                  for name in ordered_ip_categories(category_counts)]
    owned_map = _owned_progress(uid, brand)
    amount_map = _owned_amounts(uid, brand)
    owned_style_count = sum(owned_map.values())
    owned_amount = round(sum(item["amount"] for item in amount_map.values()), 2)
    owned_priced_count = sum(item["pricedCount"] for item in amount_map.values())
    owned_estimated_count = sum(item["estimatedCount"] for item in amount_map.values())
    complete_series = db.query(
        """SELECT COUNT(*) AS c FROM (
             SELECT s.id FROM catalog_series s
              JOIN catalog_style st ON st.series_id = s.id
              LEFT JOIN catalog_ownership o
                ON o.style_id = st.id AND o.user_id = %s
             WHERE s.brand = %s
             GROUP BY s.id
             HAVING COUNT(st.id) > 0 AND COUNT(o.id) = COUNT(st.id)
           ) t""",
        (uid, brand), one=True,
    ) if uid else {}
    wishlist_count = db.query(
        "SELECT COUNT(*) AS c FROM catalog_wishlist WHERE user_id = %s AND brand = %s",
        (uid, brand), one=True,
    ) if uid else {}
    return {
        "brand": brand,
        "brandLabel": BRAND_LABELS[brand],
        "seriesCount": int(row.get("seriesCount") or 0),
        "styleCount": int(row.get("styleCount") or 0),
        "secretCount": int(row.get("secretCount") or 0),
        "officialArtSeries": int(row.get("officialArtSeries") or 0),
        "styleArtCount": int(art_row.get("c") or 0),
        "onSaleSeries": int(row.get("onSaleSeries") or 0),
        "ipCount": int(row.get("ipCount") or 0),
        "ownedStyleCount": owned_style_count,
        "ownedSeriesCount": len(owned_map),
        "completeSeriesCount": int((complete_series or {}).get("c") or 0),
        "ownedReferenceValue": owned_amount,
        "ownedPricedCount": owned_priced_count,
        "ownedEstimatedCount": owned_estimated_count,
        "wishlistCount": int((wishlist_count or {}).get("c") or 0),
        "progress": _percent(owned_style_count, int(row.get("styleCount") or 0)),
        "categories": categories or [],
    }


def _series_filters(brand: str, uid: int = 0) -> tuple[str, list]:
    where, args = ["s.brand = %s"], [brand]
    ip = str(request.args.get("ip") or "").strip()
    if ip and ip != "全部":
        where.append("s.ip_category = %s")
        args.append(ip)
    if _bool_arg("onlySecret"):
        where.append("s.secret_count > 0")
    if _bool_arg("onlySale"):
        where.append("s.is_on_sale = 1")
    if _bool_arg("onlyArt"):
        where.append("s.has_official_art = 1")
    if _bool_arg("onlyOwned") and uid:
        where.append("EXISTS (SELECT 1 FROM catalog_ownership o WHERE o.series_id = s.id AND o.user_id = %s)")
        args.append(uid)
    unfinished = ("EXISTS (SELECT 1 FROM catalog_style st "
                  "LEFT JOIN catalog_ownership o ON o.style_id = st.id AND o.user_id = %s "
                  "WHERE st.series_id = s.id AND o.id IS NULL)")
    if _bool_arg("onlyComplete") and uid:
        where.append(f"EXISTS (SELECT 1 FROM catalog_style st WHERE st.series_id = s.id) AND NOT {unfinished}")
        args.append(uid)
    if _bool_arg("onlyUnfinished") and uid:
        where.append(unfinished)
        args.append(uid)
    if _bool_arg("onlyWishlist") and uid:
        where.append("EXISTS (SELECT 1 FROM catalog_wishlist w WHERE w.series_id = s.id AND w.user_id = %s)")
        args.append(uid)
    keyword = str(request.args.get("keyword") or "").strip().lower()
    if keyword:
        where.append("""(
            LOWER(s.title) LIKE %s OR LOWER(s.ip_category) LIKE %s
            OR EXISTS (SELECT 1 FROM catalog_style st
                        WHERE st.series_id = s.id
                          AND (LOWER(st.style_name) LIKE %s OR LOWER(st.style_en) LIKE %s
                               OR LOWER(st.weight) LIKE %s))
        )""")
        like = f"%{keyword}%"
        args.extend([like, like, like, like, like])
    return " AND ".join(where), args


def _with_progress(item: dict, owned_map: dict[int, int], amount_map: dict[int, dict] | None = None) -> dict:
    owned = int(owned_map.get(item["id"], 0))
    style_count = int(item.get("styleCount") or 0)
    item["ownedCount"] = owned
    item["ownedAmount"] = round(float((amount_map or {}).get(item["id"], {}).get("amount") or 0), 2)
    item["progress"] = _percent(owned, style_count)
    item["isComplete"] = style_count > 0 and owned >= style_count
    return item


def _series_row(row: dict) -> dict:
    row = dict(row)
    try:
        sources = json.loads(row.pop("sourcesJson") or "[]")
    except (TypeError, ValueError):
        sources = []
    row["sources"] = sources if isinstance(sources, list) else []
    for key in ("isOnSale", "hasOfficialArt", "isIpPlaceholder"):
        row[key] = bool(row[key])
    for key in ("referencePrice", "boxPrice"):
        row[key] = float(row.get(key) or 0)
    return row


SERIES_COLUMNS = """s.id, s.brand, s.series_no AS seriesNo, s.series_key AS seriesKey,
    s.title, s.ip_category AS ipCategory, s.generation AS generation, s.is_on_sale AS isOnSale,
    s.has_official_art AS hasOfficialArt, s.is_ip_placeholder AS isIpPlaceholder,
    s.cover_art AS coverArt, s.cover_origin AS coverOrigin,
    s.sources_json AS sourcesJson, s.release_date AS releaseDate,
    s.style_count AS styleCount, s.secret_count AS secretCount,
    s.reference_price AS referencePrice, s.box_price AS boxPrice"""


def _styles_of(series_ids: list[int]) -> dict[int, list[dict]]:
    style_map: dict[int, list[dict]] = {}
    if not series_ids:
        return style_map
    placeholders = ",".join(["%s"] * len(series_ids))
    styles = db.query(
        f"""SELECT id, series_id AS seriesId, style_no AS styleNo, style_name AS styleName,
                   style_en AS styleEn, weight, is_secret AS isSecret, art_url AS artUrl,
                   reference_price AS referencePrice
              FROM catalog_style
             WHERE series_id IN ({placeholders})
             ORDER BY series_id, style_no""",
        series_ids,
    )
    for style in styles or []:
        style_map.setdefault(style["seriesId"], []).append({
            "id": style["id"],
            "styleNo": style["styleNo"],
            "styleName": style["styleName"],
            "styleEn": style["styleEn"],
            "weight": style["weight"],
            "isSecret": bool(style["isSecret"]),
            "artUrl": style["artUrl"],
            "referencePrice": float(style["referencePrice"] or 0),
        })
    return style_map


@bp.get("/summary")
@require_login
def summary():
    """品牌维度的统计与 IP 分类（筛选栏与统计卡）。"""
    brand = _brand()
    denied = _guard("list", brand)
    if denied:
        return denied
    return ok(_summary(brand, _user_id()))


@bp.get("/series")
@require_login
def list_series():
    """系列分页列表，按关键字 / IP / 隐藏款 / 在售 / 官方图 / 收集进度筛选，附带款式明细。"""
    brand = _brand()
    denied = _guard("list", brand)
    if denied:
        return denied
    try:
        page = max(1, int(request.args.get("page") or 1))
        size = min(100, max(1, int(request.args.get("pageSize") or 12)))
    except ValueError:
        return fail("分页参数无效", 400)
    uid = _user_id()
    cond, args = _series_filters(brand, uid)
    total = db.query(f"SELECT COUNT(*) AS c FROM catalog_series s WHERE {cond}", args, one=True)["c"]
    rows = db.query(
        f"SELECT {SERIES_COLUMNS} FROM catalog_series s WHERE {cond} "
        "ORDER BY s.series_no LIMIT %s OFFSET %s",
        args + [size, (page - 1) * size],
    )
    style_map = _styles_of([row["id"] for row in rows or []])
    owned_map = _owned_progress(uid, brand)
    amount_map = _owned_amounts(uid, brand)
    items = []
    for row in rows or []:
        item = _with_progress(_series_row(row), owned_map, amount_map)
        item["styles"] = style_map.get(item["id"], [])
        items.append(item)
    return ok({
        "items": items, "total": total, "page": page, "pageSize": size,
        "ownedStyleIds": _owned_ids(uid, brand),
        "wishlistSeriesIds": _wishlist_ids(uid, brand),
        "summary": _summary(brand, uid),
    })


@bp.get("/series/<int:series_id>")
@require_login
def get_series(series_id: int):
    """系列详情（含款式明细与个人拥有进度）。"""
    row = db.query(f"SELECT {SERIES_COLUMNS} FROM catalog_series s WHERE s.id = %s", (series_id,), one=True)
    if not row:
        return fail("系列不存在", 404)
    denied = _guard("list", row["brand"])
    if denied:
        return denied
    uid = _user_id()
    item = _with_progress(
        _series_row(row), _owned_progress(uid, row["brand"]), _owned_amounts(uid, row["brand"]),
    )
    item["styles"] = _styles_of([series_id]).get(series_id, [])
    item["ownedStyleIds"] = _owned_ids(uid, row["brand"])
    item["isWishlisted"] = series_id in _wishlist_ids(uid, row["brand"])
    return ok(item)


def _series_fields(payload: dict, brand: str, existing=None) -> tuple[dict, str | None]:
    title = str(payload.get("title") or (existing or {}).get("title") or "").strip()
    if not title:
        return {}, "系列名称不能为空"
    series_no = _int(payload.get("seriesNo"), 0) or _int((existing or {}).get("seriesNo"), 0)
    if not series_no:
        max_row = db.query(
            "SELECT COALESCE(MAX(series_no), 0) AS m FROM catalog_series WHERE brand = %s",
            (brand,), one=True,
        ) or {}
        series_no = int(max_row.get("m") or 0) + 1
    sources = payload.get("sources", (existing or {}).get("sources", []))
    if isinstance(sources, str):
        try:
            sources = json.loads(sources)
        except ValueError:
            sources = [sources]
    if not isinstance(sources, list):
        sources = []
    return {
        "seriesNo": series_no,
        "seriesKey": str(payload.get("seriesKey") or (existing or {}).get("seriesKey")
                         or f"{brand}-{series_no}").strip(),
        "title": title[:255],
        "ipCategory": normalize_ip_category(
            str(payload.get("ipCategory") or (existing or {}).get("ipCategory") or "").strip()[:100],
            brand, series_no,
        ),
        "generation": str(payload.get("generation") or (existing or {}).get("generation") or "").strip()[:100],
        "isOnSale": int(_bool(payload.get("isOnSale", (existing or {}).get("isOnSale", False)))),
        "hasOfficialArt": int(_bool(payload.get("hasOfficialArt", (existing or {}).get("hasOfficialArt", False)))),
        "isIpPlaceholder": int(_bool(payload.get("isIpPlaceholder", (existing or {}).get("isIpPlaceholder", False)))),
        "coverArt": str(payload.get("coverArt") or (existing or {}).get("coverArt") or "")[:4096],
        "coverOrigin": str(payload.get("coverOrigin") or (existing or {}).get("coverOrigin") or "")[:120],
        "sourcesJson": json.dumps(sources, ensure_ascii=False)[:500],
        "releaseDate": str(payload.get("releaseDate") or (existing or {}).get("releaseDate") or "")[:40],
        "referencePrice": _price(payload.get("referencePrice", (existing or {}).get("referencePrice", 0))),
        "boxPrice": _price(payload.get("boxPrice", (existing or {}).get("boxPrice", 0))),
    }, None


@bp.post("/series")
@require_login
def create_series():
    """新增系列；可同时携带 styles 数组初始化款式明细。"""
    payload = _body()
    brand = str(payload.get("brand") or _brand()).strip().lower()
    if brand not in BRANDS:
        return fail("无效的品牌标识", 400)
    denied = _guard("manage", brand)
    if denied:
        return denied
    fields, err = _series_fields(payload, brand)
    if err:
        return fail(err, 400)
    try:
        db.execute(
            """INSERT INTO catalog_series
               (brand, series_no, series_key, title, ip_category, generation, is_on_sale,
                has_official_art, is_ip_placeholder, cover_art, cover_origin,
                sources_json, release_date, style_count, secret_count,
                reference_price, box_price)
               VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,0,0,%s,%s)""",
            (brand, fields["seriesNo"], fields["seriesKey"], fields["title"],
             fields["ipCategory"], fields["generation"], fields["isOnSale"], fields["hasOfficialArt"],
             fields["isIpPlaceholder"], fields["coverArt"], fields["coverOrigin"],
             fields["sourcesJson"], fields["releaseDate"],
             fields["referencePrice"], fields["boxPrice"]),
        )
        series_id = db.query(
            "SELECT id FROM catalog_series WHERE brand=%s AND series_no=%s",
            (brand, fields["seriesNo"]), one=True,
        )["id"]
        for idx, style in enumerate(payload.get("styles") or [], 1):
            name = str(style.get("styleName") or "").strip()
            if not name:
                continue
            secret = style.get("isSecret")
            if secret is None:
                secret = bool(SECRET_RE.search(name))
            db.execute(
                """INSERT INTO catalog_style
                   (brand, series_id, style_no, style_name, style_en, weight, is_secret, art_url,
                    reference_price)
                   VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                (brand, series_id, idx, name[:255], str(style.get("styleEn") or "")[:255],
                 str(style.get("weight") or "")[:40], int(_bool(secret)),
                 str(style.get("artUrl") or "")[:2048], _price(style.get("referencePrice"))),
            )
        _sync_counts(series_id, brand)
    except Exception as exc:
        return fail(f"新增系列失败：{exc}", 400)
    return ok({"id": series_id, **fields})


@bp.put("/series/<int:series_id>")
@require_login
def update_series(series_id: int):
    """修改系列元数据；带 styles 时同事务重建款式明细。"""
    existing = db.query("SELECT * FROM catalog_series WHERE id = %s", (series_id,), one=True)
    if not existing:
        return fail("系列不存在", 404)
    denied = _guard("manage", existing["brand"])
    if denied:
        return denied
    payload = _body()
    fields, err = _series_fields(payload, existing["brand"], existing)
    if err:
        return fail(err, 400)
    if payload.get("styles") is not None:
        styles = payload["styles"]
        if not isinstance(styles, list) or len(styles) > 200:
            return fail("款式列表无效（最多 200 款）", 400)
    try:
        db.execute(
            """UPDATE catalog_series SET
                 series_no=%s, series_key=%s, title=%s, ip_category=%s, generation=%s,
                 is_on_sale=%s, has_official_art=%s, is_ip_placeholder=%s,
                 cover_art=%s, cover_origin=%s, sources_json=%s, release_date=%s,
                 reference_price=%s, box_price=%s
               WHERE id=%s""",
            (fields["seriesNo"], fields["seriesKey"], fields["title"], fields["ipCategory"],
             fields["generation"],
             fields["isOnSale"], fields["hasOfficialArt"], fields["isIpPlaceholder"],
             fields["coverArt"], fields["coverOrigin"], fields["sourcesJson"],
             fields["releaseDate"], fields["referencePrice"], fields["boxPrice"], series_id),
        )
        if payload.get("styles") is not None:
            db.execute("DELETE FROM catalog_ownership WHERE series_id = %s", (series_id,))
            db.execute("DELETE FROM catalog_style WHERE series_id = %s", (series_id,))
            for idx, style in enumerate(payload["styles"], 1):
                name = str(style.get("styleName") or "").strip()
                if not name:
                    continue
                secret = style.get("isSecret")
                if secret is None:
                    secret = bool(SECRET_RE.search(name))
                db.execute(
                    """INSERT INTO catalog_style
                       (brand, series_id, style_no, style_name, style_en, weight, is_secret, art_url,
                        reference_price)
                       VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                    (existing["brand"], series_id, idx, name[:255],
                     str(style.get("styleEn") or "")[:255], str(style.get("weight") or "")[:40],
                     int(_bool(secret)), str(style.get("artUrl") or "")[:2048],
                     _price(style.get("referencePrice"))),
                )
        _sync_counts(series_id, existing["brand"])
    except Exception as exc:
        return fail(f"修改系列失败：{exc}", 400)
    return ok({"id": series_id, **fields})


@bp.delete("/series/<int:series_id>")
@require_login
def delete_series(series_id: int):
    """删除系列及其全部款式。"""
    existing = db.query("SELECT brand FROM catalog_series WHERE id = %s", (series_id,), one=True)
    if not existing:
        return fail("系列不存在", 404)
    denied = _guard("manage", existing["brand"])
    if denied:
        return denied
    db.execute("DELETE FROM catalog_wishlist WHERE series_id = %s", (series_id,))
    db.execute("DELETE FROM catalog_ownership WHERE series_id = %s", (series_id,))
    db.execute("DELETE FROM catalog_style WHERE series_id = %s", (series_id,))
    db.execute("DELETE FROM catalog_series WHERE id = %s", (series_id,))
    return ok({"id": series_id})


# =====================================================================
# 款式明细 CRUD（在点选系列的款式管理弹窗内由 tvue-crud 承载）
# =====================================================================

STYLE_COLUMNS = """id, series_id AS seriesId, style_no AS styleNo, style_name AS styleName,
    style_en AS styleEn, weight, is_secret AS isSecret, art_url AS artUrl,
    reference_price AS referencePrice"""


def _style_row(row: dict) -> dict:
    row = dict(row)
    row["isSecret"] = bool(row["isSecret"])
    row["referencePrice"] = float(row["referencePrice"] or 0)
    return row


@bp.get("/styles")
@require_login
def list_styles():
    series_id = _int(request.args.get("seriesId"), 0)
    series = db.query("SELECT brand FROM catalog_series WHERE id = %s", (series_id,), one=True)
    if not series:
        return fail("系列不存在", 404)
    denied = _guard("list", series["brand"])
    if denied:
        return denied
    page = max(1, _int(request.args.get("page"), 1))
    size = min(100, max(1, _int(request.args.get("pageSize"), 10)))
    where, args = ["series_id = %s"], [series_id]
    keyword = str(request.args.get("keyword") or "").strip().lower()
    if keyword:
        where.append("(LOWER(style_name) LIKE %s OR LOWER(style_en) LIKE %s)")
        args.extend([f"%{keyword}%", f"%{keyword}%"])
    if _bool_arg("onlySecret"):
        where.append("is_secret = 1")
    cond = " AND ".join(where)
    total = db.query(f"SELECT COUNT(*) AS c FROM catalog_style WHERE {cond}", args, one=True)["c"]
    rows = db.query(
        f"SELECT {STYLE_COLUMNS} FROM catalog_style WHERE {cond} "
        "ORDER BY style_no LIMIT %s OFFSET %s",
        args + [size, (page - 1) * size],
    )
    return ok({"items": [_style_row(row) for row in rows or []],
               "total": total, "page": page, "pageSize": size})


@bp.post("/styles")
@require_login
def create_style():
    payload = _body()
    series_id = _int(payload.get("seriesId"), 0)
    series = db.query("SELECT brand FROM catalog_series WHERE id = %s", (series_id,), one=True)
    if not series:
        return fail("系列不存在", 404)
    denied = _guard("manage", series["brand"])
    if denied:
        return denied
    name = str(payload.get("styleName") or "").strip()
    if not name:
        return fail("款式名称不能为空", 400)
    row = db.query("SELECT COALESCE(MAX(style_no), 0) AS m FROM catalog_style WHERE series_id = %s",
                   (series_id,), one=True) or {}
    style_no = _int(payload.get("styleNo"), 0) or int(row.get("m") or 0) + 1
    secret = payload.get("isSecret")
    if secret is None:
        secret = bool(SECRET_RE.search(name))
    try:
        db.execute(
            """INSERT INTO catalog_style
               (brand, series_id, style_no, style_name, style_en, weight, is_secret, art_url,
                reference_price)
               VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
            (series["brand"], series_id, style_no, name[:255],
             str(payload.get("styleEn") or "")[:255], str(payload.get("weight") or "")[:40],
             int(_bool(secret)), str(payload.get("artUrl") or "")[:2048],
             _price(payload.get("referencePrice"))),
        )
        _sync_counts(series_id, series["brand"])
    except Exception as exc:
        return fail(f"新增款式失败：{exc}", 400)
    return ok({"seriesId": series_id, "styleNo": style_no, "styleName": name})


@bp.put("/styles/<int:style_id>")
@require_login
def update_style(style_id: int):
    existing = db.query("SELECT * FROM catalog_style WHERE id = %s", (style_id,), one=True)
    if not existing:
        return fail("款式不存在", 404)
    series = db.query("SELECT brand FROM catalog_series WHERE id = %s", (existing["series_id"],), one=True)
    if not series:
        return fail("系列不存在", 404)
    denied = _guard("manage", series["brand"])
    if denied:
        return denied
    payload = _body()
    name = str(payload.get("styleName") or existing["style_name"] or "").strip()
    if not name:
        return fail("款式名称不能为空", 400)
    secret = payload.get("isSecret", existing["is_secret"])
    try:
        db.execute(
            """UPDATE catalog_style SET style_no=%s, style_name=%s, style_en=%s,
                      weight=%s, is_secret=%s, art_url=%s, reference_price=%s WHERE id=%s""",
            (_int(payload.get("styleNo"), existing["style_no"]), name[:255],
             str(payload.get("styleEn", existing["style_en"]) or "")[:255],
             str(payload.get("weight", existing["weight"]) or "")[:40],
             int(_bool(secret)),
             str(payload.get("artUrl", existing["art_url"]) or "")[:2048],
             _price(payload.get("referencePrice", existing["reference_price"])), style_id),
        )
        _sync_counts(existing["series_id"], series["brand"])
    except Exception as exc:
        return fail(f"修改款式失败：{exc}", 400)
    return ok({"id": style_id, "styleName": name})


@bp.delete("/styles/<int:style_id>")
@require_login
def delete_style(style_id: int):
    existing = db.query("SELECT series_id FROM catalog_style WHERE id = %s", (style_id,), one=True)
    if not existing:
        return fail("款式不存在", 404)
    series = db.query("SELECT brand FROM catalog_series WHERE id = %s", (existing["series_id"],), one=True)
    if not series:
        return fail("系列不存在", 404)
    denied = _guard("manage", series["brand"])
    if denied:
        return denied
    db.execute("DELETE FROM catalog_ownership WHERE style_id = %s", (style_id,))
    db.execute("DELETE FROM catalog_style WHERE id = %s", (style_id,))
    _sync_counts(existing["series_id"], series["brand"])
    return ok({"id": style_id})


# =====================================================================
# 个人收藏进度：款式级「是否拥有」与整套快捷标记
# =====================================================================

@bp.get("/ownership")
@require_login
def get_ownership():
    """当前用户的已拥有款式 ID 与品牌进度统计。"""
    brand = _brand()
    denied = _guard("list", brand)
    if denied:
        return denied
    uid = _user_id()
    return ok({"brand": brand, "ownedStyleIds": _owned_ids(uid, brand), "summary": _summary(brand, uid)})


@bp.post("/ownership")
@require_login
def set_ownership():
    """切换单款「已拥有」状态；按 catalog:<brand>:list 收口到当前登录用户。"""
    payload = _body()
    style_id = _int(payload.get("styleId"), 0)
    owned = _bool(payload.get("owned", True))
    style = db.query("SELECT brand, series_id FROM catalog_style WHERE id = %s", (style_id,), one=True)
    if not style:
        return fail("款式不存在", 404)
    denied = _guard("list", style["brand"])
    if denied:
        return denied
    uid = _user_id()
    if owned:
        db.execute(
            """INSERT IGNORE INTO catalog_ownership (user_id, brand, series_id, style_id)
               VALUES (%s, %s, %s, %s)""",
            (uid, style["brand"], style["series_id"], style_id),
        )
    else:
        db.execute("DELETE FROM catalog_ownership WHERE user_id = %s AND style_id = %s", (uid, style_id))
    return ok({
        "styleId": style_id, "owned": owned,
        "ownedStyleIds": _owned_ids(uid, style["brand"]),
        "summary": _summary(style["brand"], uid),
    })


@bp.post("/ownership/batch")
@require_login
def set_ownership_batch():
    """整体系列一键标记 / 取消「已拥有」。"""
    payload = _body()
    series_id = _int(payload.get("seriesId"), 0)
    owned = _bool(payload.get("owned", True))
    series = db.query("SELECT brand FROM catalog_series WHERE id = %s", (series_id,), one=True)
    if not series:
        return fail("系列不存在", 404)
    denied = _guard("list", series["brand"])
    if denied:
        return denied
    uid = _user_id()
    if owned:
        db.execute(
            """INSERT IGNORE INTO catalog_ownership (user_id, brand, series_id, style_id)
               SELECT %s, st.brand, st.series_id, st.id FROM catalog_style st
                WHERE st.series_id = %s""",
            (uid, series_id),
        )
    else:
        db.execute("DELETE FROM catalog_ownership WHERE user_id = %s AND series_id = %s", (uid, series_id))
    return ok({
        "seriesId": series_id, "owned": owned,
        "ownedStyleIds": _owned_ids(uid, series["brand"]),
        "summary": _summary(series["brand"], uid),
    })


# =====================================================================
# 个人心愿单：系列级「加入 / 移出心愿单」
# =====================================================================

@bp.get("/wishlist")
@require_login
def get_wishlist():
    """当前用户的心愿单系列 ID 与品牌统计。"""
    brand = _brand()
    denied = _guard("list", brand)
    if denied:
        return denied
    uid = _user_id()
    return ok({"brand": brand, "wishlistSeriesIds": _wishlist_ids(uid, brand),
               "summary": _summary(brand, uid)})


@bp.post("/wishlist")
@require_login
def set_wishlist():
    """切换单系列「心愿单」状态；按 catalog:<brand>:list 收口到当前登录用户。"""
    payload = _body()
    series_id = _int(payload.get("seriesId"), 0)
    wishlisted = _bool(payload.get("wishlisted", True))
    series = db.query("SELECT brand FROM catalog_series WHERE id = %s", (series_id,), one=True)
    if not series:
        return fail("系列不存在", 404)
    denied = _guard("list", series["brand"])
    if denied:
        return denied
    uid = _user_id()
    if wishlisted:
        db.execute(
            """INSERT IGNORE INTO catalog_wishlist (user_id, brand, series_id)
               VALUES (%s, %s, %s)""",
            (uid, series["brand"], series_id),
        )
    else:
        db.execute(
            "DELETE FROM catalog_wishlist WHERE user_id = %s AND series_id = %s",
            (uid, series_id),
        )
    return ok({
        "seriesId": series_id, "wishlisted": wishlisted,
        "wishlistSeriesIds": _wishlist_ids(uid, series["brand"]),
        "summary": _summary(series["brand"], uid),
    })
