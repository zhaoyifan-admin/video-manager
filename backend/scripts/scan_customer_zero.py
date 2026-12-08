# -*- coding: utf-8 -*-
"""只读扫描（有迹可查铁律校验工具）：统计含 customer_id 列的表中 customer_id=0 的行数。

铁律口径（2026-12-08）：
- customer_id=0 一律异常（0 不是 sys_customer 合法 ID）；
- 三张审计日志表（sys_login_log / sys_operate_log / sys_exception_log）的 NULL
  表示「主体未知」（匿名事件 / 账号不存在），属合法语义，不计异常；
- 其余任何表的 NULL 均异常。

仅 SELECT，不修改任何数据。
"""
import os
import sys

import pymysql

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import DB_CONFIG  # noqa: E402

# 主体未知为 NULL 属合法语义的审计日志表。
NULLABLE_LOG_TABLES = {"sys_login_log", "sys_operate_log", "sys_exception_log"}


def main():
    conn = pymysql.connect(**DB_CONFIG, cursorclass=pymysql.cursors.DictCursor)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT TABLE_NAME FROM information_schema.COLUMNS "
                "WHERE TABLE_SCHEMA = %s AND COLUMN_NAME = 'customer_id' "
                "ORDER BY TABLE_NAME",
                (DB_CONFIG["database"],),
            )
            tables = [r["TABLE_NAME"] for r in cur.fetchall()]
            print(f"含 customer_id 列的表共 {len(tables)} 张\n")
            violations = 0
            for t in tables:
                cur.execute(
                    f"SELECT COUNT(*) total, "
                    f"SUM(customer_id = 0) zero_cnt, "
                    f"SUM(customer_id IS NULL) null_cnt FROM `{t}`"
                )
                r = cur.fetchone()
                zero = int(r["zero_cnt"] or 0)
                null = int(r["null_cnt"] or 0)
                # 日志表 NULL=主体未知（合法），其他表 NULL 同样异常。
                flag_zero = f"  <-- 违规: 0={zero}" if zero else ""
                flag_null = (
                    f", NULL={null}(主体未知,合法)" if t in NULLABLE_LOG_TABLES and null
                    else (f", NULL={null}" if null else "")
                )
                if zero or (null and t not in NULLABLE_LOG_TABLES):
                    violations += 1
                print(f"{t:40s} total={r['total']:>6}{flag_zero}{flag_null}")
            print(f"\n结论：{'存在违规表 %d 张' % violations if violations else '全库合规，无 customer_id=0'}")
    finally:
        conn.close()


if __name__ == "__main__":
    main()

