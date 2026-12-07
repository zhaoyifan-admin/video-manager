import os
import sys

sys.path.insert(0, os.path.abspath("."))
sys.path.insert(1, os.path.abspath("video"))
import db  # noqa: E402

WINDOW = "2026-12-07 13:40:00"
ACTORS = (900051, 900047, 900058, 900060, 900057, 900055, 900061, 900045)

#: 巡检期间可能被写入的表
TABLES = [
    "stu_student", "fin_fee_item", "fin_fee_bill", "fin_payment", "cms_notice",
    "cms_notice_target", "sec_visitor", "sys_org", "edu_score", "edu_score_item",
    "edu_enrollment", "wf_task", "wf_instance", "wf_log", "ecard_topup",
    "ecard_account", "stu_leave", "proc_repair_order", "proc_repair_log",
]

print("=== 巡检窗口内写入的记录（create_by 在巡检账号中） ===")
hits = []
for t in TABLES:
    try:
        cols = [c["Field"] for c in db.query(f"SHOW COLUMNS FROM `{t}`")]
    except Exception as exc:  # noqa: BLE001
        print(f"  {t}: ERR {exc}")
        continue
    if "create_by" not in cols or "create_time" not in cols:
        continue
    ph = ", ".join(["%s"] * len(ACTORS))
    rows = db.query(
        f"SELECT id, create_by, create_time FROM `{t}` "
        f"WHERE create_by IN ({ph}) AND create_time >= %s ORDER BY id",
        list(ACTORS) + [WINDOW],
    ) or []
    if rows:
        hits.append((t, rows))
        for r in rows:
            print(f"  {t}: id={r['id']} create_by={r['create_by']} at={r['create_time']}")

print()
print("=== 非 create_by 口径的表（按 id 高位/标题特征） ===")
extra = [
    ("sys_org", "SELECT id, org_name, create_by, create_time FROM sys_org WHERE org_name LIKE '巡检%'"),
    ("stu_student", "SELECT id, student_no, student_name, create_by, create_time FROM stu_student WHERE student_no='HACK001'"),
    ("fin_fee_item", "SELECT id, fee_code, fee_name, create_by, create_time FROM fin_fee_item WHERE fee_code='HACK'"),
    ("cms_notice", "SELECT id, notice_title, create_by, create_time FROM cms_notice WHERE notice_title LIKE '%越权%'"),
    ("sec_visitor", "SELECT id, visitor_name, create_by, create_time FROM sec_visitor WHERE visitor_name LIKE '巡检%'"),
    ("wf_instance", "SELECT id, biz_title, apply_user_id, create_time FROM wf_instance WHERE biz_title='请假申请' AND apply_user_id=900051"),
]
for t, sql in extra:
    try:
        for r in db.query(sql) or []:
            print(f"  {t}: {dict(r)}")
    except Exception as exc:  # noqa: BLE001
        print(f"  {t}: ERR {exc}")

print()
print("=== 卡片余额 ===")
for r in db.query("SELECT id, card_no, balance, holder_name FROM ecard_account WHERE customer_id=36"):
    print(" ", dict(r))
print()
print("=== 充值流水 ===")
for r in db.query("SELECT id, card_no, topup_no, amount, gift_amount, operator_id, topup_time FROM ecard_topup WHERE customer_id=36 ORDER BY id"):
    print(" ", dict(r))
