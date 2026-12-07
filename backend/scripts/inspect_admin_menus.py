import os
import sys

sys.path.insert(0, os.path.abspath("."))
sys.path.insert(1, os.path.abspath("video"))
import db  # noqa: E402

print("=== property system-admin 权限码 ===")
for r in db.query(
    "SELECT menu_code, menu_type, permission_code, title FROM sys_menu "
    "WHERE sub_code = %s AND permission_code LIKE %s",
    ("property", "property:system%"),
):
    print(" ", dict(r))

print()
print("=== school 是否有 system 类权限码 ===")
rows = db.query(
    "SELECT menu_code, permission_code, title FROM sys_menu "
    "WHERE sub_code = %s AND permission_code LIKE %s",
    ("school", "%system%"),
)
for r in rows:
    print(" ", dict(r))
if not rows:
    print("  （无）")

print()
print("=== property 的 system-admin 菜单（含 DIR 层级） ===")
for r in db.query(
    "SELECT id, menu_code, parent_id, menu_type, title, route_path, permission_code, component_key "
    "FROM sys_menu WHERE sub_code = %s AND menu_code LIKE %s ORDER BY sort_no, id",
    ("property", "property-system%"),
):
    print(" ", dict(r))

print()
print("=== school 系统管理相关菜单 ===")
for r in db.query(
    "SELECT id, menu_code, parent_id, menu_type, title, route_path, permission_code, component_key "
    "FROM sys_menu WHERE sub_code = %s AND menu_code LIKE %s ORDER BY sort_no, id",
    ("school", "school-system%"),
):
    print(" ", dict(r))

print()
print("=== property 组件注册 ===")
for r in db.query(
    "SELECT sub_code, component_key, component_path FROM sys_menu_component WHERE sub_code = %s",
    ("property",),
):
    print(" ", dict(r))

print()
print("=== school 组件注册（system 相关） ===")
for r in db.query(
    "SELECT sub_code, component_key, component_path FROM sys_menu_component "
    "WHERE sub_code = %s AND component_path LIKE %s",
    ("school", "%system%"),
):
    print(" ", dict(r))
