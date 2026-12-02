"""收费闭环接口：收费项目 / 账单 / 收费记录 / 欠费统计。

路由前缀 /api/billing：
  GET    /billing/<resource>            分页列表
  GET    /billing/options/<resource>    级联下拉候选（项目/房屋/业主/收费项目）
  POST   /billing/<resource>            新增
  PUT    /billing/<resource>/<id>       编辑
  DELETE /billing/<resource>/<id>       删除
  POST   /billing/bills/generate        按账期批量生成账单
  POST   /billing/payments/collect      收款核销（写入收费记录并回写账单）
  GET    /billing/overdue               欠费统计与明细

全部资源共用 property:billing:* 权限码与「项目 dept_id」数据范围。
"""
from datetime import date, datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP

from flask import Blueprint, g, request

import db
from core.audit import record_operate

from ..auth import require_login
from ..common import (
    as_number, dept_allowed, like, page_args, payload_fields,
    require_perm, scope_where, serialize_row,
)
from ..responses import fail, ok

bp = Blueprint("property_billing", __name__, url_prefix="/api/billing")

MONEY = Decimal("0.01")

FEE_ITEM = {
    "label": "收费项目", "table": "prop_fee_item", "alias": "f",
    "code_field": "fee_code", "name_field": "fee_name",
    "fields": (
        "community_id", "fee_code", "fee_name", "fee_type", "charge_mode",
        "unit_price", "price_unit", "area_based", "status", "remark",
    ),
    "required": ("community_id", "fee_code", "fee_name"),
    "search_fields": ("fee_code", "fee_name"),
    "filters": {"feeType": "fee_type", "chargeMode": "charge_mode"},
}
BILL = {
    "label": "账单", "table": "prop_bill", "alias": "b",
    "fields": (
        "community_id", "room_id", "owner_id", "fee_item_id", "billing_period",
        "period_start", "period_end", "charge_amount", "discount_amount",
        "receivable_amount", "due_date", "bill_status", "remark",
    ),
    "required": ("community_id", "room_id", "fee_item_id", "billing_period", "receivable_amount"),
    "search_fields": ("bill_no", "billing_period"),
    "filters": {"billStatus": "bill_status", "billingPeriod": "billing_period"},
}
PAYMENT = {
    "label": "收费记录", "table": "prop_payment", "alias": "p",
    "fields": (
        "bill_id", "community_id", "room_id", "owner_id", "amount",
        "pay_method", "paid_at", "payee", "remark",
    ),
    "required": ("bill_id", "amount"),
    "search_fields": ("payment_no", "payee"),
    "filters": {"payMethod": "pay_method"},
}
RESOURCES = {"feeItems": FEE_ITEM, "bills": BILL, "payments": PAYMENT}

FROM_SQL = {
    "feeItems": "FROM prop_fee_item f JOIN prop_community c ON c.id = f.community_id",
    "bills": (
        "FROM prop_bill b JOIN prop_community c ON c.id = b.community_id"
        " LEFT JOIN prop_room r ON r.id = b.room_id"
        " LEFT JOIN prop_owner o ON o.id = b.owner_id"
        " LEFT JOIN prop_fee_item f ON f.id = b.fee_item_id"
    ),
    "payments": (
        "FROM prop_payment p JOIN prop_community c ON c.id = p.community_id"
        " LEFT JOIN prop_bill b ON b.id = p.bill_id"
    ),
}
SELECT_SQL = {
    "feeItems": "SELECT f.*, c.community_name AS communityName",
    "bills": (
        "SELECT b.*, c.community_name AS communityName, r.room_name AS roomName,"
        " o.owner_name AS ownerName, f.fee_name AS feeName"
    ),
    "payments": (
        "SELECT p.*, c.community_name AS communityName, b.bill_no AS billNo,"
        " b.billing_period AS billPeriod"
    ),
}

ALIAS = {"feeItems": "f", "bills": "b", "payments": "p"}
INT_FIELDS = {"community_id", "room_id", "owner_id", "fee_item_id", "bill_id"}
BOOL_FIELDS = {"status", "area_based"}
MONEY_FIELDS = {"unit_price", "charge_amount", "discount_amount", "receivable_amount", "amount"}
DATE_FIELDS = {"period_start", "period_end", "due_date"}


def _config(resource):
    config = RESOURCES.get(resource)
    return (config, None) if config else (None, fail(f"未知资源：{resource}", 404))


def _where(resource, args, extra=()):
    alias = ALIAS[resource]
    config = RESOURCES[resource]
    clause, params = scope_where("c")
    parts, values = [clause], list(params)
    keyword = (args.get("keyword") or "").strip()
    if keyword:
        fields = [f"{alias}.{field} LIKE %s" for field in config["search_fields"]]
        parts.append("(" + " OR ".join(fields) + ")")
        values.extend([like(keyword) for _ in fields])
    filters = dict(config["filters"])
    filters.setdefault("status", "status")
    for arg_name, column in filters.items():
        raw = args.get(arg_name)
        if raw is None or str(raw).strip() == "":
            continue
        parts.append(f"{alias}.{column} = %s")
        values.append(int(raw) if column in ("status", "area_based") else str(raw).strip())
    for column, arg_name in (
        ("community_id", "communityId"), ("room_id", "roomId"),
        ("bill_id", "billId"), ("fee_item_id", "feeItemId"),
    ):
        raw = args.get(arg_name)
        if raw not in (None, "", "0"):
            parts.append(f"{alias}.{column} = %s")
            values.append(as_number(raw, 0))
    for column, value in extra:
        if value in (None, "", 0):
            continue
        parts.append(f"{alias}.{column} = %s")
        values.append(value)
    return " AND ".join(parts), values


def _normalize(config, data):
    payload = payload_fields(data, config["fields"])
    for field in config["fields"]:
        value = payload.get(field)
        if value is None:
            continue
        if field in INT_FIELDS:
            payload[field] = as_number(value, 0)
        elif field in BOOL_FIELDS:
            payload[field] = 1 if value else 0
        elif field in MONEY_FIELDS:
            try:
                payload[field] = Decimal(str(value)).quantize(MONEY, rounding=ROUND_HALF_UP)
            except Exception:  # noqa: BLE001
                payload[field] = Decimal("0.00")
        elif field in DATE_FIELDS:
            payload[field] = str(value)[:10] or None
        elif isinstance(value, str):
            payload[field] = value.strip()
    return payload


def _validate_required(config, payload):
    for field in config["required"]:
        value = payload.get(field)
        if value is None:
            return fail(f"请填写{field}")
        if isinstance(value, str) and not value.strip():
            return fail(f"请填写{field}")
        if field.endswith("_id") and as_number(value, 0) <= 0:
            return fail(f"请选择{field}")
    return None


def _in_scope_community(community_id):
    clause, params = scope_where("c")
    return bool(db.query(
        f"SELECT c.id FROM prop_community c WHERE c.id = %s AND {clause}",
        [as_number(community_id, 0)] + params, one=True,
    ))


def _related_community(resource, record_id):
    table = RESOURCES[resource]["table"]
    row = db.query(f"SELECT community_id FROM {table} WHERE id = %s", (record_id,), one=True)
    return as_number(row["community_id"], 0) if row else 0


def _check_relations(resource, payload, exclude_id=0):
    """校验项目、房屋、业主、收费项目之间的关系与数据范围。"""
    community_id = as_number(payload.get("community_id"), 0)
    if not community_id:
        if resource == "feeItems":
            return fail("请选择所属项目")
        return None
    if not _in_scope_community(community_id):
        return fail("所属项目不在数据范围内")
    room_id = as_number(payload.get("room_id"), 0)
    if room_id:
        room = db.query("SELECT community_id FROM prop_room WHERE id = %s", (room_id,), one=True)
        if not room or as_number(room["community_id"], 0) != community_id:
            return fail("所选房屋不属于该项目")
    owner_id = as_number(payload.get("owner_id"), 0)
    if owner_id:
        owner = db.query("SELECT community_id FROM prop_owner WHERE id = %s", (owner_id,), one=True)
        if not owner or as_number(owner["community_id"], 0) != community_id:
            return fail("所选业主不属于该项目")
    fee_item_id = as_number(payload.get("fee_item_id"), 0)
    if fee_item_id:
        fee = db.query("SELECT community_id FROM prop_fee_item WHERE id = %s", (fee_item_id,), one=True)
        if not fee or as_number(fee["community_id"], 0) != community_id:
            return fail("所选收费项目不属于该项目")
    return None


def _get_row(resource, record_id):
    clause, params = scope_where("c")
    return db.query(
        f"{SELECT_SQL[resource]} {FROM_SQL[resource]}"
        f" WHERE {ALIAS[resource]}.id = %s AND {clause}",
        [record_id] + params, one=True,
    )


def _duplicate(resource, payload, exclude_id=0):
    config = RESOURCES[resource]
    if "code_field" not in config:
        return False
    alias = config["alias"]
    sql = (
        f"SELECT {alias}.id FROM {config['table']} {alias}"
        f" JOIN prop_community c ON c.id = {alias}.community_id"
        f" WHERE {alias}.{config['code_field']} = %s AND {alias}.community_id = %s"
    )
    values = [str(payload.get(config["code_field"]) or "").strip(), as_number(payload.get("community_id"), 0)]
    if exclude_id:
        sql += f" AND {alias}.id <> %s"
        values.append(exclude_id)
    sql += " LIMIT 1"
    return bool(db.query(sql, values, one=True))


@bp.get("/overdue")
@require_login
@require_perm("property:billing:list")
def overdue_report():
    """欠费统计：按账期/项目筛选的汇总与欠费明细（受数据范围约束）。"""
    clause, params = scope_where("c")
    period = (request.args.get("billingPeriod") or "").strip()
    extra_parts = []
    extra_params = list(params)
    if period:
        extra_parts.append("b.billing_period = %s")
        extra_params.append(period)
    community_id = request.args.get("communityId")
    if community_id not in (None, "", "0"):
        extra_parts.append("b.community_id = %s")
        extra_params.append(as_number(community_id, 0))
    extra_clause = "".join(f" AND {part}" for part in extra_parts)
    summary = db.query(
        "SELECT COALESCE(SUM(b.receivable_amount), 0) AS receivable,"
        " COALESCE(SUM(b.received_amount), 0) AS received,"
        " SUM(CASE WHEN b.bill_status IN ('UNPAID', 'PARTIAL') THEN 1 ELSE 0 END) AS overdue_count,"
        " COUNT(*) AS total_count"
        " FROM prop_bill b JOIN prop_community c ON c.id = b.community_id"
        f" WHERE {clause} AND b.bill_status <> 'VOID'{extra_clause}",
        extra_params, one=True,
    ) or {}
    page, page_size = page_args()
    rows = db.query(
        "SELECT b.id, b.bill_no, b.billing_period, b.receivable_amount, b.received_amount,"
        " b.due_date, b.bill_status, c.community_name AS communityName,"
        " r.room_name AS roomName, o.owner_name AS ownerName, f.fee_name AS feeName"
        " FROM prop_bill b JOIN prop_community c ON c.id = b.community_id"
        " LEFT JOIN prop_room r ON r.id = b.room_id"
        " LEFT JOIN prop_owner o ON o.id = b.owner_id"
        " LEFT JOIN prop_fee_item f ON f.id = b.fee_item_id"
        f" WHERE {clause} AND b.bill_status IN ('UNPAID', 'PARTIAL'){extra_clause}"
        " ORDER BY b.due_date, b.id LIMIT %s OFFSET %s",
        extra_params + [page_size, (page - 1) * page_size],
    )
    receivable = Decimal(str(summary.get("receivable") or 0))
    received = Decimal(str(summary.get("received") or 0))
    return ok({
        "receivable": float(receivable),
        "received": float(received),
        "outstanding": float(receivable - received),
        "collectionRate": float((received / receivable * 100).quantize(MONEY)) if receivable else 0,
        "overdueCount": int(summary.get("overdue_count") or 0),
        "totalCount": int(summary.get("total_count") or 0),
        "items": [serialize_row(row) for row in rows],
        "total": int(summary.get("overdue_count") or 0),
        "page": page,
        "pageSize": page_size,
    })


@bp.get("/options/<resource>")
@require_login
@require_perm("property:billing:list")
def billing_options(resource):
    if resource == "communities":
        clause, params = scope_where("c")
        rows = db.query(
            f"SELECT c.id AS value, c.community_name AS label FROM prop_community c"
            f" WHERE {clause} AND c.status = 1 ORDER BY c.id DESC LIMIT 200", params,
        )
    elif resource == "bills":
        clause, params = scope_where("c")
        rows = db.query(
            "SELECT b.id AS value, b.bill_no AS label FROM prop_bill b"
            " JOIN prop_community c ON c.id = b.community_id"
            f" WHERE {clause} AND b.bill_status <> 'VOID'"
            " ORDER BY b.id DESC LIMIT 200", params,
        )
    elif resource == "feeItems":
        clause, params = scope_where("c")
        community_id = request.args.get("communityId")
        extra = " AND f.community_id = %s" if community_id not in (None, "", "0") else ""
        rows = db.query(
            f"SELECT f.id AS value, f.fee_name AS label FROM prop_fee_item f"
            f" JOIN prop_community c ON c.id = f.community_id"
            f" WHERE {clause} AND f.status = 1{extra} ORDER BY f.id DESC LIMIT 200",
            params + ([as_number(community_id, 0)] if extra else []),
        )
    elif resource == "rooms":
        clause, params = scope_where("c")
        community_id = request.args.get("communityId")
        extra = " AND r.community_id = %s" if community_id not in (None, "", "0") else ""
        rows = db.query(
            f"SELECT r.id AS value, r.room_name AS label FROM prop_room r"
            f" JOIN prop_community c ON c.id = r.community_id"
            f" WHERE {clause} AND r.status = 1{extra} ORDER BY r.id DESC LIMIT 200",
            params + ([as_number(community_id, 0)] if extra else []),
        )
    elif resource == "owners":
        clause, params = scope_where("c")
        community_id = request.args.get("communityId")
        extra = " AND o.community_id = %s" if community_id not in (None, "", "0") else ""
        rows = db.query(
            f"SELECT o.id AS value, o.owner_name AS label FROM prop_owner o"
            f" JOIN prop_community c ON c.id = o.community_id"
            f" WHERE {clause} AND o.status = 1{extra} ORDER BY o.id DESC LIMIT 200",
            params + ([as_number(community_id, 0)] if extra else []),
        )
    else:
        return fail(f"未知选项资源：{resource}", 404)
    return ok([{"value": row["value"], "label": row["label"]} for row in rows])


@bp.get("/<resource>")
@require_login
@require_perm("property:billing:list")
def list_billing(resource):
    config, error = _config(resource)
    if error:
        return error
    page, page_size = page_args()
    where, values = _where(resource, request.args)
    sql_from = f"{FROM_SQL[resource]} WHERE {where}"
    total = db.query(f"SELECT COUNT(*) AS total {sql_from}", values, one=True)
    rows = db.query(
        f"{SELECT_SQL[resource]} {sql_from}"
        f" ORDER BY {ALIAS[resource]}.id DESC LIMIT %s OFFSET %s",
        values + [page_size, (page - 1) * page_size],
    )
    return ok({
        "items": [serialize_row(row) for row in rows],
        "total": int(total["total"]) if total else 0,
        "page": page,
        "pageSize": page_size,
    })


def _next_no(prefix):
    """生成业务单号：前缀 + 日期 + 4 位序号（同秒并发由唯一索引兜底）。"""
    stamp = datetime.now().strftime("%Y%m%d")
    like_no = f"{prefix}{stamp}%"
    row = db.query(
        "SELECT COUNT(*) AS total FROM prop_bill WHERE bill_no LIKE %s", (like_no,), one=True,
    ) if prefix == "BILL" else db.query(
        "SELECT COUNT(*) AS total FROM prop_payment WHERE payment_no LIKE %s", (like_no,), one=True,
    )
    seq = int(row["total"]) + 1 if row else 1
    return f"{prefix}{stamp}{seq:04d}"


@bp.post("/bills/generate")
@require_login
@require_perm("property:billing:create")
def generate_bills():
    """按账期批量生成账单：单价 × 面积（area_based）或固定单价。"""
    data = request.get_json(silent=True) or {}
    fee_item_id = as_number(data.get("feeItemId"), 0)
    period = str(data.get("billingPeriod") or "").strip()
    if not fee_item_id or not period or len(period) != 7:
        return fail("请选择收费项目并填写账期（YYYY-MM）")
    fee = db.query(
        "SELECT f.*, c.dept_id FROM prop_fee_item f"
        " JOIN prop_community c ON c.id = f.community_id WHERE f.id = %s",
        (fee_item_id,), one=True,
    )
    if not fee or not _in_scope_community(fee["community_id"]):
        return fail("收费项目不存在或不在数据范围内", 404)
    if not fee["status"]:
        return fail("收费项目已停用")
    try:
        period_start = date.fromisoformat(f"{period}-01")
    except ValueError:
        return fail("账期格式应为 YYYY-MM")
    month_after = period_start.month % 12 + 1
    year_after = period_start.year + (1 if period_start.month == 12 else 0)
    period_end = date(year_after, month_after, 1) - timedelta(days=1)
    due_date = str(data.get("dueDate") or period_end.isoformat())[:10]
    room_ids = data.get("roomIds") or []
    sql = (
        "SELECT r.id, r.area, r.community_id,"
        " (SELECT o.id FROM prop_owner o WHERE o.room_id = r.id AND o.is_primary = 1 LIMIT 1) AS owner_id"
        " FROM prop_room r WHERE r.community_id = %s AND r.status = 1"
    )
    args = [fee["community_id"]]
    if isinstance(room_ids, list) and room_ids:
        sql += " AND r.id IN (" + ",".join(["%s"] * len(room_ids)) + ")"
        args.extend([as_number(value, 0) for value in room_ids])
    rooms = db.query(sql, args)
    created = skipped = 0
    for room in rooms:
        exists = db.query(
            "SELECT id FROM prop_bill WHERE fee_item_id = %s AND room_id = %s AND billing_period = %s",
            (fee_item_id, room["id"], period), one=True,
        )
        if exists:
            skipped += 1
            continue
        amount = (Decimal(str(fee["unit_price"])) * Decimal(str(room["area"] or 0))
                  if fee["area_based"] else Decimal(str(fee["unit_price"])))
        amount = amount.quantize(MONEY, rounding=ROUND_HALF_UP)
        db.execute(
            "INSERT INTO prop_bill (bill_no, community_id, room_id, owner_id, fee_item_id,"
            " billing_period, period_start, period_end, charge_amount, discount_amount,"
            " receivable_amount, due_date, bill_status, created_by, updated_by)"
            " VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
            (_next_no("BILL"), fee["community_id"], room["id"], as_number(room["owner_id"], 0),
             fee_item_id, period, period_start.isoformat(), period_end.isoformat(),
             amount, Decimal("0.00"), amount, due_date, "UNPAID", g.user["id"], g.user["id"]),
        )
        created += 1
    record_operate("property-billing", "generate", target={"feeItemId": fee_item_id, "period": period})
    return ok({"created": created, "skipped": skipped, "total": len(rooms)})


@bp.post("/payments/collect")
@require_login
@require_perm("property:billing:collect")
def collect_payment():
    """收款核销：写入收费记录并同步账单已收金额与状态（显式事务）。"""
    data = request.get_json(silent=True) or {}
    bill_id = as_number(data.get("billId"), 0)
    amount = Decimal(str(data.get("amount") or "0")).quantize(MONEY, rounding=ROUND_HALF_UP)
    if not bill_id or amount <= 0:
        return fail("请选择账单并填写正确的收款金额")
    conn = db.get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT b.*, c.dept_id FROM prop_bill b"
                " JOIN prop_community c ON c.id = b.community_id WHERE b.id = %s FOR UPDATE",
                (bill_id,),
            )
            bill = cur.fetchone()
            if not bill:
                conn.rollback()
                return fail("账单不存在", 404)
            clause, params = scope_where("c")
            cur.execute(
                f"SELECT c.id FROM prop_community c WHERE c.id = %s AND {clause}",
                [bill["community_id"]] + params,
            )
            if not cur.fetchone():
                conn.rollback()
                return fail("账单不在数据范围内", 403)
            if bill["bill_status"] == "VOID":
                conn.rollback()
                return fail("已作废账单不能收款")
            outstanding = Decimal(str(bill["receivable_amount"])) - Decimal(str(bill["received_amount"]))
            if amount > outstanding:
                conn.rollback()
                return fail(f"收款金额不能超过欠费金额 ¥{outstanding}")
            paid_at = str(data.get("paidAt") or datetime.now().isoformat(sep=" ", timespec="seconds"))[:19]
            payment_no = _next_no("PAY")
            pay_method = str(data.get("payMethod") or "CASH").strip()
            payee = str(data.get("payee") or "").strip()
            remark = str(data.get("remark") or "").strip()
            cur.execute(
                "INSERT INTO prop_payment (payment_no, bill_id, community_id, room_id, owner_id,"
                " amount, pay_method, paid_at, payee, remark, created_by)"
                " VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                (payment_no, bill_id, bill["community_id"], bill["room_id"], bill["owner_id"],
                 amount, pay_method, paid_at, payee, remark, g.user["id"]),
            )
            payment_id = cur.lastrowid
            received = Decimal(str(bill["received_amount"])) + amount
            new_status = "PAID" if received >= Decimal(str(bill["receivable_amount"])) else "PARTIAL"
            cur.execute(
                "UPDATE prop_bill SET received_amount = %s, bill_status = %s, updated_by = %s WHERE id = %s",
                (received, new_status, g.user["id"], bill_id),
            )
        conn.commit()
    except Exception:  # noqa: BLE001
        conn.rollback()
        raise
    finally:
        conn.close()
    record_operate("property-billing", "collect", target={"billId": bill_id, "paymentId": payment_id})
    return ok({"id": payment_id, "paymentNo": payment_no, "billStatus": new_status})


@bp.post("/<resource>")
@require_login
@require_perm("property:billing:create")
def create_billing(resource):
    config, error = _config(resource)
    if error:
        return error
    data = request.get_json(silent=True) or {}
    payload = _normalize(config, data)
    payload["community_id"] = as_number(payload.get("community_id"), 0)
    if not payload["community_id"] and resource in ("bills", "payments"):
        linked_id = as_number(payload.get("bill_id") if resource == "payments" else payload.get("fee_item_id"), 0)
        table = "prop_bill" if resource == "payments" else "prop_fee_item"
        row = db.query(f"SELECT community_id FROM {table} WHERE id = %s", (linked_id,), one=True)
        if row:
            payload["community_id"] = as_number(row["community_id"], 0)
    error = _validate_required(config, payload) or _check_relations(resource, payload)
    if error:
        return error
    if not dept_allowed(payload["community_id"]):
        return fail("所属项目不在数据范围内")
    if _duplicate(resource, payload):
        return fail(f"{config['code_field']} 已存在")
    if resource == "bills":
        charge = Decimal(str(payload.get("charge_amount") or 0))
        discount = Decimal(str(payload.get("discount_amount") or 0))
        payload["receivable_amount"] = (charge - discount).quantize(MONEY, rounding=ROUND_HALF_UP)
        payload.setdefault("bill_status", "UNPAID")
    payload["created_by"] = g.user["id"]
    payload["updated_by"] = g.user["id"]
    columns = list(payload)
    result = db.execute(
        f"INSERT INTO {config['table']} ({', '.join(columns)}) VALUES ({', '.join(['%s'] * len(columns))})",
        [payload[column] for column in columns],
    )
    record_operate("property-billing", "create", target={"resource": resource, "id": result["lastrowid"]})
    return ok({"id": result["lastrowid"]})


@bp.put("/<resource>/<int:record_id>")
@require_login
@require_perm("property:billing:update")
def update_billing(resource, record_id):
    config, error = _config(resource)
    if error:
        return error
    current = _get_row(resource, record_id)
    if not current:
        return fail(f"{config['label']}不存在或不在数据范围内", 404)
    data = request.get_json(silent=True) or {}
    payload = _normalize(config, data)
    payload["community_id"] = as_number(payload.get("community_id"), as_number(current["community_id"], 0))
    error = _validate_required(config, payload) or _check_relations(resource, payload, exclude_id=record_id)
    if error:
        return error
    if not dept_allowed(payload["community_id"]):
        return fail("所属项目不在数据范围内")
    if _duplicate(resource, payload, exclude_id=record_id):
        return fail(f"{config['code_field']} 已存在")
    if resource == "bills":
        charge = Decimal(str(payload.get("charge_amount", current["charge_amount"]) or 0))
        discount = Decimal(str(payload.get("discount_amount", current["discount_amount"]) or 0))
        payload["receivable_amount"] = (charge - discount).quantize(MONEY, rounding=ROUND_HALF_UP)
        received = Decimal(str(current["received_amount"]))
        status = str(payload.get("bill_status") or current["bill_status"])
        if status != "VOID":
            payload["bill_status"] = (
                "PAID" if received >= payload["receivable_amount"] and received > 0
                else "PARTIAL" if received > 0 else "UNPAID"
            )
    payload["updated_by"] = g.user["id"]
    columns = list(payload)
    db.execute(
        f"UPDATE {config['table']} SET {', '.join(f'{column} = %s' for column in columns)} WHERE id = %s",
        [payload[column] for column in columns] + [record_id],
    )
    record_operate("property-billing", "update", target={"resource": resource, "id": record_id})
    return ok({"id": record_id})


@bp.delete("/<resource>/<int:record_id>")
@require_login
@require_perm("property:billing:delete")
def delete_billing(resource, record_id):
    config, error = _config(resource)
    if error:
        return error
    if not _get_row(resource, record_id):
        return fail(f"{config['label']}不存在或不在数据范围内", 404)
    if resource == "feeItems":
        used = db.query("SELECT COUNT(*) AS total FROM prop_bill WHERE fee_item_id = %s", (record_id,), one=True)
        if used and int(used["total"]):
            return fail("该收费项目已生成账单，无法删除")
    if resource == "bills":
        paid = db.query("SELECT COUNT(*) AS total FROM prop_payment WHERE bill_id = %s", (record_id,), one=True)
        if paid and int(paid["total"]):
            return fail("该账单已有收费记录，无法删除")
    if resource == "payments":
        # 冲销：删除收费记录时同步回写账单已收金额与状态
        payment = db.query("SELECT * FROM prop_payment WHERE id = %s", (record_id,), one=True)
        bill = db.query("SELECT * FROM prop_bill WHERE id = %s", (payment["bill_id"],), one=True) if payment else None
        conn = db.get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM prop_payment WHERE id = %s", (record_id,))
                if bill:
                    received = Decimal(str(bill["received_amount"])) - Decimal(str(payment["amount"]))
                    received = max(Decimal("0.00"), received)
                    status = (
                        "PAID" if received >= Decimal(str(bill["receivable_amount"])) and received > 0
                        else "PARTIAL" if received > 0 else "UNPAID"
                    )
                    cur.execute(
                        "UPDATE prop_bill SET received_amount = %s, bill_status = %s WHERE id = %s",
                        (received, status, bill["id"]),
                    )
            conn.commit()
        except Exception:  # noqa: BLE001
            conn.rollback()
            raise
        finally:
            conn.close()
    else:
        db.execute(f"DELETE FROM {config['table']} WHERE id = %s", (record_id,))
    record_operate("property-billing", "delete", target={"resource": resource, "id": record_id})
    return ok({"id": record_id})
