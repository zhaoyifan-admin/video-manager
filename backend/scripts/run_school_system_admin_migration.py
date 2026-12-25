"""执行 schema_school_system_admin.sql（幂等迁移）。

用法：cd backend && ../.venv/bin/python scripts/run_school_system_admin_migration.py
执行前把受影响的关键行导出到临时目录 <tmpdir>/video-manager-school-admin/_backup_school_admin_<ts>.json 便于回溯。
"""
import json
import os
import sys
import tempfile
import time

BACKEND = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BACKEND)
sys.path.insert(1, os.path.join(BACKEND, "video"))
import db  # noqa: E402

SQL_FILE = os.path.join(BACKEND, "sql", "school", "schema_school_system_admin.sql")
# 备份输出到系统临时目录（一次性回溯保险，不进项目目录、不入版本库）。
# 旧快照可随手清理；临时目录由操作系统按自身策略回收。
BACKUP_DIR = os.path.join(tempfile.gettempdir(), "video-manager-school-admin")
os.makedirs(BACKUP_DIR, exist_ok=True)
BACKUP = os.path.join(BACKUP_DIR, f"_backup_school_admin_{time.strftime('%Y%m%d_%H%M%S')}.json")


def snapshot():
    return {
        "menus": db.query(
            "SELECT id, menu_code, parent_id, menu_type, title, route_path, permission_code, "
            "sub_code, component_key, status FROM sys_menu WHERE sub_code = %s",
            ("school",),
        ),
        "roles": db.query(
            "SELECT id, customer_id, sub_code, role_code, role_name, data_scope, built_in, status "
            "FROM sys_role WHERE role_code = %s",
            ("school-admin",),
        ),
        "role_menu": db.query(
            "SELECT rm.role_id, rm.customer_id, rm.menu_id FROM sys_role_menu rm "
            "JOIN sys_role r ON r.id = rm.role_id WHERE r.role_code = %s",
            ("school-admin",),
        ),
        "users": db.query(
            "SELECT id, username, customer_id, sub_code, is_subsystem_admin FROM users "
            "WHERE id IN (SELECT user_id FROM sys_user_role ur JOIN sys_role r ON r.id = ur.role_id "
            "WHERE r.role_code = %s)",
            ("school-admin",),
        ),
        "customer_role": db.query(
            "SELECT cr.customer_id, cr.role_id, cr.role_kind, cr.enabled_flag FROM sys_customer_role cr "
            "JOIN sys_role r ON r.id = cr.role_id WHERE r.role_code = %s",
            ("school-admin",),
        ),
        "components": db.query(
            "SELECT sub_code, component_key, component_path FROM sys_menu_component WHERE sub_code = %s",
            ("school",),
        ),
    }


def dump_rows(rows):
    out = []
    for row in rows or []:
        out.append({k: (str(v) if hasattr(v, "isoformat") else v) for k, v in dict(row).items()})
    return out


def main():
    print("=== 1. 执行前快照 ===")
    snap = snapshot()
    payload = {k: dump_rows(v) for k, v in snap.items()}
    with open(BACKUP, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)
    print(f"  已备份 → {BACKUP}")
    print(f"  school 菜单数 {len(payload['menus'])}，school-admin 角色 {len(payload['roles'])} 条，"
          f"授权 {len(payload['role_menu'])} 行，关联账号 {len(payload['users'])} 个")

    print()
    print("=== 2. 执行迁移 ===")
    with open(SQL_FILE, encoding="utf-8") as fh:
        sql_text = fh.read()
    # 去掉整行注释后按分号切分；PyMySQL 不支持多语句一次执行
    statements = []
    for chunk in sql_text.split(";"):
        lines = [ln for ln in chunk.splitlines() if not ln.strip().startswith("--")]
        body = "\n".join(lines).strip()
        if body:
            statements.append(body)
    for idx, stmt in enumerate(statements, 1):
        try:
            db.execute(stmt)
            print(f"  [{idx}/{len(statements)}] OK  {stmt.splitlines()[0][:70]}")
        except Exception as exc:  # noqa: BLE001
            print(f"  [{idx}/{len(statements)}] ERR {stmt.splitlines()[0][:70]} -> {exc}")
            raise

    print()
    print("=== 3. 演示角色授权重刷 ===")
    # 写码按钮等新增种子落库后，存量库演示角色（built_in=0）的 sys_role_menu
    # 需按 seed_def ROLES 授权串重新匹配（授权串在 Python，SQL 无法重刷）。
    # 有迹可查铁律：只刷 built_in=0，平台模板角色由 SQL §5.2 处理。
    sys.path.insert(1, os.path.join(BACKEND, "school"))
    from school.seed import refresh_demo_role_grants

    refreshed = refresh_demo_role_grants()
    print(f"  已重刷演示角色授权：{refreshed} 个角色")

    print()
    print("=== 4. 迁移后校验 ===")
    after = snapshot()
    payload_after = {k: dump_rows(v) for k, v in after.items()}
    print(f"  school 菜单数 {len(payload_after['menus'])}（新增 "
          f"{len(payload_after['menus']) - len(payload['menus'])}）")
    print(f"  school-admin 授权行 {len(payload_after['role_menu'])}（原 {len(payload['role_menu'])}）")
    for row in payload_after["roles"]:
        print("  角色:", row)
    for row in payload_after["users"]:
        print("  账号:", row)
    print("  客户角色绑定:", payload_after["customer_role"])
    print()
    print("  新增菜单:")
    old_codes = {m["menu_code"] for m in payload["menus"]}
    for row in payload_after["menus"]:
        if row["menu_code"] not in old_codes:
            print(f"    {row['menu_code']:32s} {row['menu_type']:7s} {row['title']:10s} "
                  f"{row['permission_code']}  component={row['component_key']}")
    print()
    print("  新增组件:")
    old_comp = {(c["component_key"], c["component_path"]) for c in payload["components"]}
    for row in payload_after["components"]:
        if (row["component_key"], row["component_path"]) not in old_comp:
            print(f"    {row['component_key']} -> {row['component_path']}")


if __name__ == "__main__":
    main()
