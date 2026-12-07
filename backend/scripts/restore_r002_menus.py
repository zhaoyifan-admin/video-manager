"""恢复验证测试中被清空的 R002 菜单授权。

verify_school_system_admin.py 第 8 步用 property 菜单 id 调用 assign_menus，
内核「先删后写」且跨系统 id 被丢弃，导致该角色原有授权被清空。
本脚本按 seed_def.ROLES 里 R002 的权限码模式重新匹配授权（与 seed_roles 同口径）。
"""
import os
import sys

BACKEND = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BACKEND)
sys.path.insert(1, os.path.join(BACKEND, "video"))
import db  # noqa: E402
from school.seed_def import ROLES  # noqa: E402

ROLE_CODE = "R002"

spec = next((x for x in ROLES if x[0] == ROLE_CODE), None)
if not spec:
    print("seed_def 中找不到角色定义")
    raise SystemExit(1)
_, role_name, scope, sort_no, permissions = spec
print(f"角色定义: {ROLE_CODE} {role_name} scope={scope}")
print(f"权限模式: {permissions}")

row = db.query(
    "SELECT id, customer_id FROM sys_role WHERE role_code = %s AND sub_code = %s",
    (ROLE_CODE, "school"), one=True,
)
if not row:
    print("角色不存在")
    raise SystemExit(1)
role_id, cid = row["id"], row["customer_id"]

menus = db.query(
    "SELECT id, menu_code, parent_id, menu_type, permission_code FROM sys_menu "
    "WHERE sub_code = %s AND status = 1", ("school",),
) or []
by_code = {m["menu_code"]: m for m in menus}

granted = set()
for menu in menus:
    perm = menu["permission_code"] or ""
    if not perm:
        if menu["menu_type"] == "DIR" or menu["menu_code"] == "school-dashboard":
            granted.add(menu["id"])
        continue
    if "*" in permissions:
        granted.add(menu["id"])
        continue
    for pattern in permissions:
        if pattern.endswith(":*"):
            if perm.startswith(pattern[:-1]):
                granted.add(menu["id"])
                break
        elif pattern == perm:
            granted.add(menu["id"])
            break

# 父目录自动授权
for menu in menus:
    if menu["id"] in granted and menu["parent_id"]:
        parent = next((m for m in menus if m["id"] == menu["parent_id"]), None)
        if parent:
            granted.add(parent["id"])

conn = db.get_conn()
try:
    with conn.cursor() as cur:
        cur.execute("DELETE FROM sys_role_menu WHERE role_id = %s AND customer_id = %s",
                    (role_id, cid))
        for mid in sorted(granted):
            cur.execute(
                "INSERT IGNORE INTO sys_role_menu (role_id, customer_id, menu_id) VALUES (%s, %s, %s)",
                (role_id, cid, mid))
    conn.commit()
finally:
    conn.close()

db.execute(
    "UPDATE sys_config SET config_value = CAST(config_value AS UNSIGNED) + 1 "
    "WHERE config_key = 'permission_version'"
)

n = db.query("SELECT COUNT(*) c FROM sys_role_menu WHERE role_id = %s", (role_id,), one=True)
print(f"已恢复授权 {n['c']} 行")
for r in db.query(
    "SELECT m.menu_code, m.title, m.menu_type FROM sys_role_menu rm "
    "JOIN sys_menu m ON m.id = rm.menu_id WHERE rm.role_id = %s ORDER BY m.menu_code",
    (role_id,),
):
    print(f"  {r['menu_code']:34s} {r['title']:14s} {r['menu_type']}")
