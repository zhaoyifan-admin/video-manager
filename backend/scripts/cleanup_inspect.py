import os
import sys

sys.path.insert(0, os.path.abspath("."))
sys.path.insert(1, os.path.abspath("video"))
import db  # noqa: E402

print("=== 清理巡检产生的测试数据 ===")
steps = [
    ("HACK001 学生", "DELETE FROM stu_student WHERE student_no='HACK001'"),
    ("HACK 收费项", "DELETE FROM fin_fee_item WHERE fee_code='HACK'"),
    ("巡检组织", "DELETE FROM sys_org WHERE org_name LIKE '巡检测试%'"),
    ("越权公告", "DELETE FROM cms_notice WHERE notice_title IN ('越权公告','学生越权公告')"),
    ("巡检访客", "DELETE FROM sec_visitor WHERE visitor_name='巡检访客'"),
    ("巡检账单", "DELETE FROM fin_fee_bill WHERE create_by=900058 AND fee_item_id=33 AND bill_date >= CURDATE()"),
    ("巡检充值", "DELETE FROM ecard_topup WHERE operator_id=900060 AND topup_time >= CURDATE()"),
    ("巡检流程任务", "DELETE FROM wf_task WHERE instance_id IN (SELECT id FROM wf_instance WHERE biz_title='请假申请' AND apply_user_id=900051)"),
    ("巡检流程实例", "DELETE FROM wf_instance WHERE biz_title='请假申请' AND apply_user_id=900051"),
    ("巡检流程日志", "DELETE FROM wf_log WHERE instance_id NOT IN (SELECT id FROM wf_instance)"),
]
for label, sql in steps:
    try:
        n = db.execute(sql)
        print(f"  {label}: {n}")
    except Exception as exc:  # noqa: BLE001
        print(f"  {label}: ERR {exc}")

print()
print("=== 校准一卡通余额（充值需回滚） ===")
for r in db.query("SELECT id, card_no, balance, holder_name FROM ecard_account WHERE customer_id=36"):
    print(" ", dict(r))
print()
print("=== 校准充值记录 ===")
for r in db.query("SELECT id, card_no, topup_no, amount, gift_amount, operator_id FROM ecard_topup WHERE customer_id=36 ORDER BY id"):
    print(" ", dict(r))
