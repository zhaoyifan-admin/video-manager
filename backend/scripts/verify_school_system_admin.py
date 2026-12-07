"""校务子系统自有管理功能验证：功能可用性 + 越权防护。

用法：cd backend && ../.venv/bin/python scripts/verify_school_system_admin.py
"""
import os
import sys

BACKEND = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BACKEND)
sys.path.insert(1, os.path.join(BACKEND, "video"))

from school.app import create_app  # noqa: E402

app = create_app()

USER_IDS = {
    "school_admin": 900044,   # 主系统分配的校务管理账号（is_subsystem_admin=1）
    "principal": 900045,
    "student_zhang": 900051,
    "academic_admin": 900046,
}

ISSUES = []
CREATED = []


def cl(username):
    c = app.test_client()
    with c.session_transaction() as s:
        s["user_id"] = USER_IDS[username]
    return c


def j(r):
    try:
        return r.get_json()
    except Exception:  # noqa: BLE001
        return {"_raw": r.get_data(as_text=True)[:300]}


def check(label, cond, detail=""):
    print(f"  [{'OK  ' if cond else 'BUG '}] {label}" + (f" | {detail}" if detail else ""))
    if not cond:
        ISSUES.append(f"{label} :: {detail}")
    return cond


def show(title):
    print(f"\n===== {title} =====")


def main():
    admin = cl("school_admin")
    stu = cl("student_zhang")

    show("1. school-admin 账号的权限码与菜单")
    r = admin.get("/api/auth/me")
    d = j(r)
    perms = (d.get("data") or {}).get("permissions") or []
    print(f"  permissions 数量: {len(perms)}")
    sys_perms = [p for p in perms if p.startswith("school:system:")]
    print(f"  school:system:* 权限码: {sorted(sys_perms)}")
    check("school-admin 拿到系统管理权限码", len(sys_perms) >= 10, f"{len(sys_perms)} 个")

    r = admin.get("/api/auth/menus")
    items = (j(r).get("data") or {}).get("items") or []

    def find(nodes, code):
        for n in nodes:
            if n.get("code") == code:
                return n
            hit = find(n.get("children") or [], code)
            if hit:
                return hit
        return None

    for code, label in [("school-sys-account", "账号管理"), ("school-sys-role", "角色管理"),
                        ("school-sys-menu-manage", "菜单授权")]:
        node = find(items, code)
        check(f"菜单可见：{label}", node is not None, f"code={code}")

    show("2. 账号列表")
    r = admin.get("/api/system-admin/users")
    d = j(r)
    users = (d.get("data") or {}).get("items") or []
    print(f"  账号数: {len(users)}")
    for u in users[:6]:
        print(f"    {u['id']} {u['username']:16s} admin={u['isSubsystemAdmin']} "
              f"sub={u['subCode']:8s} roles={u['roleCodes']}")
    check("账号列表含主系统管理账号（只读）",
          any(u["isSubsystemAdmin"] for u in users))
    check("账号列表含本系统自建用户",
          any(u["subCode"] == "school" and not u["isSubsystemAdmin"] for u in users))

    show("3. 角色列表")
    r = admin.get("/api/system-admin/roles")
    d = j(r)
    roles = (d.get("data") or {}).get("items") or []
    print(f"  角色数: {len(roles)}")
    for x in roles[:8]:
        print(f"    {x['id']} {x['roleCode']:20s} {x['roleName']:12s} scope={x['dataScope']:10s} "
              f"builtIn={x['builtIn']} users={x['userCount']}")
    check("角色列表含 school-admin 模板角色",
          any(x["roleCode"] == "school-admin" for x in roles))
    check("角色列表含本系统业务角色",
          any(x["roleCode"] == "R002" for x in roles))

    show("4. 菜单树（只读）")
    r = admin.get("/api/system-admin/menus")
    d = j(r)
    menu_items = (d.get("data") or {}).get("items") or []
    print(f"  菜单树根节点数: {len(menu_items)}")
    for n in menu_items[:5]:
        print(f"    {n['code']:28s} {n['title']:10s} type={n['type']} children={len(n.get('children') or [])}")
    check("菜单树非空", len(menu_items) > 0)

    show("5. 新增账号 → 分配角色 → 编辑 → 重置密码 → 删除")
    r = admin.post("/api/system-admin/users", json={
        "username": "verify_teacher01", "password": "Verify123456",
        "displayName": "验证教师", "phone": "13900001111", "email": "v1@test.cn",
    })
    d = j(r)
    uid = (d.get("data") or {}).get("id")
    check("新增账号成功", r.status_code == 200 and d.get("code") == 0 and uid,
          f"HTTP {r.status_code} {d.get('msg')}")
    if uid:
        CREATED.append(("users", uid))

        # 分配角色（选一个本系统角色）
        target_role = next((x for x in roles if x["roleCode"] == "R002"), None)
        if target_role:
            r = admin.put(f"/api/system-admin/users/{uid}/roles", json={"roleIds": [target_role["id"]]})
            d = j(r)
            check("分配角色成功", r.status_code == 200 and d.get("code") == 0, f"{d.get('msg')}")

            r = admin.get(f"/api/system-admin/users/{uid}/roles")
            d = j(r)
            granted = (d.get("data") or {}).get("items") or []
            hit = [x for x in granted if x.get("granted")]
            check("角色分配已生效", len(hit) >= 1, f"granted={len(hit)}")

        r = admin.put(f"/api/system-admin/users/{uid}", json={
            "username": "verify_teacher01", "displayName": "验证教师改名", "phone": "13900002222",
        })
        d = j(r)
        check("编辑账号成功", r.status_code == 200 and d.get("code") == 0, f"{d.get('msg')}")

        r = admin.post(f"/api/system-admin/users/{uid}/reset-password", json={"password": "Reset123456"})
        d = j(r)
        check("重置密码成功", r.status_code == 200 and d.get("code") == 0, f"{d.get('msg')}")

        r = admin.delete(f"/api/system-admin/users/{uid}")
        d = j(r)
        check("删除账号成功", r.status_code == 200 and d.get("code") == 0, f"{d.get('msg')}")

    show("6. 越权防护：普通学生调用管理接口")
    for method, url, body in [
        ("GET", "/api/system-admin/users", None),
        ("GET", "/api/system-admin/roles", None),
        ("GET", "/api/system-admin/menus", None),
        ("POST", "/api/system-admin/users", {"username": "hack_x", "password": "Hack123456",
                                             "displayName": "越权"}),
        ("PUT", "/api/system-admin/users/900045", {"username": "principal", "displayName": "篡改"}),
        ("DELETE", "/api/system-admin/users/900045", None),
    ]:
        r = stu.open(url, method=method, json=body)
        d = j(r)
        check(f"学生被拒绝：{method} {url}",
              r.status_code == 403 and d.get("code") == 1,
              f"HTTP {r.status_code} code={d.get('code')} msg={d.get('msg')}")

    show("7. 越权防护：主系统管理账号只读（不可改删）")
    r = admin.put("/api/system-admin/users/900044", json={
        "username": "school_admin", "displayName": "试图改名"})
    d = j(r)
    check("主系统管理账号编辑被拒绝", r.status_code == 200 and d.get("code") != 0, f"{d.get('msg')}")

    r = admin.delete("/api/system-admin/users/900044")
    d = j(r)
    check("主系统管理账号删除被拒绝", r.status_code == 200 and d.get("code") != 0, f"{d.get('msg')}")

    show("8. 跨系统越权：分配其他系统的菜单 id")
    import db
    prop_menu = db.query(
        "SELECT id FROM sys_menu WHERE sub_code = %s AND menu_type = %s LIMIT 1",
        ("property", "MENU"), one=True)
    # 用一个专门创建的自建角色做验证，避免改动业务角色的既有授权
    r002 = db.query(
        "SELECT id, customer_id FROM sys_role WHERE role_code = %s AND sub_code = %s",
        ("R003", "school"), one=True)
    if prop_menu and r002:
        # 先快照该角色授权，测完还原（assign_menus 是「先删后写」语义）
        snapshot = db.query(
            "SELECT menu_id FROM sys_role_menu WHERE role_id = %s", (r002["id"],)) or []
        saved = [x["menu_id"] for x in snapshot]
        r = admin.put(f"/api/system-admin/roles/{r002['id']}/menus", json={
            "menuIds": [prop_menu["id"]]})
        d = j(r)
        check("跨系统菜单 id 被接受但不落库",
              r.status_code == 200 and d.get("code") == 0,
              f"HTTP {r.status_code} {d.get('msg')} data={d.get('data')}")
        rows = db.query(
            "SELECT m.sub_code FROM sys_role_menu rm JOIN sys_menu m ON m.id = rm.menu_id "
            "WHERE rm.role_id = %s", (r002["id"],))
        subs = {x["sub_code"] for x in rows}
        check("授权结果不含 property 菜单", "property" not in subs, f"实际子系统={subs}")
        check("跨系统授权不会污染其他子系统",
              subs.issubset({"school"}), f"subs={subs}")
        # 还原该角色原授权
        conn = db.get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM sys_role_menu WHERE role_id = %s", (r002["id"],))
                for mid in saved:
                    cur.execute(
                        "INSERT IGNORE INTO sys_role_menu (role_id, customer_id, menu_id) "
                        "VALUES (%s, %s, %s)", (r002["id"], r002["customer_id"], mid))
            conn.commit()
        finally:
            conn.close()
        restored = db.query(
            "SELECT COUNT(*) c FROM sys_role_menu WHERE role_id = %s", (r002["id"],), one=True)
        check("测试角色授权已还原", restored["c"] == len(saved),
              f"还原 {restored['c']} / 原 {len(saved)}")

    show("9. 内置模板角色不可编辑/删除")
    tmpl = db.query(
        "SELECT id FROM sys_role WHERE role_code = %s AND customer_id = 0", ("school-admin",), one=True)
    if tmpl:
        r = admin.put(f"/api/system-admin/roles/{tmpl['id']}", json={
            "roleCode": "school-admin", "roleName": "改名试试", "dataScope": "SELF"})
        d = j(r)
        check("内置角色编辑被拒绝", r.status_code == 200 and d.get("code") != 0, f"{d.get('msg')}")

        r = admin.delete(f"/api/system-admin/roles/{tmpl['id']}")
        d = j(r)
        check("内置角色删除被拒绝", r.status_code == 200 and d.get("code") != 0, f"{d.get('msg')}")

    print("\n================ 汇总 ================")
    if not ISSUES:
        print("全部通过")
    for i, s in enumerate(ISSUES, 1):
        print(f"{i:2d}. {s}")
    return 1 if ISSUES else 0


if __name__ == "__main__":
    sys.exit(main())
