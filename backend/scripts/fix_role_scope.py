"""按用户确认的流程修复归属数据（幂等，可重复执行）。

流程口径：新增客户(TJ) → 订阅子系统(智慧校园平台) → 角色管理新增归属该系统的专属角色
「天津大学管理员」 → 用户管理新建 school_admin 并分配该角色 → 进入子系统做权限分配；
归属子系统的用户与角色不在主系统查询，由子系统超级管理员 CRUD。

修复项：
1. role 623「天津大学管理员」：sub_code main → school，清掉 main/video/property 的越权授权；
2. role 91 school-admin：删除 customer_id=1 维度（平台运营方未订阅校务）的授权与登记；
3. school_admin(900044)：账号归属校务，标记为子系统管理账号；
4. sys_menu.sub_code 列默认值 'mainsystem' → 'main'（主系统正式标识）。
"""
import json
import os
import sys
from datetime import datetime

import pymysql

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import DB_CONFIG  # noqa: E402

BACKUP_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_backup")


def snapshot(conn):
    cur = conn.cursor()
    out = {}
    cur.execute("SELECT id, customer_id, sub_code, role_code, role_name, data_scope, "
                "sort_no, status, built_in, remark FROM sys_role WHERE id IN (91, 623)")
    out["roles"] = cur.fetchall()
    cur.execute("SELECT customer_id, role_id, menu_id FROM sys_role_menu "
                "WHERE role_id IN (91, 623) ORDER BY customer_id, role_id, menu_id")
    out["role_menu"] = cur.fetchall()
    cur.execute("SELECT id, username, customer_id, sub_code, is_subsystem_admin, role FROM users "
                "WHERE id = 900044")
    out["users"] = cur.fetchall()
    cur.execute("SELECT * FROM sys_customer_role WHERE role_id IN (91, 623)")
    out["customer_role"] = cur.fetchall()
    return out


def main():
    conn = pymysql.connect(**DB_CONFIG)
    conn.autocommit(False)
    cur = conn.cursor()
    snap = snapshot(conn)

    os.makedirs(BACKUP_DIR, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = os.path.join(BACKUP_DIR, f"_backup_role_scope_{stamp}.json")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump({
            "roles": snap["roles"], "role_menu": snap["role_menu"],
            "users": snap["users"], "customer_role": snap["customer_role"],
        }, fh, ensure_ascii=False, indent=2, default=str)
    print(f"备份已写入 {path}")

    # 1. role 623「天津大学管理员」归属校务，只保留本系统授权
    cur.execute("UPDATE sys_role SET sub_code = %s, data_scope = %s WHERE id = %s",
                ("school", "ALL", 623))
    cur.execute("DELETE rm FROM sys_role_menu rm JOIN sys_menu m ON m.id = rm.menu_id "
                "WHERE rm.role_id = 623 AND m.sub_code <> 'school'")
    print("role 623 清理越权授权行数:", cur.rowcount)
    cur.execute("UPDATE sys_customer_role SET data_scope = 'ALL', enabled_flag = 1 "
                "WHERE customer_id = 36 AND role_id = 623")

    # 2. role 91 school-admin：去掉平台运营方(customer_id=1)维度
    cur.execute("DELETE FROM sys_role_menu WHERE role_id = 91 AND customer_id = 1")
    print("role 91 清理 customer_id=1 授权行数:", cur.rowcount)
    cur.execute("DELETE FROM sys_customer_role WHERE role_id = 91 AND customer_id = 1")
    print("role 91 清理 customer_id=1 登记行数:", cur.rowcount)

    # 3. school_admin 账号归属校务并标记为子系统管理账号
    cur.execute("UPDATE users SET sub_code = %s, is_subsystem_admin = 1 WHERE id = 900044",
                ("school",))
    print("school_admin 账号更新行数:", cur.rowcount)

    # 4. sys_menu.sub_code 列默认值归一到主系统正式标识
    cur.execute("ALTER TABLE sys_menu MODIFY COLUMN sub_code VARCHAR(64) NOT NULL DEFAULT 'main' "
                "COMMENT '所属子系统编码：空表示主系统常驻，对应 sys_subsystem.sub_code'")
    print("sys_menu.sub_code 默认值已归一为 main")

    conn.commit()

    cur.execute("SELECT id, customer_id, sub_code, role_code, role_name, data_scope FROM sys_role "
                "WHERE id IN (91, 623)")
    print("角色现状:", cur.fetchall())
    cur.execute("SELECT rm.role_id, rm.customer_id, m.sub_code, COUNT(*) FROM sys_role_menu rm "
                "JOIN sys_menu m ON m.id = rm.menu_id WHERE rm.role_id IN (91, 623) "
                "GROUP BY rm.role_id, rm.customer_id, m.sub_code")
    print("授权分布:", cur.fetchall())
    cur.execute("SELECT id, username, customer_id, sub_code, is_subsystem_admin FROM users "
                "WHERE id = 900044")
    print("账号现状:", cur.fetchall())
    cur.close()
    conn.close()


if __name__ == "__main__":
    main()
