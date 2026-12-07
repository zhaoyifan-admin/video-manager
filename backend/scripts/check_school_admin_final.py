import os
import sys

sys.path.insert(0, os.path.abspath("."))
sys.path.insert(1, os.path.abspath("video"))
import db  # noqa: E402

print("=== 残留测试数据检查 ===")
rows = db.query(
    "SELECT id, username FROM users WHERE username LIKE %s", ("verify%",))
print("  验证账号残留:", [dict(r) for r in rows] or "无")

rows = db.query(
    "SELECT u.id, u.username FROM users u JOIN sys_user_profile p ON p.user_id = u.id "
    "WHERE u.id NOT IN (SELECT id FROM users)",)
print("  孤立 profile:", [dict(r) for r in rows] or "无")

print()
print("=== 关键表行数（与迁移前对比） ===")
for t in ["sys_menu", "sys_role", "sys_role_menu", "sys_user_role", "users",
          "sys_user_profile", "sys_customer_role", "sys_menu_component"]:
    print(f"  {t}: {db.query(f'SELECT COUNT(*) c FROM {t}', one=True)['c']}")

print()
print("=== school-admin 角色最终状态 ===")
for r in db.query(
    "SELECT id, customer_id, sub_code, role_code, role_name, data_scope, built_in, status "
    "FROM sys_role WHERE role_code = %s", ("school-admin",),
):
    print(" ", dict(r))

print()
print("=== school_admin 账号最终状态 ===")
for r in db.query(
    "SELECT id, username, customer_id, sub_code, is_subsystem_admin FROM users WHERE username = %s",
    ("school_admin",),
):
    print(" ", dict(r))

print()
print("=== 新增菜单与组件 ===")
for r in db.query(
    "SELECT menu_code, menu_type, title, route_path, permission_code, component_key "
    "FROM sys_menu WHERE sub_code = %s AND (menu_code LIKE %s OR menu_code LIKE %s) "
    "ORDER BY menu_type, menu_code",
    ("school", "school-sys-account%", "school-sys-role%"),
):
    print(f"  {r['menu_code']:34s} {r['menu_type']:7s} {r['title']:10s} "
          f"{r['permission_code']:32s} {r['component_key']}")

for r in db.query(
    "SELECT menu_code, menu_type, title, permission_code FROM sys_menu "
    "WHERE sub_code = %s AND menu_code IN (%s, %s)",
    ("school", "school-sys-menu-manage", "school-sys-menu-assign"),
):
    print(f"  {r['menu_code']:34s} {r['menu_type']:7s} {r['title']:10s} {r['permission_code']}")

print()
for r in db.query(
    "SELECT component_key, component_path FROM sys_menu_component "
    "WHERE sub_code = %s AND component_key IN (%s, %s, %s)",
    ("school", "SchoolAccountManage", "SchoolRoleManage", "SchoolMenuGrant"),
):
    print(f"  组件 {r['component_key']:22s} -> {r['component_path']}")

print()
print("=== 各角色授权行数（应为 seed 口径 + 新增管理页） ===")
for r in db.query(
    "SELECT r.role_code, COUNT(rm.menu_id) c FROM sys_role r "
    "LEFT JOIN sys_role_menu rm ON rm.role_id = r.id "
    "WHERE r.sub_code = %s GROUP BY r.role_code ORDER BY r.role_code",
    ("school",),
):
    print(f"  {r['role_code']:14s} {r['c']}")
