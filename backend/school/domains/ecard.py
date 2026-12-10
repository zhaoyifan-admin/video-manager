"""D11 一卡通域：账户查询、充值、消费流水、补贴发放、对账。"""
from __future__ import annotations

from datetime import datetime

from flask import Blueprint, request

from ..auth import require_login
from ..core.governance import guard_write
from ..core.security import require_perm
from ..core.responses import fail, ok
from ..core.tenant import current_tenant, tenant_clause
from ..db import execute, query

bp = Blueprint("domain_ecard", __name__)


@bp.get("/ecard/overview")
@require_login
@require_perm("school:ecard:txn:list")
def overview():
    """一卡通总览：账户数、余额总量、今日交易额、补贴发放额。"""
    ctx = current_tenant()
    stats = {
        "accounts": query(
            "SELECT COUNT(*) c FROM ecard_account WHERE customer_id = %s AND del_flag = 0",
            (ctx.customer_id,), one=True)["c"],
        "balance": query(
            "SELECT COALESCE(SUM(balance), 0) s FROM ecard_account "
            "WHERE customer_id = %s AND del_flag = 0", (ctx.customer_id,), one=True)["s"],
        "todayTxns": query(
            "SELECT COUNT(*) c FROM ecard_txn WHERE customer_id = %s AND del_flag = 0 "
            "AND txn_time >= CURDATE()", (ctx.customer_id,), one=True)["c"],
        "todayAmount": query(
            "SELECT COALESCE(SUM(amount), 0) s FROM ecard_txn WHERE customer_id = %s "
            "AND del_flag = 0 AND txn_time >= CURDATE() AND txn_type = 'CONSUME'",
            (ctx.customer_id,), one=True)["s"],
        "subsidyAmount": query(
            "SELECT COALESCE(SUM(amount), 0) s FROM ecard_subsidy "
            "WHERE customer_id = %s AND del_flag = 0", (ctx.customer_id,), one=True)["s"],
    }
    by_type = query(
        "SELECT txn_type, COUNT(*) AS cnt, COALESCE(SUM(amount), 0) AS amount "
        "FROM ecard_txn WHERE customer_id = %s AND del_flag = 0 AND txn_time >= CURDATE() "
        "GROUP BY txn_type", (ctx.customer_id,))
    return ok({"stats": stats, "todayByType": by_type})


@bp.get("/ecard/account/mine")
@require_login  # 豁免读权限：持卡人本人账户，服务端按 holder_user_id=本人过滤
def my_account():
    """我的卡账户：按持卡人查询。"""
    ctx = current_tenant()
    rows = query(
        "SELECT id, card_no, holder_name, holder_type, balance, credit_limit, status, "
        "open_date, expire_date FROM ecard_account "
        "WHERE customer_id = %s AND holder_user_id = %s AND del_flag = 0",
        (ctx.customer_id, ctx.user_id))
    return ok(rows)


@bp.post("/ecard/topup")
@require_login
@guard_write("ecard_account", "ecard", ("topup",), "POST")
def topup():
    """充值：登记充值记录并累加余额。"""
    payload = request.get_json(silent=True) or {}
    card_no = payload.get("card_no") or ""
    amount = float(payload.get("amount") or 0)
    if not card_no:
        return fail("请选择卡号")
    if amount <= 0:
        return fail("充值金额必须大于 0")

    ctx = current_tenant()
    where, params = tenant_clause()
    account = query(
        f"SELECT * FROM ecard_account WHERE {where} AND card_no = %s",
        params + [card_no], one=True)
    if not account:
        return fail("卡账户不存在", 404)
    if account["status"] != "ACTIVE":
        return fail(f"卡状态异常，无法充值：{account['status']}")

    now = datetime.now()
    topup_no = f"TP{now.strftime('%Y%m%d%H%M%S')}"
    gift = float(payload.get("gift_amount") or 0)

    execute(
        "INSERT INTO ecard_topup (card_no, topup_no, amount, gift_amount, pay_method, "
        "topup_time, operator_id, status, customer_id, campus_id, org_id, create_by, update_by, del_flag) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, 'SUCCESS', %s, %s, %s, %s, %s, 0)",
        (card_no, topup_no, amount, gift, payload.get("pay_method") or "CASH", now,
         ctx.user_id, ctx.customer_id, ctx.campus_id, ctx.org_id, ctx.user_id, ctx.user_id))
    execute(
        "UPDATE ecard_account SET balance = balance + %s, update_by = %s WHERE id = %s",
        (amount + gift, ctx.user_id, account["id"]))
    return ok({"topupNo": topup_no, "balance": float(account["balance"]) + amount + gift})


@bp.get("/ecard/txn/my")
@require_login  # 豁免读权限：本人消费流水
def my_transactions():
    """我的消费流水。"""
    ctx = current_tenant()
    limit = min(500, int(request.args.get("limit") or 100))
    rows = query(
        "SELECT t.txn_no, t.merchant_name, t.txn_type, t.amount, t.balance_after, "
        "t.txn_time, t.device_no FROM ecard_txn t "
        "JOIN ecard_account a ON a.card_no = t.card_no "
        "WHERE t.customer_id = %s AND t.del_flag = 0 AND a.holder_user_id = %s "
        "ORDER BY t.txn_time DESC LIMIT %s",
        (ctx.customer_id, ctx.user_id, limit))
    return ok(rows)


@bp.get("/ecard/subsidy/my")
@require_login  # 豁免读权限：本人补贴记录
def my_subsidies():
    """我的补贴记录。"""
    ctx = current_tenant()
    rows = query(
        "SELECT s.subsidy_type, s.subsidy_name, s.amount, s.grant_date, s.valid_start, "
        "s.valid_end, s.status FROM ecard_subsidy s "
        "JOIN ecard_account a ON a.card_no = s.card_no "
        "WHERE s.customer_id = %s AND s.del_flag = 0 AND a.holder_user_id = %s "
        "ORDER BY s.grant_date DESC LIMIT 100",
        (ctx.customer_id, ctx.user_id))
    return ok(rows)


@bp.get("/ecard/merchant/statistics")
@require_login
@require_perm("school:ecard:merchant:list")
def merchant_statistics():
    """商户消费排行：按商户汇总消费笔数与金额。"""
    ctx = current_tenant()
    rows = query(
        "SELECT m.merchant_name, m.merchant_type, COUNT(t.id) AS cnt, "
        "COALESCE(SUM(t.amount), 0) AS amount "
        "FROM ecard_merchant m LEFT JOIN ecard_txn t ON t.merchant_id = m.id "
        "AND t.del_flag = 0 AND t.txn_type = 'CONSUME' AND t.txn_time >= CURDATE() "
        "WHERE m.customer_id = %s AND m.del_flag = 0 "
        "GROUP BY m.id, m.merchant_name, m.merchant_type ORDER BY amount DESC LIMIT 20",
        (ctx.customer_id,))
    return ok(rows)


@bp.get("/ecard/reconcile/diff")
@require_login
@require_perm("school:ecard:reconcile:list")
def reconcile_diff():
    """对账差异清单。"""
    ctx = current_tenant()
    rows = query(
        "SELECT r.reconcile_date, r.total_count, r.total_amount, r.system_amount, "
        "r.actual_amount, r.diff_amount, r.diff_reason, m.merchant_name "
        "FROM ecard_reconcile r LEFT JOIN ecard_merchant m ON m.id = r.merchant_id "
        "WHERE r.customer_id = %s AND r.del_flag = 0 AND r.status IN ('DIFF','PENDING') "
        "ORDER BY r.reconcile_date DESC LIMIT 100", (ctx.customer_id,))
    return ok(rows)
