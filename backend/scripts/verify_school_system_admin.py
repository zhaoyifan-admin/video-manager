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
    "school_admin": 900123,   # 主系统分配的校务管理账号（is_subsystem_admin=1）
    "principal": 900099,
    "student_zhang": 900105,
    "academic_admin": 900100,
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

    for code, label in [("school-system-account", "账号管理"),
                        ("school-system-role", "角色管理")]:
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
        "SELECT id FROM sys_role WHERE role_code = %s AND customer_id = 1", ("school-admin",), one=True)
    if tmpl:
        r = admin.put(f"/api/system-admin/roles/{tmpl['id']}", json={
            "roleCode": "school-admin", "roleName": "改名试试", "dataScope": "SELF"})
        d = j(r)
        check("内置角色编辑被拒绝", r.status_code == 200 and d.get("code") != 0, f"{d.get('msg')}")

        r = admin.delete(f"/api/system-admin/roles/{tmpl['id']}")
        d = j(r)
        check("内置角色删除被拒绝", r.status_code == 200 and d.get("code") != 0, f"{d.get('msg')}")

    show("10. 读收敛：业务 GET 路由按页面级权限码校验（期 1）")
    # 学生（R008）：有 edu:schedule:list / ecard:txn:list，无 fin/hr/dwt 码
    r = stu.get("/api/edu/schedule/grid")
    check("学生持码可读：课表网格 200", r.status_code == 200, f"HTTP {r.status_code}")
    r = stu.get("/api/wf/todo")
    check("豁免路由可读：个人待办 200", r.status_code == 200, f"HTTP {r.status_code}")
    r = stu.get("/api/ecard/txn/my")
    check("豁免路由可读：本人流水 200", r.status_code == 200, f"HTTP {r.status_code}")
    r = stu.get("/api/fin/overview")
    d = j(r)
    check("学生无码被拒：财务总览 403",
          r.status_code == 403 and d.get("code") == 1,
          f"HTTP {r.status_code} msg={d.get('msg')}")
    r = stu.get("/api/hr/payroll/statistics")
    d = j(r)
    check("学生无码被拒：薪酬统计 403",
          r.status_code == 403 and d.get("code") == 1,
          f"HTTP {r.status_code} msg={d.get('msg')}")
    r = stu.get("/api/dwt/dashboard/overview")
    d = j(r)
    check("学生无码被拒：驾驶舱 403",
          r.status_code == 403 and d.get("code") == 1,
          f"HTTP {r.status_code} msg={d.get('msg')}")

    # 教务（R002）：school:edu:* 全量，无 fin 码
    aca = cl("academic_admin")
    r = aca.get("/api/edu/teaching/overview")
    check("教务持码可读：教学概览 200", r.status_code == 200, f"HTTP {r.status_code}")
    r = aca.get("/api/fin/overview")
    d = j(r)
    check("教务无码被拒：财务总览 403",
          r.status_code == 403 and d.get("code") == 1,
          f"HTTP {r.status_code} msg={d.get('msg')}")

    # 校务管理账号（* 全量）
    r = admin.get("/api/fin/overview")
    check("管理账号全量可读：财务总览 200", r.status_code == 200, f"HTTP {r.status_code}")

    show("11. 写收敛：业务 POST/PUT 路由按写动作码校验（期 2）")
    # 学生（R008）：stu:leave:create 有；attendance/topup 写码无 → 403
    r = stu.post("/api/stu/attendance", json={"student_id": 1, "attend_type": "PRESENT"})
    d = j(r)
    check("学生无写码被拒：登记考勤 403",
          r.status_code == 403 and d.get("code") == 1,
          f"HTTP {r.status_code} msg={d.get('msg')}")
    r = stu.post("/api/ecard/topup", json={"card_no": "X", "amount": 1})
    d = j(r)
    check("学生无写码被拒：一卡通充值 403",
          r.status_code == 403 and d.get("code") == 1,
          f"HTTP {r.status_code} msg={d.get('msg')}")
    r = stu.delete("/api/edu/scores/999999999")
    d = j(r)
    check("学生无写码被拒：catalog 删成绩 403",
          r.status_code == 403 and d.get("code") == 1,
          f"HTTP {r.status_code} msg={d.get('msg')}")

    # 学生持写码 / 豁免写路由：不应被权限层拦截（业务错码可接受，403 不可）
    r = stu.post("/api/stu/leaves", json={})
    check("学生持码可写：发起请假（非 403）", r.status_code != 403,
          f"HTTP {r.status_code}")
    r = stu.post("/api/wf/instances/start", json={})
    check("豁免写路由可写：发起流程（非 403）", r.status_code != 403,
          f"HTTP {r.status_code}")
    r = stu.post("/api/cms/notices/999999999/read")
    check("豁免写路由可写：阅读回执（非 403）", r.status_code != 403,
          f"HTTP {r.status_code}")
    r = stu.post("/api/cms/topics/999999999/comment", json={"content": "验证"})
    check("学生持码可写：话题回复（非 403）", r.status_code != 403,
          f"HTTP {r.status_code}")

    # 教务（R002）：edu:* 覆盖 schedule 写码三件套
    aca = cl("academic_admin")
    r = aca.post("/api/edu/schedule", json={})
    check("教务持码可写：新建课表（非 403）", r.status_code != 403,
          f"HTTP {r.status_code}")
    r = stu.post("/api/edu/schedule", json={})
    d = j(r)
    check("学生无写码被拒：新建课表 403",
          r.status_code == 403 and d.get("code") == 1,
          f"HTTP {r.status_code} msg={d.get('msg')}")

    # 校务管理账号（* 全量）：guard_write 与 catalog 写全放行
    r = admin.post("/api/fin/bills/generate", json={})
    check("管理账号全量可写：生成账单（非 403）", r.status_code != 403,
          f"HTTP {r.status_code}")

    print("\n================ 汇总 ================")
    if not ISSUES:
        print("全部通过")
    for i, s in enumerate(ISSUES, 1):
        print(f"{i:2d}. {s}")
    return 1 if ISSUES else 0


if __name__ == "__main__":
    sys.exit(main())
