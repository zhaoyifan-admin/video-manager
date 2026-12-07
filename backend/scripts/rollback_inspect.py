import os
import sys

sys.path.insert(0, os.path.abspath("."))
sys.path.insert(1, os.path.abspath("video"))
import db  # noqa: E402

print("=== 1. 清理本次巡检写入的记录 ===")
steps = [
    ("fin_payment(学生越权写入)", "DELETE FROM fin_payment WHERE id=170"),
    ("edu_score(教师越权写入)", "DELETE FROM edu_score WHERE id=129"),
    ("sys_org(巡检测试组织)", "DELETE FROM sys_org WHERE id=145"),
    ("ecard_topup(本次5000充值)", "DELETE FROM ecard_topup WHERE id=41"),
    ("fin_fee_bill(本次生成账单)", "DELETE FROM fin_fee_bill WHERE id IN (SELECT id FROM (SELECT id FROM fin_fee_bill WHERE create_by=900058 AND bill_date >= CURDATE()) x)"),
]
for label, sql in steps:
    try:
        n = db.execute(sql)
        print(f"  {label}: {n.get('rowcount')}")
    except Exception as exc:  # noqa: BLE001
        print(f"  {label}: ERR {exc}")

print()
print("=== 2. 回滚一卡通余额 ===")
# 卡 010（张小雨）：巡检前 665，巡检中 +5000 → 回退 5000
# 卡 012（张伟）：巡检中 ecard_admin 充值 100 → 回退 100
# 依据：id=37/38/39 是更早会话的充值（13:01~13:02），巡检前余额已是 665
for card_no, back in [("620000000000000010", 5000.0), ("620000000000000012", 100.0)]:
    n = db.execute(
        "UPDATE ecard_account SET balance = balance - %s WHERE card_no = %s AND customer_id = 36",
        (back, card_no))
    print(f"  {card_no}: 回退 {back} 影响 {n.get('rowcount')} 行")

print()
print("=== 3. 校验最终状态 ===")
for r in db.query("SELECT id, card_no, balance, holder_name FROM ecard_account WHERE customer_id=36"):
    print("  卡:", dict(r))
print()
for r in db.query("SELECT COUNT(*) c FROM ecard_topup WHERE customer_id=36"):
    print("  充值记录数:", r["c"])
for r in db.query("SELECT COUNT(*) c FROM stu_student WHERE customer_id=36"):
    print("  学生数:", r["c"])
for r in db.query("SELECT COUNT(*) c FROM edu_score WHERE customer_id=36"):
    print("  成绩数:", r["c"])
for r in db.query("SELECT COUNT(*) c FROM fin_fee_item WHERE customer_id=36"):
    print("  收费项数:", r["c"])
for r in db.query("SELECT COUNT(*) c FROM wf_instance WHERE customer_id=36"):
    print("  流程实例数:", r["c"])
for r in db.query("SELECT COUNT(*) c FROM wf_task WHERE customer_id=36"):
    print("  流程任务数:", r["c"])
for r in db.query("SELECT COUNT(*) c FROM cms_notice WHERE customer_id=36"):
    print("  公告数:", r["c"])
for r in db.query("SELECT COUNT(*) c FROM sec_visitor WHERE customer_id=36"):
    print("  访客数:", r["c"])
for r in db.query("SELECT COUNT(*) c FROM sys_org WHERE customer_id=36"):
    print("  组织数:", r["c"])
for r in db.query("SELECT COUNT(*) c FROM fin_fee_bill WHERE customer_id=36"):
    print("  账单数:", r["c"])
for r in db.query("SELECT COUNT(*) c FROM fin_payment WHERE customer_id=36"):
    print("  缴费记录数:", r["c"])
