"""D15 财务域：收费项目、账单生成、缴费、欠费台账。"""
from __future__ import annotations

from datetime import date, datetime

from flask import Blueprint, request

from ..auth import require_login
from ..core.datascope import entity_scope_clause, org_scope_filter
from ..core.governance import guard_write
from ..core.security import require_perm
from ..core.responses import fail, ok
from ..core.tenant import current_tenant, tenant_clause
from ..db import execute, query

bp = Blueprint("domain_finance", __name__)


def _student_scope_sql(alias: str = "") -> tuple[str, list]:
    """student_id 实体锚点过滤（期 3a）：fin_* 表按学生归属收口。"""
    return entity_scope_clause("student_id", alias)


@bp.get("/fin/overview")
@require_login
@require_perm("school:fin:bill:list")
def overview():
    """财务总览：应收、实收、欠费、缴费笔数。

    行级过滤（期 3a）：四处聚合均按 student_id 实体锚点收口。
    """
    ctx = current_tenant()
    where, params = tenant_clause()
    scope_sql, scope_params = _student_scope_sql()
    if scope_sql:
        where += f" AND {scope_sql}"
        params += scope_params
    # 欠费台账带表别名 a：过滤条件按别名重新构造，避免字符串替换
    arrears_sql, arrears_params = tenant_clause("a")
    arrears_scope_sql, arrears_scope_params = _student_scope_sql("a")
    if arrears_scope_sql:
        arrears_sql += f" AND {arrears_scope_sql}"
        arrears_params = list(arrears_params) + list(arrears_scope_params)
    stats = {
        # 应收口径：账单应收金额（amount）扣减免（discount）。
        "receivable": query(
            f"SELECT COALESCE(SUM(amount - discount), 0) s FROM fin_fee_bill WHERE {where}",
            params, one=True)["s"],
        "received": query(
            f"SELECT COALESCE(SUM(amount), 0) s FROM fin_payment WHERE {where} AND status = 'SUCCESS'",
            params, one=True)["s"],
        "arrears": query(
            f"SELECT COALESCE(SUM(a.total_amount), 0) s FROM fin_arrears a "
            f"WHERE {arrears_sql} AND a.status = 'OPEN'",
            arrears_params, one=True)["s"],
        "paymentCount": query(
            f"SELECT COUNT(*) c FROM fin_payment WHERE {where} AND status = 'SUCCESS'",
            params, one=True)["c"],
        "billCount": query(f"SELECT COUNT(*) c FROM fin_fee_bill WHERE {where}", params, one=True)["c"],
    }
    by_status = query(
        f"SELECT status, COUNT(*) AS cnt, COALESCE(SUM(amount - discount), 0) AS amount "
        f"FROM fin_fee_bill WHERE {where} GROUP BY status", params)
    return ok({"stats": stats, "byStatus": by_status})


@bp.post("/fin/bills/generate")
@require_login
@guard_write("fin_fee_bill", "fin", ("bill",), "POST")
def generate_bills():
    """批量生成账单：按收费项目 × 班级学生生成账单，已存在的跳过。"""
    payload = request.get_json(silent=True) or {}
    fee_item_id = int(payload.get("fee_item_id") or 0)
    class_id = int(payload.get("class_id") or 0)
    term_id = int(payload.get("term_id") or 0)
    if not fee_item_id:
        return fail("请选择收费项目")

    ctx = current_tenant()
    where, params = tenant_clause()
    fee_item = query(
        f"SELECT * FROM fin_fee_item WHERE {where} AND id = %s", params + [fee_item_id], one=True)
    if not fee_item:
        return fail("收费项目不存在", 404)

    conditions = [where]
    args = list(params)
    # 行级过滤（期 3a）：圈选学生的范围与角色数据范围对齐，
    # ORG/CLASS 范围角色不得为本范围外的学生生成账单。
    stu_scope_sql, stu_scope_params = org_scope_filter("org_id_ref", "class_id", alias="s")
    if stu_scope_sql:
        conditions.append(f"AND {stu_scope_sql}")
        args += stu_scope_params
    if class_id:
        conditions.append("AND s.class_id = %s")
        args.append(class_id)
    students = query(
        f"SELECT s.id, s.student_no FROM stu_student s WHERE {' '.join(conditions)}", args)

    created = 0
    skipped = 0
    now = datetime.now()
    due_date = payload.get("due_date") or date.today().isoformat()
    for student in students:
        exists = query(
            "SELECT id FROM fin_fee_bill WHERE customer_id = %s AND student_id = %s "
            "AND fee_item_id = %s AND term_id = %s AND del_flag = 0",
            (ctx.customer_id, student["id"], fee_item_id, term_id), one=True)
        if exists:
            skipped += 1
            continue
        bill_no = f"BL{now.strftime('%Y%m%d')}{student['id']}{fee_item_id}"
        execute(
            "INSERT INTO fin_fee_bill (bill_no, student_id, fee_item_id, term_id, amount, "
            "discount, actual_amount, bill_date, due_date, status, customer_id, campus_id, "
            "org_id, create_by, update_by, del_flag) VALUES (%s, %s, %s, %s, %s, 0, 0, %s, %s, "
            "'UNPAID', %s, %s, %s, %s, %s, 0)",
            (bill_no, student["id"], fee_item_id, term_id,
             float(fee_item.get("amount") or 0),
             date.today(), due_date, ctx.customer_id, ctx.campus_id, ctx.org_id,
             ctx.user_id, ctx.user_id))
        created += 1

    return ok({"created": created, "skipped": skipped, "total": len(students)})


@bp.post("/fin/payments/collect")
@require_login
@guard_write("fin_fee_bill", "fin", ("bill",), "POST")
def collect_payment():
    """收费登记：写入缴费记录并更新账单实收与状态。

    金额口径统一为：应收 = amount - discount，未缴 = 应收 - actual_amount，
    actual_amount 表示已收金额。未指定金额时按未缴金额全额收款。
    """
    payload = request.get_json(silent=True) or {}
    bill_id = int(payload.get("bill_id") or 0)
    if not bill_id:
        return fail("请选择账单")

    ctx = current_tenant()
    where, params = tenant_clause()
    bill = query(
        f"SELECT * FROM fin_fee_bill WHERE {where} AND id = %s", params + [bill_id], one=True)
    if not bill:
        return fail("账单不存在", 404)
    if bill["status"] == "PAID":
        return fail("账单已缴清")

    receivable = float(bill["amount"]) - float(bill["discount"] or 0)
    outstanding = receivable - float(bill["actual_amount"] or 0)
    amount = float(payload.get("amount") or 0)
    if amount <= 0:
        # 未指定金额：按账单未缴金额全额收款
        amount = outstanding
    if amount <= 0:
        return fail("缴费金额必须大于 0")
    if amount - outstanding > 0.001:
        return fail(f"缴费金额超过未缴金额（{outstanding:.2f} 元）")

    now = datetime.now()
    payment_no = f"PY{now.strftime('%Y%m%d%H%M%S')}"
    new_actual = float(bill["actual_amount"] or 0) + amount
    remaining = outstanding - amount
    new_status = "PAID" if remaining <= 0.001 else "PARTIAL"

    execute(
        "INSERT INTO fin_payment (payment_no, bill_id, student_id, amount, pay_method, "
        "pay_time, cashier_id, receipt_no, status, customer_id, campus_id, org_id, "
        "create_by, update_by, del_flag) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 'SUCCESS', "
        "%s, %s, %s, %s, %s, 0)",
        (payment_no, bill_id, bill["student_id"], amount,
         payload.get("pay_method") or "CASH", now, ctx.user_id,
         payload.get("receipt_no") or "", ctx.customer_id, ctx.campus_id, ctx.org_id,
         ctx.user_id, ctx.user_id))
    execute(
        "UPDATE fin_fee_bill SET actual_amount = %s, status = %s, update_by = %s WHERE id = %s",
        (new_actual, new_status, ctx.user_id, bill_id))

    # 同步欠费台账：按本次缴费冲减欠费金额，结清后置为 CLEARED。
    execute(
        "UPDATE fin_arrears SET total_amount = GREATEST(total_amount - %s, 0), "
        "status = CASE WHEN total_amount - %s <= 0.001 THEN 'CLEARED' ELSE status END, "
        "update_by = %s WHERE customer_id = %s AND bill_id = %s AND del_flag = 0",
        (amount, amount, ctx.user_id, ctx.customer_id, bill_id))
    return ok({"id": bill_id, "paymentNo": payment_no, "billStatus": new_status,
               "outstanding": round(max(0.0, remaining), 2)})


@bp.get("/fin/bill-pending")
@require_login
@require_perm("school:fin:bill:list")
def bill_pending():
    """待缴费账单清单：供收费登记选择账单，避免人工输入账单 ID。

    行级过滤（期 3a）：按 student_id 实体锚点收口（别名 b）。
    """
    # 连接 stu_student 后 customer_id / del_flag 会歧义，必须带表别名前缀。
    where, params = tenant_clause("b")
    scope_sql, scope_params = _student_scope_sql("b")
    if scope_sql:
        where += f" AND {scope_sql}"
        params += scope_params
    rows = query(
        f"SELECT b.id, b.bill_no, b.student_id, s.student_name, s.student_no, "
        f"b.amount, b.discount, b.actual_amount, b.due_date, b.status, "
        f"(b.amount - b.discount - b.actual_amount) AS outstanding "
        f"FROM fin_fee_bill b "
        f"LEFT JOIN stu_student s ON s.id = b.student_id "
        f"WHERE {where} AND b.status <> 'PAID' ORDER BY b.due_date, b.id LIMIT 200",
        params)
    return ok(rows)


@bp.get("/fin/arrear-list")
@require_login
@require_perm("school:fin:arrears:list")
def arrears():
    """欠费台账清单。

    行级过滤（期 3a）：按 student_id 实体锚点收口（别名 a）。
    """
    where, params = tenant_clause("a")
    scope_sql, scope_params = _student_scope_sql("a")
    if scope_sql:
        where += f" AND {scope_sql}"
        params += scope_params
    rows = query(
        f"SELECT a.id, a.student_id, s.student_name, s.student_no, cl.class_name, "
        f"a.total_amount, a.overdue_days, a.first_overdue_date, a.level_name, "
        f"a.notify_count, a.last_notify_date, a.status "
        f"FROM fin_arrears a "
        f"LEFT JOIN stu_student s ON s.id = a.student_id "
        f"LEFT JOIN edu_class cl ON cl.id = s.class_id "
        f"WHERE {where} ORDER BY a.overdue_days DESC LIMIT 200",
        params)
    return ok(rows)


@bp.post("/fin/arrears/<int:arrears_id>/notify")
@require_login
@guard_write("fin_arrears", "fin", ("arrears",), "PUT")
def notify_arrears(arrears_id: int):
    """欠费催缴：累加催缴次数并记录催缴日期。"""
    ctx = current_tenant()
    execute(
        "UPDATE fin_arrears SET notify_count = notify_count + 1, last_notify_date = %s, "
        "update_by = %s WHERE id = %s AND customer_id = %s AND del_flag = 0",
        (date.today(), ctx.user_id, arrears_id, ctx.customer_id))
    return ok({"id": arrears_id})
