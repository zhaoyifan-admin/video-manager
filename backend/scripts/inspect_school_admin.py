import os
import sys

sys.path.insert(0, os.path.abspath("."))
sys.path.insert(1, os.path.abspath("video"))
import db  # noqa: E402

print("=== school-admin 角色 ===")
for r in db.query(
    "SELECT id, customer_id, sub_code, role_code, role_name, data_scope, status, built_in "
    "FROM sys_role WHERE role_code = %s",
    ("school-admin",),
):
    print(" ", dict(r))

print()
print("=== school-admin 授权的菜单数 ===")
row = db.query(
    "SELECT r.id, r.customer_id FROM sys_role r WHERE r.role_code = %s AND r.sub_code = %s",
    ("school-admin", "school"), one=True,
)
if row:
    n = db.query(
        "SELECT COUNT(*) c FROM sys_role_menu WHERE role_id = %s AND customer_id = %s",
        (row["id"], row["customer_id"]), one=True,
    )
    print("  sys_role_menu 行数:", n["c"], " role id:", row["id"], " customer:", row["customer_id"])
    # 按 sub_code 看授权落在哪些系统
    rows = db.query(
        "SELECT m.sub_code, COUNT(*) c FROM sys_role_menu rm JOIN sys_menu m ON m.id = rm.menu_id "
        "WHERE rm.role_id = %s GROUP BY m.sub_code",
        (row["id"],),
    )
    for r in rows:
        print("   ", dict(r))

print()
print("=== school-admin 账号（is_subsystem_admin=1） ===")
for r in db.query(
    "SELECT id, username, customer_id, sub_code, is_subsystem_admin, role FROM users "
    "WHERE is_subsystem_admin = 1 OR username LIKE %s ORDER BY id",
    ("%school_admin%",),
):
    print(" ", dict(r))

print()
print("=== 校务子系统内的账号（sub_code=school） ===")
for r in db.query(
    "SELECT id, username, customer_id, sub_code, is_subsystem_admin FROM users "
    "WHERE sub_code = %s ORDER BY id",
    ("school",),
):
    print(" ", dict(r))

print()
print("=== school-admin 账号的 sys_user_role ===")
for r in db.query(
    "SELECT ur.user_id, ur.role_id, r.role_code, r.sub_code FROM sys_user_role ur "
    "JOIN sys_role r ON r.id = ur.role_id WHERE ur.user_id IN "
    "(SELECT id FROM users WHERE username = %s)",
    ("school_admin",),
):
    print(" ", dict(r))

print()
print("=== school 菜单中的「平台治理」目录内容 ===")
for r in db.query(
    "SELECT id, menu_code, parent_id, menu_type, title, route_path, permission_code, component_key "
    "FROM sys_menu WHERE sub_code = %s AND (menu_code = %s OR parent_id = %s) ORDER BY sort_no, id",
    ("school", "school-system", 5302),
):
    print(" ", dict(r))
